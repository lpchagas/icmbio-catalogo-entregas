"""Motor determinístico de escrita e validação de planilhas .xlsx (openpyxl + fallback OOXML stdlib).

Garante:
- Formatação institucional limpa (cabeçalho ICMBio, congelamento de painel, autofiltro, larguras);
- Fórmulas dinâmicas reais do Excel (<f>...</f>) sem erros (#REF!, #NAME?, #VALUE!, #N/A, #DIV/0!);
- Guarda LGPD obrigatória antes de gravar qualquer célula em disco (RNF-01).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from catalogo_icmbio.audit import verificar_lgpd_em_textos
from catalogo_icmbio.normalize import filtrar_colunas_lgpd

_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"

_ERROS_FORMULA = ("#REF!", "#NAME?", "#VALUE!", "#N/A", "#DIV/0!", "#NUM!", "#NULL!")
_RE_CTRL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


@dataclass(frozen=True)
class CellFormula:
    """Representa uma fórmula Excel dinâmica com formato numérico opcional."""

    formula: str
    cached_value: int | float | str | None = None
    number_format: str | None = None  # "percent" | "integer" | "decimal" | None


@dataclass
class SheetSpec:
    """Especificação declarativa de uma aba de planilha .xlsx."""

    name: str
    headers: list[str]
    rows: list[list[Any]]
    banner_rows: list[list[Any]] = field(default_factory=list)
    freeze_header: bool = True
    auto_filter: bool = True
    col_widths: list[float] | None = None
    col_formats: dict[int, str] = field(default_factory=dict)  # 0-based col -> "percent"|"integer"|"decimal"


@dataclass(frozen=True)
class RelatorioValidacaoXlsx:
    """Resultado da validação estrutural, de fórmulas e LGPD de um .xlsx gerado."""

    caminho: Path
    aprovado: bool
    abas_encontradas: list[str]
    total_formulas: int
    erros: list[str]
    violacoes_lgpd: list[str]


def col_letter(idx_1based: int) -> str:
    """Converte índice 1-based (1=A, 27=AA) em letra de coluna Excel."""
    if idx_1based < 1:
        raise ValueError(f"Índice de coluna inválido: {idx_1based}")
    out = []
    n = idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out.append(chr(65 + rem))
    return "".join(reversed(out))


def sanitizar_celula_texto(valor: str) -> str:
    """Remove caracteres de controle XML inválidos preservando acentuação UTF-8."""
    return _RE_CTRL_CHARS.sub("", valor).replace("_x000D_", "")


def _nome_aba_seguro(nome: str) -> str:
    limpo = re.sub(r"[\[\]:*?/\\]", "_", nome).strip()
    return limpo[:31] or "Aba"


def _validar_lgpd_sheets(sheets: list[SheetSpec]) -> None:
    """Bloqueia a exportação se qualquer cabeçalho proibido ou padrão LGPD for detectado."""
    for sheet in sheets:
        _, removidas = filtrar_colunas_lgpd([{h: "" for h in sheet.headers}])
        if removidas:
            raise ValueError(
                f"Violação LGPD bloqueada na aba '{sheet.name}': colunas proibidas {removidas}"
            )
        textos: list[str] = []
        for row in sheet.banner_rows:
            for val in row:
                if isinstance(val, str) and val.strip():
                    textos.append(val)
        for row in sheet.rows:
            for val in row:
                if isinstance(val, str) and val.strip():
                    textos.append(val)
        violacoes = verificar_lgpd_em_textos(textos)
        if violacoes:
            raise ValueError(
                f"Violação LGPD bloqueada na aba '{sheet.name}': {violacoes[:3]}"
            )


def _calcular_larguras(sheet: SheetSpec) -> list[float]:
    if sheet.col_widths:
        return list(sheet.col_widths)
    n_cols = len(sheet.headers)
    widths = [float(max(12, len(str(h)) + 4)) for h in sheet.headers]
    amostra = sheet.rows[:250]
    for row in amostra:
        for idx in range(min(n_cols, len(row))):
            val = row[idx]
            if isinstance(val, CellFormula):
                tam = 14
            elif val is None:
                tam = 0
            else:
                tam = len(str(val).splitlines()[0]) if str(val) else 0
            widths[idx] = max(widths[idx], float(tam + 3))
    return [min(56.0, max(12.0, w)) for w in widths]


def _escrever_via_openpyxl(sheets: list[SheetSpec], destino: Path) -> None:
    import openpyxl  # type: ignore[import-not-found]
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # type: ignore[import-not-found]

    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    fill_header = PatternFill("solid", fgColor="1B4332")
    font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    fill_banner = PatternFill("solid", fgColor="FFF3CD")
    font_banner = Font(name="Calibri", size=11, bold=True, color="664D03")
    fill_zebra = PatternFill("solid", fgColor="F4F8F6")
    font_body = Font(name="Calibri", size=10, color="111827")
    thin = Side(style="thin", color="D9E2EC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    fmt_map = {"percent": "0.0%", "integer": "#,##0", "decimal": "0.00"}

    for sheet in sheets:
        ws = wb.create_sheet(title=_nome_aba_seguro(sheet.name))
        row_cursor = 1

        for brow in sheet.banner_rows:
            for c_idx, val in enumerate(brow, start=1):
                cell = ws.cell(row=row_cursor, column=c_idx, value=sanitizar_celula_texto(str(val)))
                cell.fill = fill_banner
                cell.font = font_banner
                cell.alignment = Alignment(vertical="center", wrap_text=True)
            row_cursor += 1

        header_row = row_cursor
        for c_idx, h in enumerate(sheet.headers, start=1):
            cell = ws.cell(row=header_row, column=c_idx, value=sanitizar_celula_texto(str(h)))
            cell.fill = fill_header
            cell.font = font_header
            cell.border = border
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[header_row].height = 24
        row_cursor += 1

        for r_offset, row in enumerate(sheet.rows):
            r_num = row_cursor + r_offset
            is_zebra = r_offset % 2 == 1
            for c_idx, val in enumerate(row, start=1):
                if isinstance(val, CellFormula):
                    f_str = val.formula if val.formula.startswith("=") else f"={val.formula}"
                    cell = ws.cell(row=r_num, column=c_idx, value=f_str)
                    fmt_key = val.number_format or sheet.col_formats.get(c_idx - 1)
                elif isinstance(val, bool):
                    cell = ws.cell(row=r_num, column=c_idx, value="Sim" if val else "Não")
                    fmt_key = None
                elif isinstance(val, (int, float)):
                    cell = ws.cell(row=r_num, column=c_idx, value=val)
                    fmt_key = sheet.col_formats.get(c_idx - 1)
                elif val is None:
                    cell = ws.cell(row=r_num, column=c_idx, value="")
                    fmt_key = None
                else:
                    cell = ws.cell(row=r_num, column=c_idx, value=sanitizar_celula_texto(str(val)))
                    fmt_key = None

                cell.font = font_body
                cell.border = border
                if is_zebra:
                    cell.fill = fill_zebra
                if fmt_key and fmt_key in fmt_map:
                    cell.number_format = fmt_map[fmt_key]
                cell.alignment = Alignment(vertical="top", wrap_text=True)

        if sheet.freeze_header:
            ws.freeze_panes = f"A{header_row + 1}"
        if sheet.auto_filter and sheet.headers:
            last_row = max(header_row, header_row + len(sheet.rows))
            ws.auto_filter.ref = f"A{header_row}:{col_letter(len(sheet.headers))}{last_row}"

        for c_idx, width in enumerate(_calcular_larguras(sheet), start=1):
            ws.column_dimensions[col_letter(c_idx)].width = width

    wb.save(destino)


def _xml_styles() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<styleSheet xmlns="{_NS_MAIN}">'
        '<numFmts count="1">'
        '<numFmt numFmtId="164" formatCode="0.0%"/>'
        "</numFmts>"
        '<fonts count="3">'
        '<font><sz val="10"/><color rgb="FF111827"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FF664D03"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="5">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1B4332"/><bgColor indexed="64"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFFF3CD"/><bgColor indexed="64"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF4F8F6"/><bgColor indexed="64"/></patternFill></fill>'
        "</fills>"
        '<borders count="2">'
        "<border><left/><right/><top/><bottom/><diagonal/></border>"
        '<border>'
        '<left style="thin"><color rgb="FFD9E2EC"/></left>'
        '<right style="thin"><color rgb="FFD9E2EC"/></right>'
        '<top style="thin"><color rgb="FFD9E2EC"/></top>'
        '<bottom style="thin"><color rgb="FFD9E2EC"/></bottom>'
        "<diagonal/>"
        "</border>"
        "</borders>"
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="7">'
        # 0: body default
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
        # 1: header
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
        # 2: banner alert
        '<xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        # 3: percent (0.0%)
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
        # 4: integer (#,##0)
        '<xf numFmtId="3" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
        # 5: decimal (0.00)
        '<xf numFmtId="2" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
        # 6: zebra body
        '<xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
        "</cellXfs>"
        "</styleSheet>"
    )


def _style_index(fmt_key: str | None, is_zebra: bool) -> int:
    if fmt_key == "percent":
        return 3
    if fmt_key == "integer":
        return 4
    if fmt_key == "decimal":
        return 5
    return 6 if is_zebra else 0


def _xml_celula(ref: str, valor: Any, style_id: int) -> str:
    if isinstance(valor, CellFormula):
        formula_clean = valor.formula.lstrip("=")
        cached_xml = ""
        if isinstance(valor.cached_value, (int, float)) and not isinstance(valor.cached_value, bool):
            cached_xml = f"<v>{valor.cached_value}</v>"
        return f'<c r="{ref}" s="{style_id}"><f>{escape(formula_clean)}</f>{cached_xml}</c>'
    if isinstance(valor, bool):
        txt = "Sim" if valor else "Não"
        return f'<c r="{ref}" t="inlineStr" s="{style_id}"><is><t>{escape(txt)}</t></is></c>'
    if isinstance(valor, (int, float)):
        return f'<c r="{ref}" s="{style_id}"><v>{valor}</v></c>'
    txt = "" if valor is None else sanitizar_celula_texto(str(valor))
    if not txt:
        return f'<c r="{ref}" s="{style_id}"/>'
    return (
        f'<c r="{ref}" t="inlineStr" s="{style_id}">'
        f'<is><t xml:space="preserve">{escape(txt)}</t></is></c>'
    )


def _xml_sheet(sheet: SheetSpec) -> str:
    widths = _calcular_larguras(sheet)
    header_row = len(sheet.banner_rows) + 1
    last_row = max(header_row, header_row + len(sheet.rows))
    last_col = col_letter(max(1, len(sheet.headers)))

    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        f'<worksheet xmlns="{_NS_MAIN}">',
    ]

    if sheet.freeze_header:
        parts.append(
            "<sheetViews><sheetView workbookViewId=\"0\">"
            f'<pane ySplit="{header_row}" topLeftCell="A{header_row + 1}" '
            'activePane="bottomLeft" state="frozen"/>'
            "</sheetView></sheetViews>"
        )

    if widths:
        parts.append("<cols>")
        for idx, w in enumerate(widths, start=1):
            parts.append(f'<col min="{idx}" max="{idx}" width="{w:.1f}" customWidth="1"/>')
        parts.append("</cols>")

    parts.append("<sheetData>")
    r_num = 1
    for brow in sheet.banner_rows:
        cells = "".join(
            _xml_celula(f"{col_letter(c_idx)}{r_num}", val, 2)
            for c_idx, val in enumerate(brow, start=1)
        )
        parts.append(f'<row r="{r_num}" ht="22" customHeight="1">{cells}</row>')
        r_num += 1

    hdr_cells = "".join(
        _xml_celula(f"{col_letter(c_idx)}{r_num}", h, 1)
        for c_idx, h in enumerate(sheet.headers, start=1)
    )
    parts.append(f'<row r="{r_num}" ht="24" customHeight="1">{hdr_cells}</row>')
    r_num += 1

    for r_offset, row in enumerate(sheet.rows):
        is_zebra = r_offset % 2 == 1
        c_xml: list[str] = []
        for c_idx, val in enumerate(row, start=1):
            if isinstance(val, CellFormula):
                fmt_key = val.number_format or sheet.col_formats.get(c_idx - 1)
            elif isinstance(val, (int, float)) and not isinstance(val, bool):
                fmt_key = sheet.col_formats.get(c_idx - 1)
            else:
                fmt_key = None
            s_id = _style_index(fmt_key, is_zebra)
            c_xml.append(_xml_celula(f"{col_letter(c_idx)}{r_num}", val, s_id))
        parts.append(f'<row r="{r_num}">{"".join(c_xml)}</row>')
        r_num += 1

    parts.append("</sheetData>")
    if sheet.auto_filter and sheet.headers:
        parts.append(f'<autoFilter ref="A{header_row}:{last_col}{last_row}"/>')
    parts.append("</worksheet>")
    return "".join(parts)


def _escrever_via_ooxml_stdlib(sheets: list[SheetSpec], destino: Path) -> None:
    content_types_overrides = [
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    wb_sheets_xml: list[str] = []
    wb_rels_xml: list[str] = [
        f'<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    ]

    for idx, sheet in enumerate(sheets, start=1):
        safe_name = escape(_nome_aba_seguro(sheet.name))
        content_types_overrides.append(
            f'<Override PartName="/xl/worksheets/sheet{idx}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
        wb_sheets_xml.append(f'<sheet name="{safe_name}" sheetId="{idx}" r:id="rId{idx}"/>')
        wb_rels_xml.append(
            f'<Relationship Id="rId{idx}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{idx}.xml"/>'
        )

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'{"".join(content_types_overrides)}'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_NS_PKG_REL}">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<workbook xmlns="{_NS_MAIN}" xmlns:r="{_NS_REL}">'
        f'<sheets>{"".join(wb_sheets_xml)}</sheets>'
        '<calcPr calcId="191029" fullCalcOnLoad="1"/>'
        "</workbook>"
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_NS_PKG_REL}">{"".join(wb_rels_xml)}</Relationships>'
    )

    with zipfile.ZipFile(destino, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels.encode("utf-8"))
        zf.writestr("xl/workbook.xml", workbook_xml.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels.encode("utf-8"))
        zf.writestr("xl/styles.xml", _xml_styles().encode("utf-8"))
        for idx, sheet in enumerate(sheets, start=1):
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", _xml_sheet(sheet).encode("utf-8"))


def escrever_workbook_xlsx(
    sheets: list[SheetSpec],
    destino: Path,
    *,
    forcar_stdlib: bool = False,
) -> Path:
    """Grava planilha .xlsx com guarda LGPD obrigatória e backend dual (openpyxl + stdlib)."""
    if not sheets:
        raise ValueError("Workbook precisa conter ao menos uma aba.")
    _validar_lgpd_sheets(sheets)
    destino.parent.mkdir(parents=True, exist_ok=True)

    if not forcar_stdlib:
        try:
            _escrever_via_openpyxl(sheets, destino)
            return destino
        except ImportError:
            pass

    _escrever_via_ooxml_stdlib(sheets, destino)
    return destino


def validar_workbook_xlsx(
    caminho: Path,
    *,
    abas_esperadas: list[str] | None = None,
    exigir_formulas: bool = True,
) -> RelatorioValidacaoXlsx:
    """Audita integridade estrutural, fórmulas dinâmicas e ausência de dados LGPD em um .xlsx."""
    erros: list[str] = []
    violacoes_lgpd: list[str] = []
    abas_encontradas: list[str] = []
    total_formulas = 0
    ns = {"m": _NS_MAIN}

    if not caminho.exists():
        return RelatorioValidacaoXlsx(
            caminho=caminho,
            aprovado=False,
            abas_encontradas=[],
            total_formulas=0,
            erros=[f"Arquivo não encontrado: {caminho}"],
            violacoes_lgpd=[],
        )

    with zipfile.ZipFile(caminho, "r") as zf:
        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rel_map = {r.attrib["Id"]: r.attrib["Target"] for r in rels_root}

        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall("m:si", ns):
                shared_strings.append(
                    "".join(t.text or "" for t in si.iter(f"{{{_NS_MAIN}}}t"))
                )

        textos_para_lgpd: list[str] = []
        for s_elem in wb_root.findall(".//m:sheet", ns):
            nome = s_elem.attrib["name"]
            abas_encontradas.append(nome)
            r_id = s_elem.attrib[f"{{{_NS_REL}}}id"]
            target = rel_map[r_id].lstrip("/")
            if not target.startswith("xl/"):
                target = f"xl/{target}"
            s_root = ET.fromstring(zf.read(target))

            for c in s_root.findall(".//m:c", ns):
                ref = c.attrib.get("r", "?")
                f_elem = c.find("m:f", ns)
                v_elem = c.find("m:v", ns)
                is_elem = c.find("m:is", ns)
                c_type = c.attrib.get("t", "")

                if f_elem is not None:
                    total_formulas += 1
                    f_txt = (f_elem.text or "").strip()
                    if not f_txt:
                        erros.append(f"{nome}!{ref}: fórmula vazia")
                    for err_tok in _ERROS_FORMULA:
                        if err_tok in f_txt:
                            erros.append(f"{nome}!{ref}: token de erro '{err_tok}' na fórmula")

                val_txt = ""
                if c_type == "inlineStr" and is_elem is not None:
                    val_txt = "".join(t.text or "" for t in is_elem.iter(f"{{{_NS_MAIN}}}t"))
                elif c_type == "s" and v_elem is not None and v_elem.text is not None:
                    idx_ss = int(v_elem.text)
                    val_txt = shared_strings[idx_ss] if idx_ss < len(shared_strings) else ""
                elif v_elem is not None and v_elem.text is not None:
                    val_txt = v_elem.text

                if val_txt:
                    for err_tok in _ERROS_FORMULA:
                        if err_tok in val_txt:
                            erros.append(f"{nome}!{ref}: valor contém erro de fórmula '{err_tok}'")
                    if c_type in ("inlineStr", "s", "str"):
                        textos_para_lgpd.append(val_txt)

        violacoes_lgpd = verificar_lgpd_em_textos(textos_para_lgpd)
        if violacoes_lgpd:
            erros.append(f"Violações LGPD encontradas no .xlsx: {len(violacoes_lgpd)}")

    if abas_esperadas is not None and abas_encontradas != abas_esperadas:
        erros.append(
            f"Abas divergentes: esperado={abas_esperadas} != encontrado={abas_encontradas}"
        )
    if exigir_formulas and total_formulas == 0:
        erros.append("Nenhuma fórmula dinâmica encontrada no workbook")

    return RelatorioValidacaoXlsx(
        caminho=caminho,
        aprovado=len(erros) == 0 and len(violacoes_lgpd) == 0,
        abas_encontradas=abas_encontradas,
        total_formulas=total_formulas,
        erros=erros,
        violacoes_lgpd=violacoes_lgpd,
    )

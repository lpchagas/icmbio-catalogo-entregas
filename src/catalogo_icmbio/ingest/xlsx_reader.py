"""Leitor determinístico de arquivos .xlsx com fallback stdlib e guarda LGPD."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from catalogo_icmbio.normalize import contem_padrao_lgpd, filtrar_colunas_lgpd

_NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}
_T_TAG = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"
_RID_ATTR = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_RE_SHAREPOINT_ID = re.compile(r";#\d+(?:;#|$)")
_RE_EMAIL_TEXT = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_RE_CPF_TEXT = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b(?!\s*/\s*\d{4}-\d{2})")
_RE_SEI_COMPACTO = re.compile(r"\b\d{11}/\d{4}-\d{2}\b")


def sanitizar_texto_lgpd(texto: str) -> str:
    """Redige eventuais e-mails ou CPFs em textos livres do PETRVS sem afetar números SEI."""
    if not texto:
        return texto
    # Preserva números SEI compactos (11 dígitos/ano-dv) substituindo temporariamente
    seis: list[str] = []

    def _guardar_sei(m: re.Match[str]) -> str:
        seis.append(m.group(0))
        return f"__SEI_REF_{len(seis) - 1}__"

    protegido = _RE_SEI_COMPACTO.sub(_guardar_sei, texto)
    protegido = _RE_EMAIL_TEXT.sub("[REDIGIDO-LGPD-EMAIL]", protegido)
    protegido = _RE_CPF_TEXT.sub("[REDIGIDO-LGPD-CPF]", protegido)
    for idx, sei in enumerate(seis):
        protegido = protegido.replace(f"__SEI_REF_{idx}__", sei)
    return protegido


def limpar_sharepoint(valor: str | None) -> str:
    """Remove ruídos de lookup do SharePoint (ex.: 'CGA;#8' -> 'CGA', 'A;#1;#B;#2' -> 'A; B')."""
    if not valor:
        return ""
    texto = str(valor).strip()
    if ";#" not in texto:
        return texto
    partes = [p.strip() for p in texto.split(";#") if p.strip() and not p.strip().isdigit()]
    return "; ".join(partes)


def normalizar_proc_id(proc_id: str | None) -> str:
    """Normaliza proc_id entre formatos '1.01.1' (CV) e '1011' (Sede) para join determinístico."""
    if not proc_id:
        return ""
    return re.sub(r"[^0-9]", "", str(proc_id).strip())


def _col_letters_to_index(letters: str) -> int:
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
    return idx - 1


def _ler_planilha_stdlib(path: Path, sheet_name: str) -> list[tuple[int, list[str]]]:
    """Lê uma aba .xlsx usando apenas stdlib (zipfile + ElementTree)."""
    with zipfile.ZipFile(path, "r") as z:
        sst: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            sst_root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in sst_root.findall("main:si", _NS):
                sst.append("".join(t.text or "" for t in si.iter(_T_TAG)))

        wb_root = ET.fromstring(z.read("xl/workbook.xml"))
        rels_root = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rel_map = {
            r.attrib["Id"]: r.attrib["Target"]
            for r in rels_root.findall("rel:Relationship", _NS)
        }

        target: str | None = None
        for sh in wb_root.findall(".//main:sheet", _NS):
            if sh.attrib.get("name") == sheet_name:
                raw_target = rel_map[sh.attrib[_RID_ATTR]].lstrip("/")
                target = raw_target if raw_target.startswith("xl/") else f"xl/{raw_target}"
                break

        if target is None:
            disponiveis = [sh.attrib.get("name") for sh in wb_root.findall(".//main:sheet", _NS)]
            raise ValueError(
                f"Aba '{sheet_name}' não encontrada em {path.name}. Disponíveis: {disponiveis}"
            )

        ws_root = ET.fromstring(z.read(target))
        linhas: list[tuple[int, list[str]]] = []
        for row_el in ws_root.findall(".//main:sheetData/main:row", _NS):
            rnum = int(row_el.attrib.get("r", len(linhas) + 1))
            cells: dict[int, str] = {}
            for c_el in row_el.findall("main:c", _NS):
                ref = c_el.attrib.get("r", "")
                col_letters = "".join(ch for ch in ref if ch.isalpha())
                col_idx = _col_letters_to_index(col_letters) if col_letters else len(cells)
                ctype = c_el.attrib.get("t")
                v_el = c_el.find("main:v", _NS)
                if v_el is None:
                    is_el = c_el.find("main:is", _NS)
                    val = "".join(x.text or "" for x in is_el.iter(_T_TAG)) if is_el is not None else ""
                elif ctype == "s":
                    s_idx = int(v_el.text or "0")
                    val = sst[s_idx] if s_idx < len(sst) else ""
                else:
                    val = v_el.text or ""
                cells[col_idx] = val
            if cells:
                width = max(cells.keys()) + 1
                linhas.append((rnum, [cells.get(i, "") for i in range(width)]))
        return linhas


def _ler_planilha_openpyxl(path: Path, sheet_name: str) -> list[tuple[int, list[str]]]:
    """Lê uma aba .xlsx via openpyxl (read_only=True, data_only=True)."""
    import openpyxl  # type: ignore[import-not-found]

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet_name not in wb.sheetnames:
            raise ValueError(
                f"Aba '{sheet_name}' não encontrada em {path.name}. Disponíveis: {wb.sheetnames}"
            )
        ws = wb[sheet_name]
        linhas: list[tuple[int, list[str]]] = []
        for idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
            vals = ["" if v is None else str(v) for v in row]
            if any(v.strip() for v in vals):
                linhas.append((idx, vals))
        return linhas
    finally:
        wb.close()


def ler_aba_xlsx(
    path: Path,
    sheet_name: str,
    *,
    header_row: int = 1,
    validar_lgpd: bool = True,
    redigir_texto_livre_lgpd: bool = False,
) -> list[dict[str, Any]]:
    """Lê uma aba .xlsx retornando lista de dicionários com proteção LGPD obrigatória."""
    try:
        linhas = _ler_planilha_openpyxl(path, sheet_name)
    except ImportError:
        linhas = _ler_planilha_stdlib(path, sheet_name)

    cabecalho: list[str] | None = None
    registros: list[dict[str, Any]] = []

    for rnum, vals in linhas:
        if rnum < header_row:
            continue
        if rnum == header_row:
            cabecalho = [re.sub(r"\s+", " ", v).strip() for v in vals]
            continue
        if cabecalho is None:
            continue
        if not any(v.strip() for v in vals):
            continue
        reg: dict[str, Any] = {"_linha_excel": rnum}
        for idx, col in enumerate(cabecalho):
            if not col:
                continue
            reg[col] = vals[idx].strip() if idx < len(vals) else ""
        registros.append(reg)

    if cabecalho is None:
        raise ValueError(
            f"Cabeçalho na linha {header_row} não encontrado na aba '{sheet_name}' de {path.name}"
        )

    if validar_lgpd and registros:
        registros, _ = filtrar_colunas_lgpd(registros, modo_estrito=True)
        for reg in registros:
            for col, val in list(reg.items()):
                if col == "_linha_excel":
                    continue
                texto = str(val)
                if redigir_texto_livre_lgpd:
                    texto = sanitizar_texto_lgpd(texto)
                    reg[col] = texto
                    # Revalida excluindo números SEI compactos (11 dígitos/ano-dv)
                    sem_sei = _RE_SEI_COMPACTO.sub("", texto)
                    achados = contem_padrao_lgpd(sem_sei)
                else:
                    achados = contem_padrao_lgpd(texto)
                if achados:
                    raise ValueError(
                        f"Violação LGPD em {path.name} [{sheet_name}] linha {reg['_linha_excel']} "
                        f"coluna '{col}': detectado {', '.join(achados)}"
                    )

    return registros

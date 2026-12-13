"""Exportador da Ponte Carta de Serviços (ADR-007 / D8 — Lei nº 13.460/2017 e Decreto nº 9.094/2017).

Regras invioláveis (ADR-007 e skill cgov-carta-servicos):
- CANDIDATO NÃO É SERVIÇO CONFIRMADO: exige validação formal pela unidade responsável;
- Nunca inventar requisito, prazo, etapa, canal ou custo: toda lacuna sem fonte verificada
  recebe literalmente `[⚠️ confirmar com a unidade]`;
- Zero dados pessoais (LGPD RNF-01) em todas as saídas e na leitura sanitizada da base CPS 2024.
"""

from __future__ import annotations

import csv
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from catalogo_icmbio import ROTULO_VERSAO
from catalogo_icmbio.audit import verificar_lgpd_em_textos
from catalogo_icmbio.export.xlsx_writer import (
    CellFormula,
    RelatorioValidacaoXlsx,
    SheetSpec,
    escrever_workbook_xlsx,
    validar_workbook_xlsx,
)
from catalogo_icmbio.ingest.xlsx_reader import sanitizar_texto_lgpd
from catalogo_icmbio.normalize import normalizar_texto_auxiliar

AVISO_CANDIDATO_NAO_E_SERVICO = (
    "AVISO OBRIGATÓRIO (ADR-007 / Lei nº 13.460/2017): CANDIDATO NÃO É SERVIÇO CONFIRMADO. "
    "Toda entrega listada requer validação formal pela unidade responsável antes da publicação na Carta de Serviços / gov.br."
)
LACUNA_CONFIRMAR = "[⚠️ confirmar com a unidade]"

_TERMOS_ATO_LIBERACAO = (
    "autorizacao",
    "licenciamento",
    "licenca",
    "concessao",
    "permissao",
    "anuencia",
    "alvara",
    "credenciamento",
    "termo de compromisso",
    "sisbio",
)

_ABAS_CARTA = [
    "Avisos_e_Resumo",
    "Candidatos_Carta",
    "Fichas_Minimas_L13460",
    "Diagnostico_CPS_2024",
    "Triagem_Externo_Orgao",
]


@dataclass(frozen=True)
class ResultadoExportacaoCarta:
    caminho_xlsx: Path
    caminho_csv_candidatos: Path
    caminho_csv_fichas: Path
    caminho_md_sei: Path
    total_candidatos: int
    total_externo_orgao: int
    total_registros_cps_2024: int
    validacao: RelatorioValidacaoXlsx


def _ler_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _sinalizar_ato_liberacao(nome: str, descricao: str) -> str:
    norm = normalizar_texto_auxiliar(f"{nome} {descricao}")
    if any(t in norm for t in _TERMOS_ATO_LIBERACAO):
        return f"Possível ato público de liberação (Dec. 9.094/2017, art. 11, § 4º) — {LACUNA_CONFIRMAR}"
    return f"Não identificado preliminarmente — {LACUNA_CONFIRMAR}"


def _ler_cps_2024_sanitizado(caminho_cps: Path) -> list[dict[str, str]]:
    """Lê a aba _tbCPS_II da base CPS ago/2024 aplicando sanitização LGPD rigorosa."""
    if not caminho_cps.exists():
        return []
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    t_tag = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"
    rid_attr = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

    with zipfile.ZipFile(caminho_cps, "r") as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter(t_tag)))

        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rel_map = {r.attrib["Id"]: r.attrib["Target"] for r in rels_root}

        target = None
        for s_elem in wb_root.findall(".//m:sheet", ns):
            if s_elem.attrib.get("name") == "_tbCPS_II":
                target = rel_map[s_elem.attrib[rid_attr]].lstrip("/")
                if not target.startswith("xl/"):
                    target = f"xl/{target}"
                break
        if not target:
            return []

        s_root = ET.fromstring(zf.read(target))
        linhas_raw: list[list[str]] = []
        for row in s_root.findall(".//m:sheetData/m:row", ns):
            vals: list[str] = []
            for c in row.findall("m:c", ns):
                ctype = c.attrib.get("t", "")
                v_elem = c.find("m:v", ns)
                if ctype == "s" and v_elem is not None and v_elem.text is not None:
                    txt = shared[int(v_elem.text)]
                elif v_elem is not None and v_elem.text is not None:
                    txt = v_elem.text
                else:
                    txt = ""
                txt = sanitizar_texto_lgpd(txt.replace("_x000D_", " ").strip())
                vals.append(txt)
            if any(vals):
                linhas_raw.append(vals)

    if len(linhas_raw) < 2:
        return []
    headers = linhas_raw[0]
    registros: list[dict[str, str]] = []
    for vals in linhas_raw[1:]:
        row_dict = {
            headers[i]: (vals[i] if i < len(vals) else "")
            for i in range(len(headers))
        }
        registros.append(row_dict)
    return registros


def _sugerir_correspondencia_cps(
    titulo_cps: str,
    candidatos_tokens: list[tuple[str, str, set[str]]],
) -> tuple[str, str]:
    """Heurística meramente diagnóstica (nunca decisora) para confronto preliminar CPS 2024 vs SSOT."""
    tokens_cps = {t for t in normalizar_texto_auxiliar(titulo_cps).split() if len(t) >= 4}
    if not tokens_cps:
        return "", "sem_correspondencia_preliminar"
    melhor_id = ""
    melhor_nome = ""
    melhor_inter = 0
    for eid, nome, toks in candidatos_tokens:
        inter = len(tokens_cps & toks)
        if inter > melhor_inter:
            melhor_inter = inter
            melhor_id = eid
            melhor_nome = nome
    if melhor_inter >= 2:
        return f"{melhor_id} — {melhor_nome}", "sobreposicao_tematica_preliminar_confirmar"
    return "", "sem_correspondencia_preliminar"


def _escrever_csv_pipe(path: Path, headers: list[str], rows: list[list[Any]]) -> None:
    textos = [str(v) for r in rows for v in r if isinstance(v, str) and v.strip()]
    viol = verificar_lgpd_em_textos(textos)
    if viol:
        raise ValueError(f"Violação LGPD bloqueada ao gravar {path.name}: {viol[:3]}")
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter="|")
        writer.writerow(headers)
        for r in rows:
            writer.writerow(["" if v is None else str(v) for v in r])


def exportar_ponte_carta_servicos(
    data_catalog_dir: Path,
    pasta_saida: Path,
    *,
    caminho_cps_2024: Path | None = None,
) -> ResultadoExportacaoCarta:
    """Gera o pacote completo da Ponte Carta de Serviços (ADR-007 / D8) pronto para o SEI 02070.009248/2026-85."""
    entregas = _ler_csv(data_catalog_dir / "entregas.csv")
    familias = {r["id_familia"].strip(): r for r in _ler_csv(data_catalog_dir / "familias.csv")}
    vinculos_ri = _ler_csv(data_catalog_dir / "vinculos_ri.csv")

    ri_por_entrega: dict[str, list[str]] = defaultdict(list)
    for r in vinculos_ri:
        eid = r["id_entrega"].strip()
        disp = r.get("dispositivo_ri", "").strip()
        if disp and disp not in ri_por_entrega[eid]:
            ri_por_entrega[eid].append(disp)

    candidatos = [r for r in entregas if r.get("candidato_carta_servicos", "").strip().lower() == "true"]
    externo_orgao = [
        r for r in entregas
        if r.get("candidato_carta_servicos", "").strip().lower() != "true"
        and r.get("destinatario_tipo", "").strip() == "externo_orgao"
    ]

    pasta_saida.mkdir(parents=True, exist_ok=True)

    # 1. Candidatos_Carta + Fichas_Minimas_L13460
    rows_cand: list[list[Any]] = []
    rows_fichas: list[list[Any]] = []
    candidatos_tokens: list[tuple[str, str, set[str]]] = []

    for ent in sorted(candidatos, key=lambda x: x["id_entrega"]):
        eid = ent["id_entrega"].strip()
        fam_id = ent.get("id_familia", "").strip()
        fam_nome = familias.get(fam_id, {}).get("nome", "")
        nome = ent.get("nome_padronizado", "").strip()
        desc = ent.get("descricao", "").strip()
        dest = ent.get("destinatario_tipo", "").strip()
        tips = ent.get("tipologias_aplicaveis", "").strip()
        ri_txt = "; ".join(ri_por_entrega.get(eid, [])[:5]) or LACUNA_CONFIRMAR
        ato_lib = _sinalizar_ato_liberacao(nome, desc)

        candidatos_tokens.append(
            (eid, nome, {t for t in normalizar_texto_auxiliar(f"{nome} {desc}").split() if len(t) >= 4})
        )

        rows_cand.append(
            [
                eid,
                fam_id,
                fam_nome,
                nome,
                desc,
                dest,
                "candidato",  # nunca promove automaticamente para confirmado_servico
                tips,
                ri_txt,
                ato_lib,
                "CANDIDATO — requer confirmação da unidade responsável",
                "",  # confirmacao_unidade (Sim/Não)
                "",  # unidade_responsavel_validacao
            ]
        )

        # Ficha mínima conforme Lei nº 13.460/2017 (art. 7º, § 2º) e Decreto nº 9.094/2017 (art. 11, § 2º)
        rows_fichas.append(
            [
                eid,
                "CANDIDATO — NÃO CONFIRMADO",
                nome,
                f"SSOT {ROTULO_VERSAO} ({eid}) / RI: {ri_txt}",
                LACUNA_CONFIRMAR,  # Requisitos, documentos, formas e informações (Lei II / Dec II)
                LACUNA_CONFIRMAR,  # fonte_requisitos
                LACUNA_CONFIRMAR,  # Principais etapas do processamento (Lei III / Dec III)
                LACUNA_CONFIRMAR,  # fonte_etapas
                LACUNA_CONFIRMAR,  # Prazo máximo da prestação (Lei IV / Dec IV)
                LACUNA_CONFIRMAR,  # fonte_prazo
                LACUNA_CONFIRMAR,  # Forma de prestação (Lei V / Dec V)
                LACUNA_CONFIRMAR,  # fonte_forma_prestacao
                LACUNA_CONFIRMAR,  # Forma de comunicação com o solicitante (Dec VI)
                LACUNA_CONFIRMAR,  # fonte_comunicacao
                LACUNA_CONFIRMAR,  # Locais e formas de acessar o serviço (Dec VII)
                LACUNA_CONFIRMAR,  # fonte_locais_acesso
                f"Ouvidoria / Fala.BR (canais específicos da unidade: {LACUNA_CONFIRMAR})",  # Lei VI
                "Lei nº 13.460/2017, art. 7º, § 2º, VI",
                ato_lib,
            ]
        )

    # 2. Triagem_Externo_Orgao
    rows_ext_org: list[list[Any]] = []
    for ent in sorted(externo_orgao, key=lambda x: x["id_entrega"]):
        eid = ent["id_entrega"].strip()
        fam_id = ent.get("id_familia", "").strip()
        rows_ext_org.append(
            [
                eid,
                fam_id,
                familias.get(fam_id, {}).get("nome", ""),
                ent.get("nome_padronizado", "").strip(),
                ent.get("destinatario_tipo", "").strip(),
                ent.get("tipologias_aplicaveis", "").strip(),
                f"Avaliar com a unidade se possui atendimento direto a órgão/usuário externo — {LACUNA_CONFIRMAR}",
            ]
        )

    # 3. Diagnostico_CPS_2024 (leitura sanitizada LGPD)
    cps_rows_raw = _ler_cps_2024_sanitizado(caminho_cps_2024) if caminho_cps_2024 else []
    rows_cps: list[list[Any]] = []
    for item in cps_rows_raw:
        titulo = item.get("input_8_prod-serv", "").strip()
        if not titulo:
            continue
        sug_ssot, status_diag = _sugerir_correspondencia_cps(titulo, candidatos_tokens)
        rows_cps.append(
            [
                item.get("ID", ""),
                item.get("Presidência / Diretoria", ""),
                item.get("Coordenação", ""),
                item.get("Descrição da Unidade", ""),
                titulo,
                item.get("input_9_tipoProd-Serv", ""),
                sug_ssot or LACUNA_CONFIRMAR,
                status_diag,
            ]
        )

    # 4. Avisos_e_Resumo (com banner obrigatório e fórmulas dinâmicas)
    last_cand = max(3, len(rows_cand) + 2)  # 1 banner + 1 header
    last_ext = max(2, len(rows_ext_org) + 1)
    last_cps = max(2, len(rows_cps) + 1)

    rows_resumo: list[list[Any]] = [
        ["ENQUADRAMENTO NORMATIVO", "Apoio da Carta no Catálogo (D53)", "Art. 37, p.u., VI (Port. 5.592/2025) — Carta como desdobramento operacional", "Lei nº 13.460/2017, art. 7º; Decreto nº 9.094/2017, art. 11"],
        [f"CANDIDATOS SSOT {ROTULO_VERSAO}", "Total de candidatos exportados", CellFormula(f"=COUNTA(Candidatos_Carta!A3:A{last_cand})", number_format="integer"), "Status inicial obrigatório: candidato (nunca confirmado automaticamente)"],
        [f"CANDIDATOS SSOT {ROTULO_VERSAO}", "Destinatário: externo_cidadao", CellFormula(f'=COUNTIF(Candidatos_Carta!F3:F{last_cand},"externo_cidadao")', number_format="integer"), "Prioridade de consulta às unidades"],
        [f"CANDIDATOS SSOT {ROTULO_VERSAO}", "Destinatário: misto", CellFormula(f'=COUNTIF(Candidatos_Carta!F3:F{last_cand},"misto")', number_format="integer"), "Verificar parcela voltada ao cidadão"],
        [f"CANDIDATOS SSOT {ROTULO_VERSAO}", "Sinalizados como possível ato público de liberação", CellFormula(f'=COUNTIF(Candidatos_Carta!J3:J{last_cand},"Possível*")', number_format="integer"), "Decreto nº 9.094/2017, art. 11, § 4º (exige validação da unidade)"],
        ["TRIAGEM COMPLEMENTAR", "Entregas externo_orgao (fora da lista principal)", CellFormula(f"=COUNTA(Triagem_Externo_Orgao!A2:A{last_ext})", number_format="integer"), "Verificação complementar com Ouvidoria/unidades"],
        ["DIAGNÓSTICO LEGADO", "Itens lidos da base CPS ago/2024 (sanitizados LGPD)", CellFormula(f"=COUNTA(Diagnostico_CPS_2024!A2:A{last_cps})", number_format="integer") if rows_cps else 0, "Fonte: 20240822_CPS - Dados BI_080221_v3.xlsx"],
    ]

    headers_cand = [
        "id_entrega",
        "id_familia",
        "nome_familia",
        "nome_padronizado",
        "descricao",
        "destinatario_tipo",
        "status_carta",
        "tipologias_aplicaveis",
        "dispositivos_ri",
        "sinal_ato_publico_liberacao",
        "aviso_governanca",
        "confirmacao_unidade",
        "unidade_responsavel_validacao",
    ]
    headers_fichas = [
        "id_entrega",
        "status_validacao",
        "servico_oferecido_L13460_I",
        "fonte_servico",
        "requisitos_documentos_acesso_L13460_II",
        "fonte_requisitos",
        "principais_etapas_L13460_III",
        "fonte_etapas",
        "prazo_maximo_L13460_IV",
        "fonte_prazo",
        "forma_prestacao_L13460_V",
        "fonte_forma_prestacao",
        "forma_comunicacao_D9094_VI",
        "fonte_comunicacao",
        "locais_formas_acesso_D9094_VII",
        "fonte_locais_acesso",
        "locais_manifestacao_L13460_VI",
        "fonte_manifestacao",
        "ato_publico_liberacao_D9094_p4",
    ]

    sheets = [
        SheetSpec(
            name="Avisos_e_Resumo",
            banner_rows=[[AVISO_CANDIDATO_NAO_E_SERVICO]],
            headers=["Bloco", "Indicador", "Valor", "Observação / Base Legal"],
            rows=rows_resumo,
            auto_filter=False,
        ),
        SheetSpec(
            name="Candidatos_Carta",
            banner_rows=[[AVISO_CANDIDATO_NAO_E_SERVICO]],
            headers=headers_cand,
            rows=rows_cand,
        ),
        SheetSpec(
            name="Fichas_Minimas_L13460",
            banner_rows=[[f"{AVISO_CANDIDATO_NAO_E_SERVICO} Lacunas marcadas com {LACUNA_CONFIRMAR}."]],
            headers=headers_fichas,
            rows=rows_fichas,
        ),
        SheetSpec(
            name="Diagnostico_CPS_2024",
            headers=[
                "id_cps_2024",
                "diretoria_cps",
                "coordenacao_cps",
                "unidade_cps",
                "produto_servico_cps_2024",
                "tipo_cps_2024",
                "candidato_ssot_sugerido_preliminar",
                "diagnostico_preliminar",
            ],
            rows=rows_cps,
        ),
        SheetSpec(
            name="Triagem_Externo_Orgao",
            headers=[
                "id_entrega",
                "id_familia",
                "nome_familia",
                "nome_padronizado",
                "destinatario_tipo",
                "tipologias_aplicaveis",
                "orientacao_triagem",
            ],
            rows=rows_ext_org,
        ),
    ]

    destino_xlsx = pasta_saida / "ponte_carta_servicos_d8.xlsx"
    escrever_workbook_xlsx(sheets, destino_xlsx)
    validacao = validar_workbook_xlsx(destino_xlsx, abas_esperadas=_ABAS_CARTA, exigir_formulas=True)
    if not validacao.aprovado:
        raise ValueError(f"Planilha Carta de Serviços reprovada na validação: {validacao.erros}")

    csv_cand = pasta_saida / "candidatos_carta.csv"
    csv_fichas = pasta_saida / "fichas_minimas_carta.csv"
    _escrever_csv_pipe(csv_cand, headers_cand, rows_cand)
    _escrever_csv_pipe(csv_fichas, headers_fichas, rows_fichas)

    # Caderno Markdown pronto para instrução do SEI 02070.009248/2026-85
    fam_counts = Counter(r[1] for r in rows_cand)
    md_lines = [
        "# Caderno D8 — Ponte Catálogo Mestre ↔ Carta de Serviços ao Usuário (SEI 02070.009248/2026-85)",
        "",
        f"> [!IMPORTANT]\n> **{AVISO_CANDIDATO_NAO_E_SERVICO}**",
        "",
        "## 1. Enquadramento Normativo e Metodológico",
        "- A Carta de Serviços ao Usuário (Lei nº 13.460/2017, art. 7º; Decreto nº 9.094/2017, art. 11) é tratada pela CGOV como desdobramento operacional do Catálogo de Produtos e Serviços (Art. 37, parágrafo único, VI, da Portaria ICMBio nº 5.592/2025; decisão D53).",
        f"- **Regras invioláveis aplicadas:** (i) nenhum candidato foi promovido a serviço confirmado; (ii) todos os campos sem fonte verificada constam como `{LACUNA_CONFIRMAR}`; (iii) zero dados pessoais (LGPD).",
        "",
        f"## 2. Volumetria do Levantamento (SSOT `{ROTULO_VERSAO}`)",
        f"- **Candidatos a serviços externos (`candidato_carta_servicos=True`):** {len(rows_cand)}",
        f"- **Entregas `externo_orgao` para triagem complementar:** {len(rows_ext_org)}",
        f"- **Itens legados lidos da base CPS ago/2024 (sanitizados LGPD):** {len(rows_cps)}",
        "",
        "| Família | Candidatos Carta de Serviços |",
        "|---|---:|",
    ]
    for fam_id, qtd in sorted(fam_counts.items()):
        md_lines.append(f"| `{fam_id}` — {familias.get(fam_id, {}).get('nome', '')} | {qtd} |")

    md_lines.extend(
        [
            "",
            "## 3. Conteúdo Mínimo das Fichas (Lei nº 13.460/2017, art. 7º, § 2º e Decreto nº 9.094/2017, art. 11, § 2º)",
            "Cada um dos candidatos listados em `ponte_carta_servicos_d8.xlsx` (aba `Fichas_Minimas_L13460`) e `fichas_minimas_carta.csv` (delimitador `|`) traz os 8 campos mínimos exigidos em lei com coluna de fonte ao lado e marcação explícita de lacunas para consulta às unidades.",
            "",
            "## 4. Próximos Passos para Juntada ao SEI `02070.009248/2026-85`",
            "1. Encaminhar `ponte_carta_servicos_d8.xlsx` às Diretorias, GRs, CNPCs e UCs/NGIs para preenchimento das colunas `confirmacao_unidade` e dos campos marcados com `[⚠️ confirmar com a unidade]`.",
            "2. Confrontar os retornos validados com a Ouvidoria/SIC e atualizar as páginas oficiais no portal `gov.br`.",
        ]
    )
    md_text = "\n".join(md_lines)
    if verificar_lgpd_em_textos([md_text]):
        raise ValueError("Violação LGPD detectada no caderno D8 Markdown.")
    destino_md = pasta_saida / "caderno_d8_carta_servicos_sei.md"
    destino_md.write_text(md_text, encoding="utf-8")

    return ResultadoExportacaoCarta(
        caminho_xlsx=destino_xlsx,
        caminho_csv_candidatos=csv_cand,
        caminho_csv_fichas=csv_fichas,
        caminho_md_sei=destino_md,
        total_candidatos=len(rows_cand),
        total_externo_orgao=len(rows_ext_org),
        total_registros_cps_2024=len(rows_cps),
        validacao=validacao,
    )

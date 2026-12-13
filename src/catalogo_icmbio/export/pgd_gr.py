"""Exportador da Visão PGD / Gerências Regionais (ADR-006 / D4 — substitui Equalizador CGOV)."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from catalogo_icmbio import ARQUIVO_VISAO_PGD_GRS, ROTULO_VERSAO
from catalogo_icmbio.audit import verificar_lgpd_em_textos
from catalogo_icmbio.export.xlsx_writer import (
    CellFormula,
    RelatorioValidacaoXlsx,
    SheetSpec,
    escrever_workbook_xlsx,
    validar_workbook_xlsx,
)
from catalogo_icmbio.schemas import TipologiaUORG

TIPOLOGIAS_REGIONAIS: tuple[TipologiaUORG, ...] = (
    TipologiaUORG.GR_DAS_SAT,
    TipologiaUORG.COAGR_DILOC_SEFIN,
    TipologiaUORG.CT_SAP_CT,
)

_FAMILIAS_TEMATICAS_SAT: set[str] = {
    "FAM-PRO",
    "FAM-MIF",
    "FAM-PLG",
    "FAM-IMP",
    "FAM-SOC",
    "FAM-CON",
    "FAM-PCI",
}


@dataclass(frozen=True)
class ResultadoExportacaoPGDGR:
    caminho_xlsx: Path
    caminho_md: Path
    tipologias_exportadas: list[str]
    total_entregas_regionais: int
    total_sat_atual: int
    total_propostas_ampliacao_sat: int
    total_de_para_equalizador: int
    validacao: RelatorioValidacaoXlsx


def _ler_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _carregar_ssot_completo(data_catalog_dir: Path) -> dict[str, Any]:
    entregas = {r["id_entrega"].strip(): r for r in _ler_csv(data_catalog_dir / "entregas.csv")}
    familias = {r["id_familia"].strip(): r for r in _ler_csv(data_catalog_dir / "familias.csv")}
    aplicabilidades = _ler_csv(data_catalog_dir / "aplicabilidade_uorg.csv")
    vinculos_ri = _ler_csv(data_catalog_dir / "vinculos_ri.csv")
    de_para = _ler_csv(data_catalog_dir / "de_para_legado.csv")
    return {
        "entregas": entregas,
        "familias": familias,
        "aplicabilidades": aplicabilidades,
        "vinculos_ri": vinculos_ri,
        "de_para": de_para,
    }


def _montar_linhas_portfolio(
    tipologia: TipologiaUORG,
    ssot: dict[str, Any],
) -> list[list[Any]]:
    detalhes_por_entrega: dict[str, set[str]] = defaultdict(set)
    for row in ssot["aplicabilidades"]:
        if row["tipologia_uorg"].strip() == tipologia.value:
            det = row.get("detalhe_uorg", "").strip()
            if det:
                detalhes_por_entrega[row["id_entrega"].strip()].add(det)
            else:
                detalhes_por_entrega[row["id_entrega"].strip()].add(tipologia.value)

    ri_por_entrega: dict[str, list[str]] = defaultdict(list)
    for row in ssot["vinculos_ri"]:
        if row["tipologia_aplicavel"].strip() == tipologia.value:
            disp = row.get("dispositivo_ri", "").strip()
            if disp and disp not in ri_por_entrega[row["id_entrega"].strip()]:
                ri_por_entrega[row["id_entrega"].strip()].append(disp)

    linhas: list[list[Any]] = []
    for eid in sorted(detalhes_por_entrega):
        ent = ssot["entregas"].get(eid)
        if not ent:
            continue
        fam_id = ent.get("id_familia", "")
        fam_nome = ssot["familias"].get(fam_id, {}).get("nome", "")
        subunidades = "; ".join(sorted(detalhes_por_entrega[eid]))
        disps = "; ".join(ri_por_entrega.get(eid, [])[:6])
        linhas.append(
            [
                eid,
                fam_id,
                fam_nome,
                ent.get("nome_padronizado", ""),
                ent.get("descricao", ""),
                ent.get("unidade_medida", ""),
                ent.get("natureza", ""),
                subunidades,
                disps,
                ent.get("proc_id_cv", ""),
                ent.get("codigos_legados", ""),
                ent.get("status_homologacao", ""),
            ]
        )
    return linhas


def exportar_visao_pgd_gr(
    data_catalog_dir: Path,
    pasta_saida: Path,
    *,
    tipologia: TipologiaUORG | None = None,
) -> ResultadoExportacaoPGDGR:
    """Exporta a Visão PGD parametrizada por tipologia (ADR-006 / D4), substituindo o Equalizador."""
    ssot = _carregar_ssot_completo(data_catalog_dir)
    pasta_saida.mkdir(parents=True, exist_ok=True)

    # Modo tipologia individual (cobre qualquer uma das 8 tipologias do RI)
    if tipologia is not None:
        linhas_port = _montar_linhas_portfolio(tipologia, ssot)
        last_p = max(2, len(linhas_port) + 1)
        linhas_ri = [
            [r["id_entrega"], r["dispositivo_ri"], r["artigos"], r["tipologia_aplicavel"], r["bloco_origem"]]
            for r in ssot["vinculos_ri"]
            if r["tipologia_aplicavel"].strip() == tipologia.value
        ]
        entregas_ids = {row[0] for row in linhas_port}
        linhas_dp = [
            [r["bloco"], r["codigo_legado"], r["familia_legada"], r["nome_legado"], r["id_entrega_mestre"], r["observacao"]]
            for r in ssot["de_para"]
            if r["id_entrega_mestre"].strip() in entregas_ids
        ]
        aba_port = f"Portfolio_{tipologia.value}"[:31]
        rows_res = [
            ["Tipologia RI", tipologia.value, "Portaria ICMBio nº 5.592/2025"],
            ["Total de entregas aplicáveis", CellFormula(f"=COUNTA({aba_port}!A2:A{last_p})", number_format="integer"), f"Fonte: SSOT {ROTULO_VERSAO}"],
            ["Entregas com proc_id_cv", CellFormula(f'=COUNTIF({aba_port}!J2:J{last_p},"<>")', number_format="integer"), "Vínculo Cadeia de Valor"],
        ]
        sheets = [
            SheetSpec(name="Resumo_PGD", headers=["Indicador", "Valor", "Observação"], rows=rows_res, auto_filter=False),
            SheetSpec(
                name=aba_port,
                headers=[
                    "id_entrega", "id_familia", "nome_familia", "nome_padronizado", "descricao",
                    "unidade_medida", "natureza", "subunidades_detalhe", "dispositivos_ri",
                    "proc_id_cv", "codigos_legados", "status_homologacao",
                ],
                rows=linhas_port,
            ),
            SheetSpec(
                name="Vinculos_RI",
                headers=["id_entrega", "dispositivo_ri", "artigos", "tipologia_aplicavel", "bloco_origem"],
                rows=linhas_ri,
            ),
            SheetSpec(
                name="De_Para_Legado",
                headers=["bloco", "codigo_legado", "familia_legada", "nome_legado", "id_entrega_mestre", "observacao"],
                rows=linhas_dp,
            ),
        ]
        destino_xlsx = pasta_saida / f"visao_pgd_{tipologia.value}.xlsx"
        escrever_workbook_xlsx(sheets, destino_xlsx)
        validacao = validar_workbook_xlsx(destino_xlsx, exigir_formulas=True)
        if not validacao.aprovado:
            raise ValueError(f"Visão PGD reprovada na validação: {validacao.erros}")
        destino_md = pasta_saida / f"resumo_visao_pgd_{tipologia.value}.md"
        md_txt = (
            f"# Visão PGD — Tipologia `{tipologia.value}`\n\n"
            f"- **Entregas aplicáveis (SSOT):** {len(linhas_port)}\n"
            f"- **Vínculos RI:** {len(linhas_ri)}\n"
            f"- **Mapeamentos De-Para:** {len(linhas_dp)}\n"
            f"- **Planilha gerada:** `{destino_xlsx.name}`\n"
        )
        destino_md.write_text(md_txt, encoding="utf-8")
        return ResultadoExportacaoPGDGR(
            caminho_xlsx=destino_xlsx,
            caminho_md=destino_md,
            tipologias_exportadas=[tipologia.value],
            total_entregas_regionais=len(linhas_port),
            total_sat_atual=0,
            total_propostas_ampliacao_sat=0,
            total_de_para_equalizador=len(linhas_dp),
            validacao=validacao,
        )

    # Modo padrão: Pacote consolidado PGD / Gerências Regionais (ADR-006 / D4)
    port_gr = _montar_linhas_portfolio(TipologiaUORG.GR_DAS_SAT, ssot)
    port_coagr = _montar_linhas_portfolio(TipologiaUORG.COAGR_DILOC_SEFIN, ssot)
    port_ct = _montar_linhas_portfolio(TipologiaUORG.CT_SAP_CT, ssot)

    # Identificação das entregas atuais SAT-GR e propostas de ampliação (achado NT nº 03/2026)
    ids_sat_atual: set[str] = {
        r["id_entrega"].strip()
        for r in ssot["aplicabilidades"]
        if r["tipologia_uorg"].strip() == TipologiaUORG.GR_DAS_SAT.value
        and "SAT" in r.get("detalhe_uorg", "").upper()
    }
    ids_gr_ou_ct: set[str] = {row[0] for row in port_gr} | {row[0] for row in port_ct}

    rows_sat: list[list[Any]] = []
    for eid in sorted(ids_sat_atual):
        ent = ssot["entregas"][eid]
        fam_id = ent.get("id_familia", "")
        rows_sat.append(
            [
                "ATUAL_SAT_GR",
                eid,
                fam_id,
                ssot["familias"].get(fam_id, {}).get("nome", ""),
                ent.get("nome_padronizado", ""),
                ent.get("unidade_medida", ""),
                f"Já vinculada a SAT-GR no SSOT {ROTULO_VERSAO}",
                "manter_no_portfolio_sat",
            ]
        )

    propostas_sat_count = 0
    for eid in sorted(ids_gr_ou_ct - ids_sat_atual):
        ent = ssot["entregas"].get(eid)
        if not ent:
            continue
        fam_id = ent.get("id_familia", "")
        if fam_id not in _FAMILIAS_TEMATICAS_SAT:
            continue
        propostas_sat_count += 1
        rows_sat.append(
            [
                "CANDIDATA_AMPLIACAO_SAT_GR",
                eid,
                fam_id,
                ssot["familias"].get(fam_id, {}).get("nome", ""),
                ent.get("nome_padronizado", ""),
                ent.get("unidade_medida", ""),
                "Entrega temática regional (GR/CT) candidata à extensão para SAT-GR (NT nº 03/2026 — Art. 12 RI)",
                "PROPOSTA_PARA_OFICINA_NAO_HOMOLOGADA",
            ]
        )

    rows_dp_eq = [
        [r["bloco"], r["codigo_legado"], r["familia_legada"], r["nome_legado"], r["id_entrega_mestre"], r["observacao"]]
        for r in ssot["de_para"]
        if r["bloco"].strip().upper() in ("EQUALIZADOR", "GR_V4")
    ]

    tip_reg_vals = {t.value for t in TIPOLOGIAS_REGIONAIS}
    rows_ri_reg = [
        [r["id_entrega"], r["dispositivo_ri"], r["artigos"], r["tipologia_aplicavel"], r["bloco_origem"]]
        for r in ssot["vinculos_ri"]
        if r["tipologia_aplicavel"].strip() in tip_reg_vals
    ]

    last_gr = max(2, len(port_gr) + 1)
    last_coagr = max(2, len(port_coagr) + 1)
    last_ct = max(2, len(port_ct) + 1)
    last_sat = max(2, len(rows_sat) + 1)
    last_dp = max(2, len(rows_dp_eq) + 1)

    rows_resumo: list[list[Any]] = [
        ["TIPOLOGIAS REGIONAIS (RI Arts. 10–17)", "GR / DAS / SAT (gr_das_sat)", CellFormula(f"=COUNTA(Portfolio_GR_DAS_SAT!A2:A{last_gr})", number_format="integer"), "Arts. 10–12 da Portaria nº 5.592/2025"],
        ["TIPOLOGIAS REGIONAIS (RI Arts. 10–17)", "COAGR / DILOC / SEFIN (coagr_diloc_sefin)", CellFormula(f"=COUNTA(Portfolio_COAGR_DILOC_SEFIN!A2:A{last_coagr})", number_format="integer"), "Arts. 13–15 da Portaria nº 5.592/2025"],
        ["TIPOLOGIAS REGIONAIS (RI Arts. 10–17)", "CT / SAP-CT (ct_sap_ct)", CellFormula(f"=COUNTA(Portfolio_CT_SAP_CT!A2:A{last_ct})", number_format="integer"), "Arts. 16–17 da Portaria nº 5.592/2025"],
        ["TIPOLOGIAS REGIONAIS (RI Arts. 10–17)", "Soma de vínculos nas 3 tipologias", CellFormula("=SUM(C2:C4)", number_format="integer"), "Substitui o Equalizador CGOV (ADR-006 / D4)"],
        ["PRIORIDADE D4 — AMPLIAÇÃO SAT-GR", "Entregas atuais vinculadas a SAT-GR", CellFormula(f'=COUNTIF(Ampliacao_SAT_GR!A2:A{last_sat},"ATUAL_SAT_GR")', number_format="integer"), "Subdimensionamento apontado na NT nº 03/2026"],
        ["PRIORIDADE D4 — AMPLIAÇÃO SAT-GR", "Candidatas à ampliação do portfólio SAT-GR", CellFormula(f'=COUNTIF(Ampliacao_SAT_GR!A2:A{last_sat},"CANDIDATA_AMPLIACAO_SAT_GR")', number_format="integer"), "Para validação em oficinas GR-1 a GR-5"],
        ["RASTREABILIDADE LEGADO", "Registros De-Para (Equalizador + GR v4)", CellFormula(f"=COUNTA(De_Para_Equalizador!A2:A{last_dp})", number_format="integer"), "100% dos 184 itens do Equalizador absorvidos"],
    ]

    headers_port = [
        "id_entrega",
        "id_familia",
        "nome_familia",
        "nome_padronizado",
        "descricao",
        "unidade_medida",
        "natureza",
        "subunidades_detalhe",
        "dispositivos_ri",
        "proc_id_cv",
        "codigos_legados",
        "status_homologacao",
    ]

    abas_esperadas = [
        "Resumo_GR",
        "Portfolio_GR_DAS_SAT",
        "Portfolio_COAGR_DILOC_SEFIN",
        "Portfolio_CT_SAP_CT",
        "Ampliacao_SAT_GR",
        "De_Para_Equalizador",
        "Vinculos_RI",
    ]

    sheets = [
        SheetSpec(
            name="Resumo_GR",
            banner_rows=[
                [
                    f"VISÃO PGD / GERÊNCIAS REGIONAIS (ADR-006 / D4) — Substitui o Equalizador CGOV a partir do Catálogo Mestre {ROTULO_VERSAO}",
                ]
            ],
            headers=["Seção", "Indicador", "Quantidade", "Referência / Observação"],
            rows=rows_resumo,
            auto_filter=False,
        ),
        SheetSpec(name="Portfolio_GR_DAS_SAT", headers=headers_port, rows=port_gr),
        SheetSpec(name="Portfolio_COAGR_DILOC_SEFIN", headers=headers_port, rows=port_coagr),
        SheetSpec(name="Portfolio_CT_SAP_CT", headers=headers_port, rows=port_ct),
        SheetSpec(
            name="Ampliacao_SAT_GR",
            banner_rows=[
                [
                    "PRIORIDADE D4 (NT nº 03/2026/CGOV): Entregas marcadas como CANDIDATA_AMPLIACAO_SAT_GR dependem de validação nas oficinas das GR-1 a GR-5.",
                ]
            ],
            headers=[
                "situacao_sat",
                "id_entrega",
                "id_familia",
                "nome_familia",
                "nome_padronizado",
                "unidade_medida",
                "justificativa_tecnica",
                "status_deliberacao",
            ],
            rows=rows_sat,
        ),
        SheetSpec(
            name="De_Para_Equalizador",
            headers=["bloco", "codigo_legado", "familia_legada", "nome_legado", "id_entrega_mestre", "observacao"],
            rows=rows_dp_eq,
        ),
        SheetSpec(
            name="Vinculos_RI",
            headers=["id_entrega", "dispositivo_ri", "artigos", "tipologia_aplicavel", "bloco_origem"],
            rows=rows_ri_reg,
        ),
    ]

    destino_xlsx = pasta_saida / ARQUIVO_VISAO_PGD_GRS
    escrever_workbook_xlsx(sheets, destino_xlsx)
    validacao = validar_workbook_xlsx(destino_xlsx, abas_esperadas=abas_esperadas, exigir_formulas=True)
    if not validacao.aprovado:
        raise ValueError(f"Visão PGD/GRs reprovada na validação automática: {validacao.erros}")

    entregas_unicas_reg = {r[0] for r in port_gr} | {r[0] for r in port_coagr} | {r[0] for r in port_ct}
    fam_sat_counter = Counter(r[2] for r in rows_sat if r[0] == "CANDIDATA_AMPLIACAO_SAT_GR")

    md_lines = [
        "# Visão PGD / Gerências Regionais — Substituição do Equalizador CGOV (ADR-006 / D4)",
        "",
        "## Resumo Executivo",
        f"- **Entregas únicas nas 3 tipologias regionais:** {len(entregas_unicas_reg)}",
        f"  - `gr_das_sat` (Arts. 10–12 RI): **{len(port_gr)}** entregas",
        f"  - `coagr_diloc_sefin` (Arts. 13–15 RI): **{len(port_coagr)}** entregas",
        f"  - `ct_sap_ct` (Arts. 16–17 RI): **{len(port_ct)}** entregas",
        f"- **Rastreabilidade De-Para (Equalizador + GR v4):** {len(rows_dp_eq)} registros",
        f"- **Vínculos RI regionais:** {len(rows_ri_reg)}",
        "",
        "## Prioridade D4 — Ampliação do Portfólio `SAT-GR` (NT nº 03/2026/CGOV)",
        f"- **Portfólio SAT-GR atual no SSOT:** {len(ids_sat_atual)} entregas",
        f"- **Candidatas temáticas sugeridas para ampliação em oficina:** {propostas_sat_count} entregas (status `PROPOSTA_PARA_OFICINA_NAO_HOMOLOGADA`)",
        "",
        "| Família | Candidatas à ampliação SAT-GR |",
        "|---|---:|",
    ]
    for fam_id, qtd in sorted(fam_sat_counter.items()):
        md_lines.append(f"| `{fam_id}` | {qtd} |")
    md_lines.append("")
    md_lines.append(f"Planilha gerada: `{destino_xlsx.name}` (validação automática: **APROVADA**, {validacao.total_formulas} fórmulas).")

    md_text = "\n".join(md_lines)
    if verificar_lgpd_em_textos([md_text]):
        raise ValueError("Violação LGPD detectada no resumo Markdown da Visão PGD/GR.")
    destino_md = pasta_saida / "resumo_visao_pgd_grs.md"
    destino_md.write_text(md_text, encoding="utf-8")

    return ResultadoExportacaoPGDGR(
        caminho_xlsx=destino_xlsx,
        caminho_md=destino_md,
        tipologias_exportadas=[t.value for t in TIPOLOGIAS_REGIONAIS],
        total_entregas_regionais=len(entregas_unicas_reg),
        total_sat_atual=len(ids_sat_atual),
        total_propostas_ampliacao_sat=propostas_sat_count,
        total_de_para_equalizador=len(rows_dp_eq),
        validacao=validacao,
    )

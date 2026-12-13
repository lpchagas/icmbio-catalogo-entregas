"""Exportador do Pacote Cadeia de Valor / DFT (RF-12 — SEI 02070.005259/2024-24)."""

from __future__ import annotations

import csv
from collections import Counter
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
from catalogo_icmbio.ingest.models_raw import RawProcessoCV
from catalogo_icmbio.ingest.xlsx_reader import normalizar_proc_id

_ABAS_CV_DFT = [
    "Resumo_CV_DFT",
    "Matriz_Entrega_CV_DFT",
    "Processos_CV_Sem_Entrega",
    "Backlog_Sem_CV",
]


@dataclass(frozen=True)
class ResultadoExportacaoCVDFT:
    caminho_xlsx: Path
    caminho_csv: Path
    caminho_md: Path
    total_entregas: int
    total_com_cv: int
    total_com_dft: int
    total_processos_cv: int
    processos_cv_cobertos: int
    validacao: RelatorioValidacaoXlsx


def _ler_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def exportar_pacote_cadeia_valor_dft(
    data_catalog_dir: Path,
    processos_cv: list[RawProcessoCV],
    pasta_saida: Path,
) -> ResultadoExportacaoCVDFT:
    """Gera o extrato cruzado id_entrega <-> proc_id_cv <-> entrega_dft_associada <-> unidade_medida."""
    entregas = _ler_csv(data_catalog_dir / "entregas.csv")
    familias = {r["id_familia"].strip(): r for r in _ler_csv(data_catalog_dir / "familias.csv")}
    cv_por_norm = {p.proc_id_norm: p for p in processos_cv if p.proc_id_norm}

    pasta_saida.mkdir(parents=True, exist_ok=True)

    rows_matriz: list[list[Any]] = []
    rows_backlog: list[list[Any]] = []
    procs_cobertos: set[str] = set()
    com_cv = 0
    com_dft = 0

    for ent in sorted(entregas, key=lambda x: x["id_entrega"]):
        eid = ent["id_entrega"].strip()
        fam_id = ent.get("id_familia", "").strip()
        fam_nome = familias.get(fam_id, {}).get("nome", "")
        nome = ent.get("nome_padronizado", "").strip()
        unid = ent.get("unidade_medida", "").strip()
        nat = ent.get("natureza", "").strip()
        proc_raw = ent.get("proc_id_cv", "").strip()
        proc_norm = normalizar_proc_id(proc_raw)
        dft = ent.get("entrega_dft_associada", "").strip()
        tips = ent.get("tipologias_aplicaveis", "").strip()
        legados = ent.get("codigos_legados", "").strip()

        proc_obj = cv_por_norm.get(proc_norm) if proc_norm else None
        if proc_obj:
            com_cv += 1
            procs_cobertos.add(proc_obj.proc_id_norm)
            proc_id_fmt = proc_obj.proc_id
            macro_id = proc_obj.macro_id
            macro_nome = proc_obj.macroprocesso
            proc_nome = proc_obj.processo
            proc_tipo = proc_obj.proc_tipo
            lider = proc_obj.lider_sigla
        else:
            if proc_raw:
                com_cv += 1
            proc_id_fmt = proc_raw
            macro_id = ""
            macro_nome = ""
            proc_nome = ""
            proc_tipo = ""
            lider = ""

        if dft:
            com_dft += 1

        if proc_id_fmt and dft:
            situacao = "CV_E_DFT"
        elif proc_id_fmt:
            situacao = "APENAS_CV"
        elif dft:
            situacao = "APENAS_DFT"
        else:
            situacao = "SEM_CV_E_SEM_DFT"

        rows_matriz.append(
            [
                eid,
                fam_id,
                fam_nome,
                nome,
                unid,
                nat,
                proc_id_fmt,
                macro_id,
                macro_nome,
                proc_nome,
                proc_tipo,
                lider,
                dft,
                situacao,
                tips,
            ]
        )

        if not proc_id_fmt:
            origem_sede = "SEDE_V4" in legados
            rows_backlog.append(
                [
                    eid,
                    fam_id,
                    nome,
                    unid,
                    tips,
                    "Sim (pendência D3 — atualizar Cadeia de Valor)" if origem_sede else "Não (bloco regional/campo)",
                    legados,
                ]
            )

    rows_cv_sem_entrega: list[list[Any]] = []
    for p in sorted(processos_cv, key=lambda x: x.proc_id):
        if p.proc_id_norm not in procs_cobertos:
            rows_cv_sem_entrega.append(
                [
                    p.proc_id,
                    p.macro_id,
                    p.macroprocesso,
                    p.processo,
                    p.proc_tipo,
                    p.lider_sigla,
                    p.colaborador_sigla,
                ]
            )

    last_mat = max(2, len(rows_matriz) + 1)
    last_sem_ent = max(2, len(rows_cv_sem_entrega) + 1)
    last_back = max(2, len(rows_backlog) + 1)

    rows_resumo: list[list[Any]] = [
        ["COBERTURA DO CATÁLOGO", f"Total de entregas no SSOT {ROTULO_VERSAO}", CellFormula(f"=COUNTA(Matriz_Entrega_CV_DFT!A2:A{last_mat})", number_format="integer"), CellFormula("=1", number_format="percent"), "Base completa"],
        ["COBERTURA DO CATÁLOGO", "Entregas com CV e DFT (CV_E_DFT)", CellFormula(f'=COUNTIF(Matriz_Entrega_CV_DFT!N2:N{last_mat},"CV_E_DFT")', number_format="integer"), CellFormula("=IFERROR(C3/$C$2,0)", number_format="percent"), "Alinhamento integral CV + DFT"],
        ["COBERTURA DO CATÁLOGO", "Entregas apenas com CV (APENAS_CV)", CellFormula(f'=COUNTIF(Matriz_Entrega_CV_DFT!N2:N{last_mat},"APENAS_CV")', number_format="integer"), CellFormula("=IFERROR(C4/$C$2,0)", number_format="percent"), "Falta vincular entrega DFT"],
        ["COBERTURA DO CATÁLOGO", "Entregas sem CV e sem DFT", CellFormula(f'=COUNTIF(Matriz_Entrega_CV_DFT!N2:N{last_mat},"SEM_CV_E_SEM_DFT")', number_format="integer"), CellFormula("=IFERROR(C5/$C$2,0)", number_format="percent"), "Backlog prioritário (GR/CNPC/UC/8 Sede D3)"],
        ["COBERTURA DA CADEIA DE VALOR", "Total de processos na Cadeia de Valor v2", len(processos_cv), CellFormula("=1", number_format="percent"), "Fonte: 00_cadeia-valor-icmbio_v2.xlsx"],
        ["COBERTURA DA CADEIA DE VALOR", "Processos CV ainda sem entrega vinculada", CellFormula(f"=COUNTA(Processos_CV_Sem_Entrega!A2:A{last_sem_ent})", number_format="integer") if rows_cv_sem_entrega else 0, CellFormula("=IFERROR(C7/$C$6,0)", number_format="percent"), "Insumo SEI 02070.005259/2024-24"],
        ["BACKLOG D3 (SEDE)", "Entregas da Sede sem proc_id_cv", CellFormula(f'=COUNTIF(Backlog_Sem_CV!F2:F{last_back},"Sim*")', number_format="integer"), "", "Registradas na decisão D3"],
    ]

    headers_matriz = [
        "id_entrega",
        "id_familia",
        "nome_familia",
        "nome_padronizado",
        "unidade_medida",
        "natureza",
        "proc_id_cv",
        "macro_id",
        "macroprocesso",
        "processo_cv",
        "proc_tipo",
        "lider_sigla",
        "entrega_dft_associada",
        "situacao_cv_dft",
        "tipologias_aplicaveis",
    ]

    sheets = [
        SheetSpec(
            name="Resumo_CV_DFT",
            headers=["Bloco", "Indicador", "Quantidade", "Percentual", "Observação"],
            rows=rows_resumo,
            auto_filter=False,
        ),
        SheetSpec(name="Matriz_Entrega_CV_DFT", headers=headers_matriz, rows=rows_matriz),
        SheetSpec(
            name="Processos_CV_Sem_Entrega",
            headers=["proc_id", "macro_id", "macroprocesso", "processo", "proc_tipo", "lider_sigla", "colaborador_sigla"],
            rows=rows_cv_sem_entrega,
        ),
        SheetSpec(
            name="Backlog_Sem_CV",
            headers=["id_entrega", "id_familia", "nome_padronizado", "unidade_medida", "tipologias_aplicaveis", "origem_sede_d3", "codigos_legados"],
            rows=rows_backlog,
        ),
    ]

    destino_xlsx = pasta_saida / "extrato_cadeia_valor_dft.xlsx"
    escrever_workbook_xlsx(sheets, destino_xlsx)
    validacao = validar_workbook_xlsx(destino_xlsx, abas_esperadas=_ABAS_CV_DFT, exigir_formulas=True)
    if not validacao.aprovado:
        raise ValueError(f"Extrato CV/DFT reprovado na validação: {validacao.erros}")

    destino_csv = pasta_saida / "extrato_cadeia_valor_dft.csv"
    textos_csv = [str(v) for r in rows_matriz for v in r if isinstance(v, str) and v.strip()]
    if verificar_lgpd_em_textos(textos_csv):
        raise ValueError("Violação LGPD detectada no CSV CV/DFT.")
    with destino_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(headers_matriz)
        w.writerows(rows_matriz)

    sit_counts = Counter(r[13] for r in rows_matriz)
    md_lines = [
        f"# Pacote Cadeia de Valor & DFT — Extrato Cruzado do SSOT `{ROTULO_VERSAO}`",
        "",
        "## Cobertura Consolidada",
        f"- **Total de entregas no SSOT:** {len(rows_matriz)}",
        f"- **Com `proc_id_cv`:** {com_cv} ({round(com_cv / max(1, len(rows_matriz)) * 100, 1)}%)",
        f"- **Com `entrega_dft_associada`:** {com_dft} ({round(com_dft / max(1, len(rows_matriz)) * 100, 1)}%)",
        f"- **Processos da Cadeia de Valor cobertos:** {len(procs_cobertos)}/{len(processos_cv)}",
        f"- **Processos CV ainda sem entrega vinculada:** {len(rows_cv_sem_entrega)}",
        "",
        "| Situação CV / DFT | Quantidade |",
        "|---|---:|",
    ]
    for sit, qtd in sorted(sit_counts.items()):
        md_lines.append(f"| `{sit}` | {qtd} |")
    md_lines.append("")
    md_lines.append(f"Arquivos gerados: `{destino_xlsx.name}` e `{destino_csv.name}`.")

    md_text = "\n".join(md_lines)
    if verificar_lgpd_em_textos([md_text]):
        raise ValueError("Violação LGPD detectada no resumo Markdown CV/DFT.")
    destino_md = pasta_saida / "resumo_cadeia_valor_dft.md"
    destino_md.write_text(md_text, encoding="utf-8")

    return ResultadoExportacaoCVDFT(
        caminho_xlsx=destino_xlsx,
        caminho_csv=destino_csv,
        caminho_md=destino_md,
        total_entregas=len(rows_matriz),
        total_com_cv=com_cv,
        total_com_dft=com_dft,
        total_processos_cv=len(processos_cv),
        processos_cv_cobertos=len(procs_cobertos),
        validacao=validacao,
    )

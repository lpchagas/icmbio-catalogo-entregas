"""Exportador de planilhas .xlsx no padrão CGOV (RF-11 — 8 abas + fórmulas dinâmicas)."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from catalogo_icmbio.audit import auditar_reconciliacao, detectar_confusoes_recorrentes
from catalogo_icmbio.export.xlsx_writer import (
    CellFormula,
    RelatorioValidacaoXlsx,
    SheetSpec,
    escrever_workbook_xlsx,
    validar_workbook_xlsx,
)
from catalogo_icmbio.schemas import (
    AlocacaoSemantica,
    CasoConsolidado,
    ClasseDiagnostico,
    FaixaCerteza,
    TipologiaUORG,
)
from catalogo_icmbio.scoring import PESOS_RUBRICA, VERSAO_RUBRICA
from catalogo_icmbio.semantic.batch import CatalogoSSOT

ABAS_PADRAO_CGOV: list[str] = [
    "Resumo",
    "Alocacao",
    "Casos_unicos",
    "Entregas_compostas",
    "Sem_correspondencia",
    "Sugestoes_catalogo",
    "Catalogo_fonte",
    "Metodologia",
]


@dataclass(frozen=True)
class ResultadoExportacaoCGOV:
    bloco: str
    caminho_xlsx: Path
    total_registros: int
    total_casos_unicos: int
    validacao: RelatorioValidacaoXlsx


def carregar_alocacoes_jsonl(caminho_jsonl: Path) -> list[AlocacaoSemantica]:
    """Carrega alocações semânticas persistidas em JSONL pela Fase 2."""
    alocacoes: list[AlocacaoSemantica] = []
    with caminho_jsonl.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            alocacoes.append(AlocacaoSemantica.model_validate(json.loads(line)))
    return alocacoes


def exportar_planilha_cgov_xlsx(
    *,
    bloco: str,
    tipologia: TipologiaUORG,
    casos: list[CasoConsolidado],
    alocacoes: list[AlocacaoSemantica],
    catalogo: CatalogoSSOT,
    destino_xlsx: Path,
    total_linhas_fonte: int | None = None,
) -> ResultadoExportacaoCGOV:
    """Gera a planilha .xlsx padrão CGOV com 8 abas, fórmulas dinâmicas e reconciliação 1:1."""
    esperado = total_linhas_fonte if total_linhas_fonte is not None else sum(c.qtd_ocorrencias for c in casos)
    aud = auditar_reconciliacao(esperado, casos)
    if not aud.aprovado:
        raise ValueError(f"Falha de reconciliação antes da exportação CGOV: {aud.erros}")

    aloc_por_caso = {a.caso_id: a for a in alocacoes}
    faltantes = [c.caso_id for c in casos if c.caso_id not in aloc_por_caso]
    if faltantes:
        raise ValueError(f"Casos sem alocação correspondente ({len(faltantes)}): {faltantes[:5]}")

    # 1. Montar Alocacao (1:1 com a base fonte) e Casos_unicos
    rows_aloc: list[list[Any]] = []
    rows_casos: list[list[Any]] = []
    rows_compostas: list[list[Any]] = []
    rows_sem_corresp: list[list[Any]] = []
    agrup_sugestoes: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {"casos": 0, "registros": 0, "exemplos": []}
    )

    for caso in casos:
        aloc = aloc_por_caso[caso.caso_id]
        alertas = detectar_confusoes_recorrentes(f"{caso.nome_original} {caso.descricao_original}")
        alertas_txt = "; ".join(alertas)
        nome_ent_pad = ""
        if aloc.id_entrega_principal and aloc.id_entrega_principal in catalogo.entregas_por_id:
            nome_ent_pad = catalogo.entregas_por_id[aloc.id_entrega_principal].get("nome_padronizado", "")
        adicionais_txt = "; ".join(aloc.ids_entregas_adicionais)
        unidades_txt = "; ".join(caso.unidades_origem)
        alternativas_txt = "; ".join(aloc.alternativas_plausiveis)

        rows_casos.append(
            [
                caso.caso_id,
                caso.qtd_ocorrencias,
                unidades_txt,
                caso.nome_original,
                caso.descricao_original,
                aloc.familia_alocada or "",
                aloc.id_entrega_principal or "",
                adicionais_txt,
                aloc.classe_diagnostico.value,
                aloc.diagnostico_detalhado.value,
                aloc.subescores.objeto_resultado,
                aloc.subescores.evidencia_descricao,
                aloc.subescores.aplicabilidade_contexto,
                aloc.subescores.distincao_alternativas,
                aloc.subescores.penalidade_total,
                aloc.coef_certeza_familia,
                aloc.coef_certeza_entrega,
                aloc.coef_certeza_diagnostico,
                aloc.faixa_certeza.value,
                aloc.origem_decisao,
                alternativas_txt,
                aloc.evidencias_textuais,
                aloc.justificativa,
                alertas_txt,
            ]
        )

        if aloc.classe_diagnostico == ClasseDiagnostico.ENTREGA_COMPOSTA:
            rows_compostas.append(
                [
                    caso.caso_id,
                    caso.qtd_ocorrencias,
                    unidades_txt,
                    caso.nome_original,
                    aloc.id_entrega_principal or "",
                    nome_ent_pad,
                    adicionais_txt,
                    aloc.coef_certeza_entrega,
                    aloc.faixa_certeza.value,
                    aloc.justificativa,
                ]
            )

        if aloc.classe_diagnostico == ClasseDiagnostico.SEM_CORRESPONDENCIA:
            rows_sem_corresp.append(
                [
                    caso.caso_id,
                    caso.qtd_ocorrencias,
                    unidades_txt,
                    caso.nome_original,
                    caso.descricao_original,
                    aloc.diagnostico_detalhado.value,
                    aloc.coef_certeza_diagnostico,
                    aloc.faixa_certeza.value,
                    aloc.id_proposta_sugerida or "",
                    aloc.justificativa,
                    aloc.origem_decisao,
                ]
            )
            chave_sug = (aloc.id_proposta_sugerida or "SEM_PROPOSTA", aloc.diagnostico_detalhado.value)
            agrup_sugestoes[chave_sug]["casos"] += 1
            agrup_sugestoes[chave_sug]["registros"] += caso.qtd_ocorrencias
            if len(agrup_sugestoes[chave_sug]["exemplos"]) < 3:
                agrup_sugestoes[chave_sug]["exemplos"].append(caso.nome_original[:100])

        # Expansão 1:1 para a aba Alocacao (cada linha_origem gera 1 linha)
        unidade_padrao = caso.unidades_origem[0] if caso.unidades_origem else ""
        for idx_l, linha_orig in enumerate(caso.linhas_origem):
            r_excel = len(rows_aloc) + 2  # linha 1 = cabeçalho
            unidade_linha = (
                caso.unidades_origem[idx_l]
                if idx_l < len(caso.unidades_origem)
                else unidade_padrao
            )
            flag_formula = CellFormula(
                f'=IF(OR(O{r_excel}="Baixa",O{r_excel}="Muito baixa",Q{r_excel}<>""),"Sim","Não")'
            )
            rows_aloc.append(
                [
                    linha_orig,
                    caso.caso_id,
                    unidade_linha,
                    caso.nome_original,
                    caso.descricao_original,
                    aloc.familia_alocada or "",
                    aloc.id_entrega_principal or "",
                    nome_ent_pad,
                    adicionais_txt,
                    aloc.classe_diagnostico.value,
                    aloc.diagnostico_detalhado.value,
                    aloc.coef_certeza_familia,
                    aloc.coef_certeza_entrega,
                    aloc.coef_certeza_diagnostico,
                    aloc.faixa_certeza.value,
                    aloc.origem_decisao,
                    alertas_txt,
                    flag_formula,
                    "",  # revisao_humana_id (fluxo ida-e-volta ADR-005)
                    "",  # revisao_humana_justificativa (fluxo ida-e-volta ADR-005)
                ]
            )

    last_aloc = max(2, len(rows_aloc) + 1)
    last_casos = max(2, len(rows_casos) + 1)

    # 2. Aba Sugestoes_catalogo (RF-10: propostas mantidas como pendentes até homologação)
    rows_sugestoes: list[list[Any]] = []
    for (cod_prop, diag), info in sorted(
        agrup_sugestoes.items(), key=lambda item: (-item[1]["registros"], item[0])
    ):
        prioridade = "alta" if info["registros"] >= 10 else ("media" if info["registros"] >= 3 else "baixa")
        status = (
            "orientar_desdobramento_pgd"
            if diag in ("entrega_agregadora_que_deveria_ser_desdobrada", "descricao_generica_ou_insuficiente", "atividade_ou_meio_que_nao_configura_entrega")
            else "pendente_deliberacao_cgov"
        )
        rows_sugestoes.append(
            [
                cod_prop,
                diag,
                info["casos"],
                info["registros"],
                prioridade,
                status,
                " | ".join(info["exemplos"]),
            ]
        )
    if rows_sugestoes:
        last_sug = len(rows_sugestoes) + 1
        rows_sugestoes.append(
            [
                "TOTAL",
                "Consolidado de casos sem correspondência",
                CellFormula(f"=SUM(C2:C{last_sug})", number_format="integer"),
                CellFormula(f"=SUM(D2:D{last_sug})", number_format="integer"),
                "",
                "sem_homologacao_automatica",
                "",
            ]
        )

    # 3. Aba Catalogo_fonte (entregas aplicáveis à tipologia + uso efetivo via COUNTIF)
    rows_cat: list[list[Any]] = []
    entregas_filtradas = sorted(
        (
            ent
            for eid, ent in catalogo.entregas_por_id.items()
            if tipologia.value in catalogo.aplicabilidades_por_entrega.get(eid, set())
        ),
        key=lambda e: e["id_entrega"],
    )
    for idx_e, ent in enumerate(entregas_filtradas, start=2):
        eid = ent["id_entrega"]
        fam_id = ent.get("id_familia", "")
        fam_nome = catalogo.familias_por_id.get(fam_id, {}).get("nome", "")
        rows_cat.append(
            [
                eid,
                fam_id,
                fam_nome,
                ent.get("nome_padronizado", ""),
                ent.get("unidade_medida", ""),
                ent.get("natureza", ""),
                ent.get("proc_id_cv", ""),
                ent.get("tipologias_aplicaveis", ""),
                ent.get("status_homologacao", ""),
                CellFormula(f"=COUNTIF(Alocacao!$G$2:$G${last_aloc},A{idx_e})", number_format="integer"),
            ]
        )

    # 4. Aba Resumo (fórmulas dinâmicas integrando Alocacao e Casos_unicos)
    rows_resumo: list[list[Any]] = [
        ["INDICADORES GERAIS", "Total de registros na base (Alocacao)", CellFormula(f"=COUNTA(Alocacao!A2:A{last_aloc})", number_format="integer"), CellFormula("=1", number_format="percent"), "Base expandida 1:1"],
        ["INDICADORES GERAIS", "Soma de ocorrências (Casos_unicos)", CellFormula(f"=SUM(Casos_unicos!B2:B{last_casos})", number_format="integer"), CellFormula(f"=IFERROR(C3/C2,0)", number_format="percent"), "Reconciliação de clusters exatos"],
        ["INDICADORES GERAIS", "Status da reconciliação 1:1", CellFormula('=IF(C2=C3,"APROVADA","FALHA")'), "", "Obrigatório APROVADA"],
        ["INDICADORES GERAIS", "Total de casos únicos consolidados", CellFormula(f"=COUNTA(Casos_unicos!A2:A{last_casos})", number_format="integer"), "", "Deduplicação exata nome + descrição"],
        ["INDICADORES GERAIS", "Média ponderada coef_certeza_entrega", CellFormula(f"=IFERROR(SUMPRODUCT(Casos_unicos!B2:B{last_casos},Casos_unicos!Q2:Q{last_casos})/SUM(Casos_unicos!B2:B{last_casos}),0)", number_format="percent"), "", "Rubrica 40/25/15/20 (não é probabilidade)"],
        ["INDICADORES GERAIS", "Média ponderada coef_certeza_diagnostico", CellFormula(f"=IFERROR(SUMPRODUCT(Casos_unicos!B2:B{last_casos},Casos_unicos!R2:R{last_casos})/SUM(Casos_unicos!B2:B{last_casos}),0)", number_format="percent"), "", "Rubrica 40/25/15/20"],
        ["INDICADORES GERAIS", "Registros marcados para revisão prioritária", CellFormula(f'=COUNTIF(Alocacao!R2:R{last_aloc},"Sim")', number_format="integer"), CellFormula("=IFERROR(C8/$C$2,0)", number_format="percent"), "Faixa Baixa/Muito baixa ou alerta de confusão"],
    ]

    # Por classe diagnóstica
    for classe in ClasseDiagnostico:
        r_idx = len(rows_resumo) + 2
        rows_resumo.append(
            [
                "CLASSE DIAGNÓSTICA",
                classe.value,
                CellFormula(f'=COUNTIF(Alocacao!J2:J{last_aloc},"{classe.value}")', number_format="integer"),
                CellFormula(f"=IFERROR(C{r_idx}/$C$2,0)", number_format="percent"),
                "Distribuição de registros por classe",
            ]
        )

    # Por faixa de certeza
    for faixa in FaixaCerteza:
        r_idx = len(rows_resumo) + 2
        rows_resumo.append(
            [
                "FAIXA DE CERTEZA",
                faixa.value,
                CellFormula(f'=COUNTIF(Alocacao!O2:O{last_aloc},"{faixa.value}")', number_format="integer"),
                CellFormula(f"=IFERROR(C{r_idx}/$C$2,0)", number_format="percent"),
                "Alta (85-99%) | Média (70-84,9%) | Baixa (35-69,9%)",
            ]
        )

    # Por origem da decisão
    for origem in ("revisao_humana", "ia"):
        r_idx = len(rows_resumo) + 2
        rows_resumo.append(
            [
                "ORIGEM DA DECISÃO",
                origem,
                CellFormula(f'=COUNTIF(Alocacao!P2:P{last_aloc},"{origem}")', number_format="integer"),
                CellFormula(f"=IFERROR(C{r_idx}/$C$2,0)", number_format="percent"),
                "Precedência humana garantida (ADR-005)",
            ]
        )

    # Por família
    for fam_id, fam in sorted(catalogo.familias_por_id.items()):
        r_idx = len(rows_resumo) + 2
        rows_resumo.append(
            [
                "FAMÍLIA ALOCADA",
                f"{fam_id} — {fam.get('nome', '')}",
                CellFormula(f'=COUNTIF(Alocacao!F2:F{last_aloc},"{fam_id}")', number_format="integer"),
                CellFormula(f"=IFERROR(C{r_idx}/$C$2,0)", number_format="percent"),
                "Contagem de registros na família",
            ]
        )

    # 5. Aba Metodologia
    rows_metodologia: list[list[Any]] = [
        ["Bloco analisado", bloco.upper()],
        ["Tipologia RI (Portaria ICMBio nº 5.592/2025)", tipologia.value],
        ["Versão do Catálogo Mestre (SSOT)", catalogo.versao],
        ["Versão da Rubrica de Certeza", VERSAO_RUBRICA],
        ["Data/hora da geração", datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
        [
            "Pesos da Rubrica Auditável (40/25/15/20)",
            f"objeto_resultado={int(PESOS_RUBRICA['objeto_resultado']*100)}%; "
            f"evidencia_descricao={int(PESOS_RUBRICA['evidencia_descricao']*100)}%; "
            f"aplicabilidade_contexto={int(PESOS_RUBRICA['aplicabilidade_contexto']*100)}%; "
            f"distincao_alternativas={int(PESOS_RUBRICA['distincao_alternativas']*100)}%",
        ],
        [
            "AVISO METODOLÓGICO (R-03 / RNF-02)",
            "Os coeficientes de certeza (coef_certeza_familia, coef_certeza_entrega e coef_certeza_diagnostico) "
            "são calculados de forma determinística por rubrica auditável e NÃO representam probabilidades estatísticas.",
        ],
        [
            "Proibição de cluster_fuzzy (ADR-003)",
            "Deduplicação estritamente exata pela chave normalizada (nome + descrição). Distância de edição/fuzzy proibida.",
        ],
        [
            "Precedência Humana (ADR-005)",
            "Revisões humanas registradas em data/overrides/revisoes_humanas.jsonl prevalecem sobre inferências de IA. "
            "Para novas revisões, preencha as colunas revisao_humana_id e revisao_humana_justificativa na aba Alocacao.",
        ],
        [
            "Conformidade LGPD (RNF-01)",
            "Zero nomes, CPFs, matrículas SIAPE ou e-mails de servidores. Validado automaticamente antes e após a gravação.",
        ],
    ]

    sheets = [
        SheetSpec(
            name="Resumo",
            headers=["Bloco", "Indicador / Categoria", "Valor", "Percentual", "Observação"],
            rows=rows_resumo,
        ),
        SheetSpec(
            name="Alocacao",
            headers=[
                "linha_origem",
                "caso_id",
                "unidade_origem",
                "nome_original",
                "descricao_original",
                "familia_alocada",
                "id_entrega_principal",
                "nome_entrega_padronizado",
                "ids_entregas_adicionais",
                "classe_diagnostico",
                "diagnostico_detalhado",
                "coef_certeza_familia",
                "coef_certeza_entrega",
                "coef_certeza_diagnostico",
                "faixa_certeza",
                "origem_decisao",
                "alertas_confusao",
                "flag_revisao_prioritaria",
                "revisao_humana_id",
                "revisao_humana_justificativa",
            ],
            rows=rows_aloc,
            col_formats={0: "integer", 11: "percent", 12: "percent", 13: "percent"},
        ),
        SheetSpec(
            name="Casos_unicos",
            headers=[
                "caso_id",
                "qtd_ocorrencias",
                "unidades_origem",
                "nome_original",
                "descricao_original",
                "familia_alocada",
                "id_entrega_principal",
                "ids_entregas_adicionais",
                "classe_diagnostico",
                "diagnostico_detalhado",
                "sub_objeto_40",
                "sub_evidencia_25",
                "sub_aplicabilidade_15",
                "sub_distincao_20",
                "penalidade_total",
                "coef_certeza_familia",
                "coef_certeza_entrega",
                "coef_certeza_diagnostico",
                "faixa_certeza",
                "origem_decisao",
                "alternativas_plausiveis",
                "evidencias_textuais",
                "justificativa",
                "alertas_confusao",
            ],
            rows=rows_casos,
            col_formats={
                1: "integer",
                10: "decimal",
                11: "decimal",
                12: "decimal",
                13: "decimal",
                14: "decimal",
                15: "percent",
                16: "percent",
                17: "percent",
            },
        ),
        SheetSpec(
            name="Entregas_compostas",
            headers=[
                "caso_id",
                "qtd_ocorrencias",
                "unidades_origem",
                "nome_original",
                "id_entrega_principal",
                "nome_entrega_padronizado",
                "ids_entregas_adicionais",
                "coef_certeza_entrega",
                "faixa_certeza",
                "justificativa",
            ],
            rows=rows_compostas,
            col_formats={1: "integer", 7: "percent"},
        ),
        SheetSpec(
            name="Sem_correspondencia",
            headers=[
                "caso_id",
                "qtd_ocorrencias",
                "unidades_origem",
                "nome_original",
                "descricao_original",
                "diagnostico_detalhado",
                "coef_certeza_diagnostico",
                "faixa_certeza",
                "id_proposta_sugerida",
                "justificativa",
                "origem_decisao",
            ],
            rows=rows_sem_corresp,
            col_formats={1: "integer", 6: "percent"},
        ),
        SheetSpec(
            name="Sugestoes_catalogo",
            headers=[
                "codigo_provisorio_ou_grupo",
                "diagnostico_detalhado",
                "casos_unicos",
                "registros_associados",
                "prioridade",
                "situacao",
                "exemplos_casos",
            ],
            rows=rows_sugestoes,
            col_formats={2: "integer", 3: "integer"},
        ),
        SheetSpec(
            name="Catalogo_fonte",
            headers=[
                "id_entrega",
                "id_familia",
                "nome_familia",
                "nome_padronizado",
                "unidade_medida",
                "natureza",
                "proc_id_cv",
                "tipologias_aplicaveis",
                "status_homologacao",
                "qtd_registros_alocados",
            ],
            rows=rows_cat,
        ),
        SheetSpec(
            name="Metodologia",
            headers=["Item", "Descrição / Regra"],
            rows=rows_metodologia,
            auto_filter=False,
        ),
    ]

    escrever_workbook_xlsx(sheets, destino_xlsx)
    validacao = validar_workbook_xlsx(
        destino_xlsx,
        abas_esperadas=ABAS_PADRAO_CGOV,
        exigir_formulas=True,
    )
    if not validacao.aprovado:
        raise ValueError(f"Planilha CGOV reprovada na validação automática: {validacao.erros}")

    return ResultadoExportacaoCGOV(
        bloco=bloco,
        caminho_xlsx=destino_xlsx,
        total_registros=len(rows_aloc),
        total_casos_unicos=len(rows_casos),
        validacao=validacao,
    )

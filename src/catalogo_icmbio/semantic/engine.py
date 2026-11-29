"""Orquestrador determinístico do motor semântico dual (ADR-003, ADR-005, RNF-10)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Literal

from catalogo_icmbio.audit import (
    auditar_reconciliacao,
    detectar_confusoes_recorrentes,
    verificar_lgpd_em_textos,
)
from catalogo_icmbio.overrides import aplicar_overrides, carregar_overrides
from catalogo_icmbio.schemas import (
    AlocacaoSemantica,
    CasoConsolidado,
    RevisaoHumana,
    TipologiaUORG,
)
from catalogo_icmbio.scoring import (
    VERSAO_RUBRICA,
    calcular_coeficiente_diagnostico,
    calcular_coeficiente_entrega,
    calcular_coeficiente_familia,
    calcular_resumo_metricas,
    classificar_faixa_certeza,
)
from catalogo_icmbio.semantic.batch import (
    CatalogoSSOT,
    validar_decisao_contra_catalogo,
)
from catalogo_icmbio.semantic.cache import CacheSemantico, calcular_hash_caso_consolidado
from catalogo_icmbio.semantic.contracts import (
    VERSAO_PROMPT_PADRAO,
    DecisaoSemanticaBruta,
    LoteSemanticoItem,
    RelatorioExecucaoSemantica,
)
from catalogo_icmbio.semantic.provider import ProvedorSemantico


def converter_decisao_em_alocacao(
    decisao: DecisaoSemanticaBruta,
) -> AlocacaoSemantica:
    """Aplica a rubrica determinística 40/25/15/20 sobre uma DecisaoSemanticaBruta."""
    coef_entrega = calcular_coeficiente_entrega(decisao.subescores)
    coef_familia = calcular_coeficiente_familia(
        decisao.subescores,
        tem_familia=decisao.familia_alocada is not None,
        subescores_familia=decisao.subescores_familia,
    )
    coef_diag = calcular_coeficiente_diagnostico(
        decisao.subescores,
        decisao.classe_diagnostico,
        subescores_diagnostico=decisao.subescores_diagnostico,
    )
    faixa = classificar_faixa_certeza(coef_entrega)
    return AlocacaoSemantica(
        caso_id=decisao.caso_id,
        familia_alocada=decisao.familia_alocada,
        id_entrega_principal=decisao.id_entrega_principal,
        ids_entregas_adicionais=list(decisao.ids_entregas_adicionais),
        classe_diagnostico=decisao.classe_diagnostico,
        diagnostico_detalhado=decisao.diagnostico_detalhado,
        subescores=decisao.subescores,
        coef_certeza_familia=coef_familia,
        coef_certeza_entrega=coef_entrega,
        coef_certeza_diagnostico=coef_diag,
        faixa_certeza=faixa,
        alternativas_plausiveis=list(decisao.alternativas_plausiveis),
        evidencias_textuais=decisao.evidencias_textuais,
        justificativa=decisao.justificativa,
        origem_decisao="ia",
        id_proposta_sugerida=decisao.id_proposta_sugerida,
    )


class MotorSemantico:
    """Executa o pipeline completo: cache -> provedor -> rubrica -> guarda -> overrides -> auditoria."""

    def __init__(
        self,
        catalogo: CatalogoSSOT,
        *,
        cache: CacheSemantico | None = None,
        versao_rubrica: str = VERSAO_RUBRICA,
        versao_prompt: str = VERSAO_PROMPT_PADRAO,
    ) -> None:
        self.catalogo = catalogo
        self.cache = cache
        self.versao_rubrica = versao_rubrica
        self.versao_prompt = versao_prompt

    def executar(
        self,
        *,
        bloco: Literal["cnpc", "uc", "gr", "sede", "petrvs"],
        tipologia: TipologiaUORG,
        total_linhas_fonte: int,
        casos: list[CasoConsolidado],
        provedor: ProvedorSemantico | None = None,
        revisoes: list[RevisaoHumana] | None = None,
        caminho_overrides: Path | None = None,
    ) -> RelatorioExecucaoSemantica:
        decisoes_por_caso: dict[str, DecisaoSemanticaBruta] = {}
        pendentes: list[LoteSemanticoItem] = []
        hash_por_caso: dict[str, str] = {}
        alertas_por_tipo: Counter[str] = Counter()
        casos_com_alerta = 0

        for caso in casos:
            h = calcular_hash_caso_consolidado(caso, tipologia)
            hash_por_caso[caso.caso_id] = h
            alertas = detectar_confusoes_recorrentes(
                f"{caso.nome_original} {caso.descricao_original}"
            )
            if alertas:
                casos_com_alerta += 1
                for al in alertas:
                    alertas_por_tipo[al] += 1

            hit = (
                self.cache.buscar(
                    h, self.catalogo.versao, self.versao_rubrica, self.versao_prompt
                )
                if self.cache is not None
                else None
            )
            if hit is not None:
                # Garante que o caso_id corrente seja preservado mesmo quando reutilizado do cache
                if hit.caso_id != caso.caso_id:
                    hit = hit.model_copy(update={"caso_id": caso.caso_id})
                decisoes_por_caso[caso.caso_id] = hit
            else:
                pendentes.append(
                    LoteSemanticoItem(
                        caso_id=caso.caso_id,
                        hash_caso_consolidado=h,
                        bloco=bloco,
                        tipologia_esperada=tipologia,
                        nome_original=caso.nome_original,
                        descricao_original=caso.descricao_original,
                        qtd_ocorrencias=caso.qtd_ocorrencias,
                        unidades_origem=caso.unidades_origem,
                        alertas_confusao_detectados=alertas,
                        versao_catalogo=self.catalogo.versao,
                        versao_rubrica=self.versao_rubrica,
                        versao_prompt=self.versao_prompt,
                    )
                )

        cache_hits = len(decisoes_por_caso)
        cache_misses = len(pendentes)

        if pendentes:
            if provedor is None:
                raise RuntimeError(
                    f"Existem {len(pendentes)} casos sem cache para o bloco '{bloco}'. "
                    "Exporte o lote com `export-batch` ou forneça um ProvedorSemantico."
                )
            novas = provedor.classificar_lote(pendentes, self.catalogo)
            for item in pendentes:
                if item.caso_id not in novas:
                    raise ValueError(
                        f"Provedor não retornou decisão para o caso pendente: {item.caso_id}"
                    )
                dec = novas[item.caso_id]
                validar_decisao_contra_catalogo(dec, self.catalogo)
                decisoes_por_caso[item.caso_id] = dec
                if self.cache is not None:
                    self.cache.gravar(
                        hash_por_caso[item.caso_id],
                        self.catalogo.versao,
                        self.versao_rubrica,
                        dec,
                        self.versao_prompt,
                    )

        # Estágio 3: Rubrica determinística -> Overrides humanos -> Recálculo -> Auditoria
        alocacoes_ia = [
            converter_decisao_em_alocacao(decisoes_por_caso[c.caso_id]) for c in casos
        ]

        lista_revisoes: list[RevisaoHumana] = []
        if revisoes is not None:
            lista_revisoes.extend(revisoes)
        elif caminho_overrides is not None:
            lista_revisoes.extend(carregar_overrides(caminho_overrides))

        alocacoes_finais, diffs = aplicar_overrides(alocacoes_ia, lista_revisoes)

        # Auditoria de reconciliação 1:1 e integridade referencial
        aud = auditar_reconciliacao(total_linhas_fonte, casos)
        erros = list(aud.erros)
        if len(alocacoes_finais) != len(casos):
            erros.append(
                f"Divergência casos vs alocações: casos={len(casos)} != alocacoes={len(alocacoes_finais)}"
            )
        for aloc in alocacoes_finais:
            if aloc.id_entrega_principal and aloc.id_entrega_principal not in self.catalogo.entregas_por_id:
                erros.append(
                    f"Entrega principal inexistente no SSOT após overrides ({aloc.caso_id}): {aloc.id_entrega_principal}"
                )
            for cod_add in aloc.ids_entregas_adicionais:
                if cod_add not in self.catalogo.entregas_por_id:
                    erros.append(
                        f"Entrega adicional inexistente no SSOT ({aloc.caso_id}): {cod_add}"
                    )

        textos_saida = [a.evidencias_textuais for a in alocacoes_finais] + [
            a.justificativa for a in alocacoes_finais
        ]
        violacoes_lgpd = verificar_lgpd_em_textos(textos_saida)
        if violacoes_lgpd:
            erros.append(f"Violação LGPD detectada nas saídas: {len(violacoes_lgpd)} ocorrências")

        pesos_por_caso = {c.caso_id: c.qtd_ocorrencias for c in casos}
        metricas = calcular_resumo_metricas(alocacoes_finais, pesos_por_caso)

        return RelatorioExecucaoSemantica(
            bloco=bloco,
            versao_catalogo=self.catalogo.versao,
            versao_rubrica=self.versao_rubrica,
            versao_prompt=self.versao_prompt,
            total_linhas_fonte=total_linhas_fonte,
            total_casos_consolidados=len(casos),
            cache_hits=cache_hits,
            cache_misses=cache_misses,
            overrides_aplicados=len(diffs),
            casos_com_alerta_confusao=casos_com_alerta,
            alertas_confusao_por_tipo=dict(sorted(alertas_por_tipo.items())),
            reconciliacao_aprovada=len(erros) == 0,
            erros_auditoria=erros,
            violacoes_lgpd=violacoes_lgpd,
            metricas=metricas,
            alocacoes=alocacoes_finais,
            diffs_overrides=diffs,
        )


def salvar_relatorio_execucao(
    relatorio: RelatorioExecucaoSemantica,
    pasta_saida: Path,
) -> tuple[Path, Path]:
    """Grava as alocações finais em JSONL e o relatório de auditoria em Markdown."""
    pasta_saida.mkdir(parents=True, exist_ok=True)
    arq_jsonl = pasta_saida / f"alocacoes_{relatorio.bloco}.jsonl"
    arq_md = pasta_saida / f"auditoria_reconciliacao_{relatorio.bloco}.md"

    with arq_jsonl.open("w", encoding="utf-8") as fh:
        for aloc in relatorio.alocacoes:
            fh.write(aloc.model_dump_json() + "\n")

    m = relatorio.metricas
    linhas = [
        f"# Auditoria Semântica e Reconciliação 1:1 — Bloco `{relatorio.bloco.upper()}`",
        "",
        f"- **Status da reconciliação:** {'✅ APROVADA' if relatorio.reconciliacao_aprovada else '❌ FALHA'}",
        f"- **Versão Catálogo / Rubrica / Prompt:** `{relatorio.versao_catalogo}` / `{relatorio.versao_rubrica}` / `{relatorio.versao_prompt}`",
        f"- **Linhas na fonte:** `{relatorio.total_linhas_fonte}`",
        f"- **Casos consolidados exatos:** `{relatorio.total_casos_consolidados}` (soma de ocorrências = `{m.get('total_registros', 0)}`)",
        f"- **Cache semântico (RNF-10):** `{relatorio.cache_hits}` hits / `{relatorio.cache_misses}` misses",
        f"- **Overrides humanos aplicados (ADR-005):** `{relatorio.overrides_aplicados}` alterações em campos",
        f"- **Violações LGPD:** `{len(relatorio.violacoes_lgpd)}`",
        "",
        "## Métricas Ponderadas Pós-Override",
        "",
        f"- **Cobertura por casos:** `{m.get('casos_alocados', 0)}/{m.get('total_casos', 0)}` (`{m.get('cobertura_casos_pct', 0.0)}%`)",
        f"- **Cobertura por registros:** `{m.get('registros_alocados', 0)}/{m.get('total_registros', 0)}` (`{m.get('cobertura_registros_pct', 0.0)}%`)",
        f"- **Média ponderada (família / entrega / diagnóstico):** `{m.get('media_ponderada_familia', 0.0)}` / `{m.get('media_ponderada_entrega', 0.0)}` / `{m.get('media_ponderada_diagnostico', 0.0)}`",
        "",
        "### Distribuição por Classe Diagnóstica (Registros)",
        "",
    ]
    for k, v in m.get("por_classe_registros", {}).items():
        linhas.append(f"- `{k}`: **{v}** registros ({m.get('por_classe_casos', {}).get(k, 0)} casos)")

    linhas.extend(["", "### Distribuição por Faixa de Certeza (Registros)", ""])
    for k, v in m.get("por_faixa_registros", {}).items():
        linhas.append(f"- `{k}`: **{v}** registros ({m.get('por_faixa_casos', {}).get(k, 0)} casos)")

    linhas.extend(["", "### Distribuição por Origem da Decisão (Registros)", ""])
    for k, v in m.get("por_origem_registros", {}).items():
        linhas.append(f"- `{k}`: **{v}** registros ({m.get('por_origem_casos', {}).get(k, 0)} casos)")

    linhas.extend(
        [
            "",
            "### Guarda de Confusões Recorrentes (`audit/checks.py`)",
            "",
            f"- Casos sinalizados para revisão atenta: **{relatorio.casos_com_alerta_confusao}**",
        ]
    )
    for k, v in relatorio.alertas_confusao_por_tipo.items():
        linhas.append(f"- `{k}`: **{v}** casos")

    if relatorio.erros_auditoria:
        linhas.extend(["", "## Erros de Auditoria", ""])
        for err in relatorio.erros_auditoria:
            linhas.append(f"- {err}")

    arq_md.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return arq_jsonl, arq_md

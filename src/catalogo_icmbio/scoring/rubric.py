"""Cálculo determinístico da rubrica auditável de certeza (padronizar-entregas-icmbio)."""

from __future__ import annotations

from collections import Counter
from typing import Any

from catalogo_icmbio.schemas import (
    AlocacaoSemantica,
    ClasseDiagnostico,
    FaixaCerteza,
    SubescoresRubrica,
)

VERSAO_RUBRICA = "1.0.0"

PESOS_RUBRICA = {
    "objeto_resultado": 0.40,
    "evidencia_descricao": 0.25,
    "aplicabilidade_contexto": 0.15,
    "distincao_alternativas": 0.20,
}

TETO_CERTEZA = 0.99


def calcular_coeficiente_entrega(subescores: SubescoresRubrica) -> float:
    """Calcula o coeficiente de certeza da entrega (0.0 a 0.99) — medida auditável, não probabilidade."""
    bruto = (
        subescores.objeto_resultado * PESOS_RUBRICA["objeto_resultado"]
        + subescores.evidencia_descricao * PESOS_RUBRICA["evidencia_descricao"]
        + subescores.aplicabilidade_contexto * PESOS_RUBRICA["aplicabilidade_contexto"]
        + subescores.distincao_alternativas * PESOS_RUBRICA["distincao_alternativas"]
    )
    liquido = max(0.0, bruto - subescores.penalidade_total)
    return round(min(liquido, TETO_CERTEZA), 4)


def calcular_coeficiente_familia(
    subescores: SubescoresRubrica,
    *,
    tem_familia: bool = True,
    subescores_familia: SubescoresRubrica | None = None,
) -> float:
    """Calcula o coeficiente de certeza da família (0.0 a 0.99) de forma determinística."""
    if not tem_familia:
        return 0.0
    if subescores_familia is not None:
        return calcular_coeficiente_entrega(subescores_familia)
    coef_entrega = calcular_coeficiente_entrega(subescores)
    # Na família, a ambiguidade entre entregas irmãs pesa menos do que na entrega específica.
    bruto_fam = (
        subescores.objeto_resultado * 0.45
        + subescores.evidencia_descricao * 0.30
        + subescores.aplicabilidade_contexto * 0.15
        + min(1.0, subescores.distincao_alternativas + 0.15) * 0.10
    )
    liquido = max(coef_entrega, bruto_fam - (subescores.penalidade_total * 0.5))
    return round(min(max(0.0, liquido), TETO_CERTEZA), 4)


def calcular_coeficiente_diagnostico(
    subescores: SubescoresRubrica,
    classe: ClasseDiagnostico,
    *,
    subescores_diagnostico: SubescoresRubrica | None = None,
) -> float:
    """Calcula o coeficiente de certeza do diagnóstico (0.0 a 0.99) de forma determinística."""
    if subescores_diagnostico is not None:
        return calcular_coeficiente_entrega(subescores_diagnostico)
    if classe == ClasseDiagnostico.SEM_CORRESPONDENCIA:
        bruto = (
            subescores.evidencia_descricao * 0.45
            + subescores.distincao_alternativas * 0.35
            + subescores.aplicabilidade_contexto * 0.20
        )
        liquido = max(0.0, bruto - subescores.penalidade_total)
        return round(min(liquido, TETO_CERTEZA), 4)
    return calcular_coeficiente_entrega(subescores)


def classificar_faixa_certeza(coeficiente: float) -> FaixaCerteza:
    """Faixas oficiais: Alta (85-99%), Média (70-84,9%), Baixa (35-69,9%), Muito baixa (<35%)."""
    if coeficiente >= 0.85:
        return FaixaCerteza.ALTA
    if coeficiente >= 0.70:
        return FaixaCerteza.MEDIA
    if coeficiente >= 0.35:
        return FaixaCerteza.BAIXA
    return FaixaCerteza.MUITO_BAIXA


def calcular_media_ponderada_global(pares_coef_peso: list[tuple[float, int]]) -> float:
    """Média global ponderada pelo número de registros representados em cada caso consolidado."""
    total_peso = sum(peso for _, peso in pares_coef_peso)
    if total_peso <= 0:
        return 0.0
    soma = sum(coef * peso for coef, peso in pares_coef_peso)
    return round(soma / total_peso, 4)


def calcular_resumo_metricas(
    alocacoes: list[AlocacaoSemantica],
    pesos_por_caso: dict[str, int],
) -> dict[str, Any]:
    """Calcula métricas globais ponderadas por registros após inferência e overrides."""
    por_classe_casos: Counter[str] = Counter()
    por_classe_registros: Counter[str] = Counter()
    por_faixa_casos: Counter[str] = Counter()
    por_faixa_registros: Counter[str] = Counter()
    por_origem_casos: Counter[str] = Counter()
    por_origem_registros: Counter[str] = Counter()

    pares_fam: list[tuple[float, int]] = []
    pares_ent: list[tuple[float, int]] = []
    pares_diag: list[tuple[float, int]] = []

    casos_alocados = 0
    registros_alocados = 0
    total_registros = 0

    for a in alocacoes:
        peso = int(pesos_por_caso.get(a.caso_id, 1))
        total_registros += peso
        classe_val = a.classe_diagnostico.value
        faixa_val = a.faixa_certeza.value
        origem_val = a.origem_decisao

        por_classe_casos[classe_val] += 1
        por_classe_registros[classe_val] += peso
        por_faixa_casos[faixa_val] += 1
        por_faixa_registros[faixa_val] += peso
        por_origem_casos[origem_val] += 1
        por_origem_registros[origem_val] += peso

        pares_fam.append((a.coef_certeza_familia, peso))
        pares_ent.append((a.coef_certeza_entrega, peso))
        pares_diag.append((a.coef_certeza_diagnostico, peso))

        if a.id_entrega_principal:
            casos_alocados += 1
            registros_alocados += peso

    total_casos = len(alocacoes)
    return {
        "total_casos": total_casos,
        "total_registros": total_registros,
        "casos_alocados": casos_alocados,
        "registros_alocados": registros_alocados,
        "cobertura_casos_pct": round((casos_alocados / total_casos) * 100, 2) if total_casos else 0.0,
        "cobertura_registros_pct": round((registros_alocados / total_registros) * 100, 2)
        if total_registros
        else 0.0,
        "media_ponderada_familia": calcular_media_ponderada_global(pares_fam),
        "media_ponderada_entrega": calcular_media_ponderada_global(pares_ent),
        "media_ponderada_diagnostico": calcular_media_ponderada_global(pares_diag),
        "por_classe_casos": dict(sorted(por_classe_casos.items())),
        "por_classe_registros": dict(sorted(por_classe_registros.items())),
        "por_faixa_casos": dict(sorted(por_faixa_casos.items())),
        "por_faixa_registros": dict(sorted(por_faixa_registros.items())),
        "por_origem_casos": dict(sorted(por_origem_casos.items())),
        "por_origem_registros": dict(sorted(por_origem_registros.items())),
    }

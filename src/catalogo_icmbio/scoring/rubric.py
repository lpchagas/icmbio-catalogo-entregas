"""Cálculo determinístico da rubrica auditável de certeza (padronizar-entregas-icmbio)."""

from __future__ import annotations

from catalogo_icmbio.schemas import FaixaCerteza, SubescoresRubrica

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

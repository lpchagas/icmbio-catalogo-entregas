"""Rubrica determinística de certeza auditável 40/25/15/20 (RF-08, RNF-02)."""

from .rubric import (
    PESOS_RUBRICA,
    calcular_coeficiente_entrega,
    calcular_media_ponderada_global,
    classificar_faixa_certeza,
)

__all__ = [
    "PESOS_RUBRICA",
    "calcular_coeficiente_entrega",
    "calcular_media_ponderada_global",
    "classificar_faixa_certeza",
]

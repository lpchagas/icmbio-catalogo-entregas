"""Normalização auxiliar, filtro estrito LGPD e deduplicação exata (RF-01, RF-02, RNF-01)."""

from .text import (
    COLUNAS_LGPD_PROIBIDAS,
    consolidar_casos_exatos,
    contem_padrao_lgpd,
    filtrar_colunas_lgpd,
    normalizar_texto_auxiliar,
)

__all__ = [
    "COLUNAS_LGPD_PROIBIDAS",
    "consolidar_casos_exatos",
    "contem_padrao_lgpd",
    "filtrar_colunas_lgpd",
    "normalizar_texto_auxiliar",
]

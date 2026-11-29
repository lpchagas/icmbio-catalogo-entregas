"""Camada append-only de revisões humanas (Human-in-the-Loop, ADR-005)."""

from .excel_diff import (
    ConflitoCasoExcel,
    ItemDiffExcel,
    ResultadoImportacaoDiff,
    extrair_diff_planilha_cgov,
    importar_diff_planilha_cgov,
)
from .store import (
    aplicar_overrides,
    carregar_overrides,
    registrar_override,
    registrar_overrides_em_lote,
)

__all__ = [
    "ConflitoCasoExcel",
    "ItemDiffExcel",
    "ResultadoImportacaoDiff",
    "aplicar_overrides",
    "carregar_overrides",
    "extrair_diff_planilha_cgov",
    "importar_diff_planilha_cgov",
    "registrar_override",
    "registrar_overrides_em_lote",
]

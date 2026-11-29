"""Camada append-only de revisões humanas (Human-in-the-Loop, ADR-005)."""

from .store import aplicar_overrides, carregar_overrides, registrar_override

__all__ = ["aplicar_overrides", "carregar_overrides", "registrar_override"]

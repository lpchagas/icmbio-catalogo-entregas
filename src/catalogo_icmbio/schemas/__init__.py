"""Schemas Pydantic v2 do Catálogo Mestre (ADR-002, ADR-005, ADR-007)."""

from .models import (
    AlocacaoSemantica,
    CasoConsolidado,
    ClasseDiagnostico,
    DestinatarioTipo,
    DiagnosticoDetalhado,
    DispositivoRI,
    EntregaMestre,
    FaixaCerteza,
    Familia,
    PropostaAgregadora,
    RevisaoHumana,
    StatusCarta,
    StatusHomologacao,
    SubescoresRubrica,
    TipologiaUORG,
    VinculoEntregaRI,
)

__all__ = [
    "AlocacaoSemantica",
    "CasoConsolidado",
    "ClasseDiagnostico",
    "DestinatarioTipo",
    "DiagnosticoDetalhado",
    "DispositivoRI",
    "EntregaMestre",
    "FaixaCerteza",
    "Familia",
    "PropostaAgregadora",
    "RevisaoHumana",
    "StatusCarta",
    "StatusHomologacao",
    "SubescoresRubrica",
    "TipologiaUORG",
    "VinculoEntregaRI",
]

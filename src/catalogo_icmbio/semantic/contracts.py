"""Contratos Pydantic do motor semântico dual (ADR-003, RNF-10)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from catalogo_icmbio.schemas import (
    AlocacaoSemantica,
    ClasseDiagnostico,
    DiagnosticoDetalhado,
    SubescoresRubrica,
    TipologiaUORG,
)

VERSAO_PROMPT_PADRAO = "alocacao_semantica_v1.0"


class LoteSemanticoItem(BaseModel):
    """Item exportado em JSONL para classificação semântica assistida (Antigravity ou API)."""

    caso_id: str = Field(..., min_length=3)
    hash_caso_consolidado: str = Field(..., min_length=16)
    bloco: Literal["cnpc", "uc", "gr", "sede", "petrvs"]
    tipologia_esperada: TipologiaUORG
    nome_original: str
    descricao_original: str
    qtd_ocorrencias: int = Field(..., ge=1)
    unidades_origem: list[str] = Field(default_factory=list)
    alertas_confusao_detectados: list[str] = Field(default_factory=list)
    versao_catalogo: str
    versao_rubrica: str
    versao_prompt: str = VERSAO_PROMPT_PADRAO


class DecisaoSemanticaBruta(BaseModel):
    """Saída estruturada produzida pela etapa semântica antes da rubrica determinística."""

    caso_id: str = Field(..., min_length=3)
    familia_alocada: str | None = None
    id_entrega_principal: str | None = None
    ids_entregas_adicionais: list[str] = Field(default_factory=list)
    classe_diagnostico: ClasseDiagnostico
    diagnostico_detalhado: DiagnosticoDetalhado = DiagnosticoDetalhado.NENHUM
    subescores: SubescoresRubrica
    subescores_familia: SubescoresRubrica | None = None
    subescores_diagnostico: SubescoresRubrica | None = None
    alternativas_plausiveis: list[str] = Field(default_factory=list)
    evidencias_textuais: str = ""
    justificativa: str = Field(..., min_length=5)
    id_proposta_sugerida: str | None = None
    modelo_ia: str = "antigravity_assistido"
    versao_prompt: str = VERSAO_PROMPT_PADRAO

    @model_validator(mode="after")
    def validar_coerencia_bruta(self) -> "DecisaoSemanticaBruta":
        if self.classe_diagnostico == ClasseDiagnostico.ENTREGA_COMPOSTA:
            if not self.id_entrega_principal or not self.ids_entregas_adicionais:
                raise ValueError(
                    "Entrega composta exige id_entrega_principal e ao menos um código adicional"
                )
        if self.classe_diagnostico == ClasseDiagnostico.SEM_CORRESPONDENCIA:
            if self.id_entrega_principal is not None:
                raise ValueError(
                    "Sem correspondência significativa não pode atribuir id_entrega_principal aprovado"
                )
        return self


class EntradaCacheSemantica(BaseModel):
    """Registro persistente de cache por (hash_caso_consolidado, versao_catalogo, versao_rubrica)."""

    chave_cache: str = Field(..., min_length=16)
    hash_caso_consolidado: str = Field(..., min_length=16)
    versao_catalogo: str
    versao_rubrica: str
    versao_prompt: str = VERSAO_PROMPT_PADRAO
    decisao: DecisaoSemanticaBruta
    gravado_em: datetime = Field(default_factory=datetime.now)


class RelatorioExecucaoSemantica(BaseModel):
    """Resumo auditável de uma execução do motor semântico + overrides + reconciliação."""

    bloco: str
    versao_catalogo: str
    versao_rubrica: str
    versao_prompt: str
    total_linhas_fonte: int
    total_casos_consolidados: int
    cache_hits: int
    cache_misses: int
    overrides_aplicados: int
    casos_com_alerta_confusao: int
    alertas_confusao_por_tipo: dict[str, int] = Field(default_factory=dict)
    reconciliacao_aprovada: bool
    erros_auditoria: list[str] = Field(default_factory=list)
    violacoes_lgpd: list[str] = Field(default_factory=list)
    metricas: dict[str, Any] = Field(default_factory=dict)
    alocacoes: list[AlocacaoSemantica] = Field(default_factory=list)
    diffs_overrides: list[dict[str, Any]] = Field(default_factory=list)

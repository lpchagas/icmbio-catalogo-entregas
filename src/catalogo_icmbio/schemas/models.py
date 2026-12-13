"""Modelos de dados canônicos do Catálogo Mestre de Entregas do ICMBio."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from catalogo_icmbio import __version__


class TipologiaUORG(str, Enum):
    """As 8 tipologias de estruturas organizacionais da Portaria ICMBio nº 5.592/2025."""

    SEDE_PRESIDENCIA_SECCIONAIS = "sede_presidencia_seccionais"  # Cap. III, Seções I–IX
    SEDE_DIRETORIAS = "sede_diretorias"  # Cap. II, Seção I; Cap. III, Seções X–XIII
    ACADEBIO = "acadebio"  # Cap. III, Seção X, Subseção II (Arts. 62–66); Art. 190
    CNPC_BASES = "cnpc_bases"  # Cap. II, Seção II (Arts. 8º–9º)
    GR_DAS_SAT = "gr_das_sat"  # Cap. II, Seção III (Arts. 10–12)
    COAGR_DILOC_SEFIN = "coagr_diloc_sefin"  # Cap. II, Seção III (Arts. 13–15)
    CT_SAP_CT = "ct_sap_ct"  # Cap. II, Seção III (Arts. 16–17)
    UC_NGI_BASES = "uc_ngi_bases"  # Cap. II, Seção IV (Arts. 18–20)


class ClasseDiagnostico(str, Enum):
    CORRESPONDENCIA_DIRETA = "correspondencia_direta"
    CORRESPONDENCIA_APROXIMADA = "correspondencia_aproximada"
    ENTREGA_COMPOSTA = "entrega_composta"
    SEM_CORRESPONDENCIA = "sem_correspondencia_significativa"


class DiagnosticoDetalhado(str, Enum):
    NENHUM = "nenhum"
    LACUNA_CATALOGO = "lacuna_do_catalogo"
    DESCRICAO_GENERICA = "descricao_generica_ou_insuficiente"
    ATIVIDADE_OU_MEIO = "atividade_ou_meio_que_nao_configura_entrega"
    ENTREGA_AGREGADORA = "entrega_agregadora_que_deveria_ser_desdobrada"
    INCOMPATIBILIDADE_APLICABILIDADE = "incompatibilidade_de_aplicabilidade"
    VALIDACAO_INDIVIDUAL = "validacao_individual_necessaria"


class FaixaCerteza(str, Enum):
    ALTA = "Alta"  # 85% a 99%
    MEDIA = "Média"  # 70% a 84,9%
    BAIXA = "Baixa"  # 35% a 69,9%
    MUITO_BAIXA = "Muito baixa"  # < 35%


class DestinatarioTipo(str, Enum):
    INTERNO = "interno"
    EXTERNO_CIDADAO = "externo_cidadao"
    EXTERNO_ORGAO = "externo_orgao"
    MISTO = "misto"


class StatusCarta(str, Enum):
    NAO_APLICAVEL = "nao_aplicavel"
    CANDIDATO = "candidato"
    EM_VALIDACAO_UNIDADE = "em_validacao_unidade"
    CONFIRMADO_SERVICO = "confirmado_servico"


class StatusHomologacao(str, Enum):
    RASCUNHO = "rascunho"
    PENDENTE_HOMOLOGACAO = "pendente_homologacao"
    CONSOLIDADA_CGOV = "consolidada_cgov"
    HOMOLOGADA = "homologada"
    DESCONTINUADA = "descontinuada"


class Familia(BaseModel):
    id_familia: str = Field(..., pattern=r"^FAM-[A-Z0-9]{2,6}$")
    nome: str = Field(..., min_length=3)
    escopo: str = Field(..., min_length=10)
    exemplos: list[str] = Field(default_factory=list)
    exclusoes: list[str] = Field(default_factory=list)


class DispositivoRI(BaseModel):
    id_dispositivo: str = Field(..., min_length=3)
    artigo_inciso: str = Field(..., min_length=3)
    texto_integral: str = Field(..., min_length=10)
    tipologia_uorg: TipologiaUORG
    convertido: bool = True
    motivo_nao_conversao: Literal[
        "comando_organizacional",
        "competencia_generica",
        "duplicacao_normativa",
        "ausencia_produto_verificavel",
        "cobertura_por_outra_entrega",
        None,
    ] = None


class VinculoEntregaRI(BaseModel):
    id_entrega: str
    id_dispositivo: str
    tipologia_aplicavel: TipologiaUORG
    observacao: str = ""


class EntregaMestre(BaseModel):
    """Item canônico do Catálogo Mestre (código agnóstico de UORG — ADR-002)."""

    id_entrega: str = Field(..., pattern=r"^ENT-[A-Z0-9]{2,6}-\d{3}$")
    id_familia: str = Field(..., pattern=r"^FAM-[A-Z0-9]{2,6}$")
    nome_padronizado: str = Field(..., min_length=5)
    descricao: str = Field(..., min_length=10)
    unidade_medida: str = Field(..., min_length=2)
    natureza: Literal["produto", "servico", "resultado", "estado_verificavel"] = "produto"
    proc_id_cv: str | None = None
    entrega_dft_associada: str | None = None
    tipologias_aplicaveis: list[TipologiaUORG] = Field(..., min_length=1)
    destinatario_tipo: DestinatarioTipo = DestinatarioTipo.INTERNO
    candidato_carta_servicos: bool = False
    status_carta: StatusCarta = StatusCarta.NAO_APLICAVEL
    status_homologacao: StatusHomologacao = StatusHomologacao.PENDENTE_HOMOLOGACAO
    codigos_legados: list[str] = Field(default_factory=list)
    versao: str = __version__

    @model_validator(mode="after")
    def validar_coerencia_carta(self) -> "EntregaMestre":
        if self.status_carta != StatusCarta.NAO_APLICAVEL and not self.candidato_carta_servicos:
            raise ValueError(
                "status_carta diferente de nao_aplicavel exige candidato_carta_servicos=True"
            )
        return self


class CasoConsolidado(BaseModel):
    """Caso único gerado por deduplicação exata de nome + descrição (sem cluster_fuzzy)."""

    caso_id: str = Field(..., min_length=3)
    chave_normalizada: str = Field(..., min_length=1)
    nome_original: str
    descricao_original: str
    qtd_ocorrencias: int = Field(..., ge=1)
    unidades_origem: list[str] = Field(default_factory=list)
    linhas_origem: list[int] = Field(..., min_length=1)

    @model_validator(mode="after")
    def validar_contagem(self) -> "CasoConsolidado":
        if self.qtd_ocorrencias != len(self.linhas_origem):
            raise ValueError("qtd_ocorrencias deve ser igual à quantidade de linhas_origem")
        return self


class SubescoresRubrica(BaseModel):
    """Subescores (0.0 a 1.0) da rubrica auditável 40/25/15/20."""

    objeto_resultado: float = Field(..., ge=0.0, le=1.0)
    evidencia_descricao: float = Field(..., ge=0.0, le=1.0)
    aplicabilidade_contexto: float = Field(..., ge=0.0, le=1.0)
    distincao_alternativas: float = Field(..., ge=0.0, le=1.0)
    penalidade_total: float = Field(default=0.0, ge=0.0, le=1.0)
    motivos_penalidade: list[str] = Field(default_factory=list)


class AlocacaoSemantica(BaseModel):
    caso_id: str
    familia_alocada: str | None = None
    id_entrega_principal: str | None = None
    ids_entregas_adicionais: list[str] = Field(default_factory=list)
    classe_diagnostico: ClasseDiagnostico
    diagnostico_detalhado: DiagnosticoDetalhado = DiagnosticoDetalhado.NENHUM
    subescores: SubescoresRubrica
    coef_certeza_familia: float = Field(..., ge=0.0, le=0.99)
    coef_certeza_entrega: float = Field(..., ge=0.0, le=0.99)
    coef_certeza_diagnostico: float = Field(..., ge=0.0, le=0.99)
    faixa_certeza: FaixaCerteza
    alternativas_plausiveis: list[str] = Field(default_factory=list)
    evidencias_textuais: str = ""
    justificativa: str = Field(..., min_length=5)
    origem_decisao: Literal["ia", "revisao_humana"] = "ia"
    id_proposta_sugerida: str | None = None

    @model_validator(mode="after")
    def validar_regras_classe(self) -> "AlocacaoSemantica":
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


class RevisaoHumana(BaseModel):
    """Registro append-only de revisão humana (ADR-005, sem dados pessoais/LGPD)."""

    override_id: str
    caso_id: str
    campo_alterado: str
    valor_anterior: str | None = None
    valor_novo: str | None = None
    justificativa: str = Field(..., min_length=5)
    papel_revisor: Literal["analista_cgov", "coordenador_cgov", "gestor_unidade"] = "analista_cgov"
    data_revisao: datetime = Field(default_factory=datetime.now)

    @field_validator("justificativa")
    @classmethod
    def sem_vazio(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Justificativa não pode ser vazia")
        return v.strip()


class PropostaAgregadora(BaseModel):
    codigo_provisorio: str = Field(..., pattern=r"^PROV-[A-Z0-9]{2,6}-\d{3}$")
    id_familia_sugerida: str
    nome_proposto: str = Field(..., min_length=5)
    justificativa_lacuna: str = Field(..., min_length=10)
    casos_unicos_associados: int = Field(..., ge=1)
    registros_associados: int = Field(..., ge=1)
    prioridade: Literal["alta", "media", "baixa"] = "media"
    situacao: Literal["pendente", "aprovada", "rejeitada", "fundida"] = "pendente"
    data_decisao: date | None = None

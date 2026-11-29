"""Modelos tipados de staging (somente leitura) para as 6 planilhas-base da Fase 1."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RawProcessoCV:
    linha_excel: int
    proc_id: str
    proc_id_norm: str
    processo: str
    proc_tipo: str
    macro_id: str
    macroprocesso: str
    orientador: str
    supervisor: str
    lider: str
    lider_sigla: str
    colaborador: str
    colaborador_sigla: str


@dataclass(frozen=True)
class RawEntregaGR:
    linha_excel: int
    codigo_legado: str
    uorg: str
    macroentrega: str
    entrega_padronizada: str
    tipo: str
    destinatario: str
    descricao: str
    referencia_ri: str
    cg_responsavel: str
    macroentrega_sede_ref: str
    qtd_petrvs: int
    cobertura: str
    observacao: str


@dataclass(frozen=True)
class RawCorrespondenciaGR:
    linha_excel: int
    uorg_t1: str
    entrega_padronizada_t1: str
    ordem: int
    uorg_petrvs: str
    nome_entrega_petrvs: str
    id_petrvs: str


@dataclass(frozen=True)
class RawEntregaCNPC:
    linha_excel: int
    id_entrega: str
    familia: str
    entrega_padronizada: str
    descricao: str
    unidades_previstas: str
    referencia_ri: str
    texto_ri_consolidado: str
    qtd_alocacoes: int


@dataclass(frozen=True)
class RawCasoCNPC:
    linha_excel: int
    cluster_id: str
    quantidade: int
    unidade_sigla: str
    unidade_nome: str
    nome_entrega_realizada: str
    descricao_entrega: str
    id_entrega_padronizada: str
    familia_alocada: str
    entrega_padronizada: str
    coef_certeza_familia: float | None
    coef_certeza_entrega: float | None
    faixa_certeza: str
    metodo_alocacao: str
    justificativa_alocacao: str
    id_alternativa: str
    entrega_alternativa: str


@dataclass(frozen=True)
class RawEntregaUC:
    linha_excel: int
    id_entrega: str
    id_original_vazio: bool
    familia: str
    processo: str
    entrega_padronizada: str
    tipo: str
    objetivo_estrategico: str
    descricao: str
    aplicabilidade: str
    referencia_ri: str
    unidade_medida: str
    natureza: str
    observacao_aplicacao: str
    tipo_item: str
    etapa_catalogo: str


@dataclass(frozen=True)
class RawAlocacaoUC:
    linha_excel: int
    linha_origem: int
    cluster_id: str
    qtd_no_cluster: int
    nome_entrega_registrada: str
    descricao_entrega: str
    status_correspondencia: str
    multiplas_entregas: str
    familia_alocada: str
    correcao_usuario: str
    id_entrega_padronizada: str
    entrega_padronizada: str
    ids_entregas_adicionais: str
    origem_decisao: str
    diagnostico_revisao: str
    tipo_item_principal: str
    justificativa_revisao: str


@dataclass(frozen=True)
class RawEntregaSede:
    linha_excel: int
    id_entrega: str
    familia: str
    entrega_padronizada: str
    origem_fundamentacao: str
    processo_cv: str
    proc_id: str
    proc_id_norm: str
    lider_sigla_cv: str
    colaborador_sigla_cv: str
    referencia_ri: str
    uorg_nome_ri: str
    entrega_dft_associada: str
    uorgs_aplicaveis: str
    unidade_medida: str


@dataclass(frozen=True)
class RawItemEqualizador:
    linha_excel: int
    codigo_legado: str
    uorg: str
    macroentrega_gr: str
    entrega_gr: str
    macroentrega_sede_ref: str
    cg: str


@dataclass
class PacoteIngestaoFase1:
    """Conjunto consolidado das 6 bases lidas em staging."""

    cadeia_valor: list[RawProcessoCV] = field(default_factory=list)
    entregas_gr: list[RawEntregaGR] = field(default_factory=list)
    correspondencias_gr: list[RawCorrespondenciaGR] = field(default_factory=list)
    entregas_cnpc: list[RawEntregaCNPC] = field(default_factory=list)
    casos_cnpc: list[RawCasoCNPC] = field(default_factory=list)
    entregas_uc: list[RawEntregaUC] = field(default_factory=list)
    alocacoes_uc: list[RawAlocacaoUC] = field(default_factory=list)
    entregas_sede: list[RawEntregaSede] = field(default_factory=list)
    equalizador: list[RawItemEqualizador] = field(default_factory=list)
    versao_uc_utilizada: str = "v5"

"""Motor semântico dual plugável (ADR-003), cache persistente (RNF-10) e curadoria (ADR-005)."""

from .batch import (
    CatalogoSSOT,
    carregar_catalogo_ssot,
    exportar_lote_pendente_jsonl,
    importar_respostas_jsonl,
    preparar_casos_cnpc,
    preparar_casos_uc,
    validar_decisao_contra_catalogo,
)
from .cache import (
    CacheSemantico,
    calcular_chave_cache,
    calcular_hash_caso_consolidado,
)
from .contracts import (
    VERSAO_PROMPT_PADRAO,
    DecisaoSemanticaBruta,
    EntradaCacheSemantica,
    LoteSemanticoItem,
    RelatorioExecucaoSemantica,
)
from .engine import (
    MotorSemantico,
    converter_decisao_em_alocacao,
    salvar_relatorio_execucao,
)
from .extract_overrides import (
    ID_VOLUNTARIADO_D1,
    ResultadoExtracaoOverrides,
    extrair_revisoes_humanas_fase2,
)
from .provider import (
    ProvedorAPIOpcional,
    ProvedorArquivoJSONL,
    ProvedorBaselineLegado,
    ProvedorSemantico,
    resolver_codigo_ssot,
)

__all__ = [
    "CacheSemantico",
    "CatalogoSSOT",
    "DecisaoSemanticaBruta",
    "EntradaCacheSemantica",
    "ID_VOLUNTARIADO_D1",
    "LoteSemanticoItem",
    "MotorSemantico",
    "ProvedorAPIOpcional",
    "ProvedorArquivoJSONL",
    "ProvedorBaselineLegado",
    "ProvedorSemantico",
    "RelatorioExecucaoSemantica",
    "ResultadoExtracaoOverrides",
    "VERSAO_PROMPT_PADRAO",
    "calcular_chave_cache",
    "calcular_hash_caso_consolidado",
    "carregar_catalogo_ssot",
    "converter_decisao_em_alocacao",
    "exportar_lote_pendente_jsonl",
    "extrair_revisoes_humanas_fase2",
    "importar_respostas_jsonl",
    "preparar_casos_cnpc",
    "preparar_casos_uc",
    "resolver_codigo_ssot",
    "salvar_relatorio_execucao",
    "validar_decisao_contra_catalogo",
]

"""Módulo de ingestão determinística, proteção LGPD e unificação da Fase 1."""

from catalogo_icmbio.ingest.manifest import (
    VerificacaoArquivo,
    calcular_sha256,
    verificar_arquivos_manifesto,
)
from catalogo_icmbio.ingest.models_raw import PacoteIngestaoFase1
from catalogo_icmbio.ingest.readers import (
    carregar_fontes_fase1,
    ler_cadeia_valor,
    ler_cnpc_v4,
    ler_equalizador,
    ler_grs_v4,
    ler_sede_v4,
    ler_uc,
    resolver_caminhos_fase1,
)
from catalogo_icmbio.ingest.tipologia_mapper import (
    extrair_dispositivos_individuais,
    extrair_numeros_artigos,
    mapear_tipologias_cnpc,
    mapear_tipologias_gr,
    mapear_tipologias_por_artigos,
    mapear_tipologias_sede,
    mapear_tipologias_uc,
)
from catalogo_icmbio.ingest.unifier import (
    FAMILIAS_CANONICAS,
    ResultadoUnificacaoFase1,
    construir_ssot_e_cadernos,
    mapear_familia_canonica,
)
from catalogo_icmbio.ingest.xlsx_reader import (
    ler_aba_xlsx,
    limpar_sharepoint,
    normalizar_proc_id,
)

__all__ = [
    "FAMILIAS_CANONICAS",
    "PacoteIngestaoFase1",
    "ResultadoUnificacaoFase1",
    "VerificacaoArquivo",
    "calcular_sha256",
    "carregar_fontes_fase1",
    "construir_ssot_e_cadernos",
    "extrair_dispositivos_individuais",
    "extrair_numeros_artigos",
    "ler_aba_xlsx",
    "ler_cadeia_valor",
    "ler_cnpc_v4",
    "ler_equalizador",
    "ler_grs_v4",
    "ler_sede_v4",
    "ler_uc",
    "limpar_sharepoint",
    "mapear_familia_canonica",
    "mapear_tipologias_cnpc",
    "mapear_tipologias_gr",
    "mapear_tipologias_por_artigos",
    "mapear_tipologias_sede",
    "mapear_tipologias_uc",
    "normalizar_proc_id",
    "resolver_caminhos_fase1",
    "verificar_arquivos_manifesto",
]

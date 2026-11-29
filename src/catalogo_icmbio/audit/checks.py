"""Regras automatizadas de auditoria e guarda contra confusões recorrentes."""

from __future__ import annotations

from dataclasses import dataclass

from catalogo_icmbio.normalize import contem_padrao_lgpd, normalizar_texto_auxiliar
from catalogo_icmbio.schemas import CasoConsolidado


@dataclass(frozen=True)
class ResultadoAuditoria:
    aprovado: bool
    erros: list[str]
    alertas: list[str]


def auditar_reconciliacao(
    total_linhas_fonte: int,
    casos: list[CasoConsolidado],
) -> ResultadoAuditoria:
    """Garante reconciliação 1:1 entre linhas da fonte e soma das ocorrências dos casos únicos."""
    erros: list[str] = []
    alertas: list[str] = []
    soma_casos = sum(c.qtd_ocorrencias for c in casos)
    if soma_casos != total_linhas_fonte:
        erros.append(
            f"Falha de reconciliação: fonte={total_linhas_fonte} != soma_casos={soma_casos}"
        )
    ids = [c.caso_id for c in casos]
    if len(ids) != len(set(ids)):
        erros.append("IDs de casos consolidados duplicados")
    return ResultadoAuditoria(aprovado=len(erros) == 0, erros=erros, alertas=alertas)


def detectar_confusoes_recorrentes(texto: str) -> list[str]:
    """Sinaliza padrões conhecidos de erro semântico conforme skill padronizar-entregas-icmbio."""
    norm = normalizar_texto_auxiliar(texto)
    alertas: list[str] = []
    if "fiscalizacao" in norm and any(
        t in norm for t in ("contrato", "contratual", "terceirizado", "nota fiscal")
    ):
        alertas.append("CONFLITO_FISCALIZACAO_CONTRATUAL_VS_AMBIENTAL")
    if "plano de manejo" in norm and "fogo" in norm:
        alertas.append("CONFLITO_PM_VS_PMIF")
    if "monitora" in norm and "territorial" in norm:
        alertas.append("CONFLITO_MONITORA_VS_MONITORAMENTO_TERRITORIAL")
    if "pesquisa" in norm and any(t in norm for t in ("sisbio", "autorizacao", "licenciamento")):
        alertas.append("CONFLITO_APOIO_PESQUISA_VS_AUTORIZACAO")
    if any(norm == v or norm.startswith(v + " ") for v in ("reuniao", "rotina", "demanda")):
        alertas.append("RISCO_ATIVIDADE_SEM_PRODUTO_VERIFICAVEL")
    return alertas


def verificar_lgpd_em_textos(textos: list[str]) -> list[str]:
    """Verifica ausência de padrões de CPF ou e-mail em qualquer texto de saída."""
    violacoes: list[str] = []
    for idx, txt in enumerate(textos):
        achados = contem_padrao_lgpd(txt)
        if achados:
            violacoes.append(f"Item {idx}: detectado {', '.join(achados)}")
    return violacoes

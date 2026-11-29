"""Funções determinísticas de limpeza auxiliar, proteção LGPD e deduplicação exata."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import OrderedDict
from typing import Any

from catalogo_icmbio.schemas import CasoConsolidado

COLUNAS_LGPD_PROIBIDAS = frozenset(
    {
        "cpf",
        "matricula",
        "matricula_siape",
        "siape",
        "servidor",
        "nome_servidor",
        "nome_executor",
        "executor_nome",
        "responsavel_nome",
        "email",
        "e_mail",
        "telefone",
    }
)

_RE_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b(?!\s*/\s*\d{4}-\d{2})")
_RE_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_RE_SEI = re.compile(r"\b\d{5}\.\d{6}/\d{4}-\d{2}\b")
_RE_PONTUACAO = re.compile(r"[^a-z0-9\s]")
_RE_ESPACOS = re.compile(r"\s+")


def normalizar_texto_auxiliar(texto: str | None) -> str:
    """Gera cópia normalizada apenas para comparação exata, sem alterar o original."""
    if not texto:
        return ""
    sem_acento = (
        unicodedata.normalize("NFKD", str(texto))
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    sem_sei = _RE_SEI.sub(" ", sem_acento)
    sem_pont = _RE_PONTUACAO.sub(" ", sem_sei)
    return _RE_ESPACOS.sub(" ", sem_pont).strip()


def contem_padrao_lgpd(texto: str | None) -> list[str]:
    """Retorna lista de padrões pessoais detectados (CPF ou e-mail) em um texto."""
    if not texto:
        return []
    achados: list[str] = []
    if _RE_CPF.search(texto):
        achados.append("CPF")
    if _RE_EMAIL.search(texto):
        achados.append("EMAIL")
    return achados


def filtrar_colunas_lgpd(
    registros: list[dict[str, Any]], *, modo_estrito: bool = True
) -> tuple[list[dict[str, Any]], list[str]]:
    """Remove ou bloqueia colunas proibidas pela política LGPD da CGOV (RNF-01)."""
    if not registros:
        return [], []
    colunas_encontradas: set[str] = set()
    for reg in registros:
        for col in reg.keys():
            if normalizar_texto_auxiliar(col).replace(" ", "_") in COLUNAS_LGPD_PROIBIDAS:
                colunas_encontradas.add(col)

    if colunas_encontradas and modo_estrito:
        raise ValueError(
            f"Violação LGPD detectada na ingestão: colunas proibidas {sorted(colunas_encontradas)}"
        )

    limpos = [
        {k: v for k, v in reg.items() if k not in colunas_encontradas} for reg in registros
    ]
    return limpos, sorted(colunas_encontradas)


def consolidar_casos_exatos(
    registros: list[dict[str, Any]],
    *,
    col_nome: str = "nome_entrega",
    col_descricao: str = "descricao_entrega",
    col_unidade: str = "unidade_sigla",
    prefixo_id: str = "CASO",
) -> list[CasoConsolidado]:
    """Consolida registros idênticos pela chave exata nome_normalizado + descricao_normalizada."""
    grupos: OrderedDict[str, dict[str, Any]] = OrderedDict()

    for idx, reg in enumerate(registros, start=1):
        linha_origem = int(reg.get("linha_origem", idx))
        nome_orig = str(reg.get(col_nome) or "").strip()
        desc_orig = str(reg.get(col_descricao) or "").strip()
        unidade = str(reg.get(col_unidade) or "").strip()

        chave = f"{normalizar_texto_auxiliar(nome_orig)} || {normalizar_texto_auxiliar(desc_orig)}"
        if chave not in grupos:
            grupos[chave] = {
                "nome_original": nome_orig,
                "descricao_original": desc_orig,
                "unidades": set(),
                "linhas": [],
            }
        grupos[chave]["linhas"].append(linha_origem)
        if unidade:
            grupos[chave]["unidades"].add(unidade)

    casos: list[CasoConsolidado] = []
    for seq, (chave, dados) in enumerate(grupos.items(), start=1):
        digest = hashlib.sha256(chave.encode("utf-8")).hexdigest()[:6].upper()
        casos.append(
            CasoConsolidado(
                caso_id=f"{prefixo_id}-{seq:05d}-{digest}",
                chave_normalizada=chave,
                nome_original=dados["nome_original"],
                descricao_original=dados["descricao_original"],
                qtd_ocorrencias=len(dados["linhas"]),
                unidades_origem=sorted(dados["unidades"]),
                linhas_origem=dados["linhas"],
            )
        )
    return casos

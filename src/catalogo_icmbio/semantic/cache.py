"""Cache persistente por (hash_caso_consolidado, versao_catalogo, versao_rubrica) [RNF-10]."""

from __future__ import annotations

import hashlib
from pathlib import Path

from catalogo_icmbio.schemas import CasoConsolidado, TipologiaUORG
from catalogo_icmbio.semantic.contracts import (
    VERSAO_PROMPT_PADRAO,
    DecisaoSemanticaBruta,
    EntradaCacheSemantica,
)


def calcular_hash_caso_consolidado(
    caso: CasoConsolidado,
    tipologia: TipologiaUORG | str,
) -> str:
    """Calcula hash determinístico do caso consolidado independente da ordem de leitura."""
    tip_str = tipologia.value if isinstance(tipologia, TipologiaUORG) else str(tipologia)
    payload = f"{caso.chave_normalizada}|{tip_str}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def calcular_chave_cache(
    hash_caso_consolidado: str,
    versao_catalogo: str,
    versao_rubrica: str,
    versao_prompt: str = VERSAO_PROMPT_PADRAO,
) -> str:
    """Gera a chave composta do cache (RNF-10)."""
    bruto = f"{hash_caso_consolidado}|{versao_catalogo}|{versao_rubrica}|{versao_prompt}"
    return hashlib.sha256(bruto.encode("utf-8")).hexdigest()


class CacheSemantico:
    """Armazenamento append-only em JSONL com índice em memória para economia de tokens."""

    def __init__(self, caminho_jsonl: Path) -> None:
        self.caminho_jsonl = caminho_jsonl
        self._indice: dict[str, EntradaCacheSemantica] = {}
        self._carregar()

    def _carregar(self) -> None:
        if not self.caminho_jsonl.exists():
            return
        for linha in self.caminho_jsonl.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if not linha:
                continue
            entrada = EntradaCacheSemantica.model_validate_json(linha)
            self._indice[entrada.chave_cache] = entrada

    def __len__(self) -> int:
        return len(self._indice)

    def buscar(
        self,
        hash_caso_consolidado: str,
        versao_catalogo: str,
        versao_rubrica: str,
        versao_prompt: str = VERSAO_PROMPT_PADRAO,
    ) -> DecisaoSemanticaBruta | None:
        chave = calcular_chave_cache(
            hash_caso_consolidado, versao_catalogo, versao_rubrica, versao_prompt
        )
        entrada = self._indice.get(chave)
        return entrada.decisao if entrada else None

    def gravar(
        self,
        hash_caso_consolidado: str,
        versao_catalogo: str,
        versao_rubrica: str,
        decisao: DecisaoSemanticaBruta,
        versao_prompt: str = VERSAO_PROMPT_PADRAO,
    ) -> EntradaCacheSemantica:
        chave = calcular_chave_cache(
            hash_caso_consolidado, versao_catalogo, versao_rubrica, versao_prompt
        )
        entrada = EntradaCacheSemantica(
            chave_cache=chave,
            hash_caso_consolidado=hash_caso_consolidado,
            versao_catalogo=versao_catalogo,
            versao_rubrica=versao_rubrica,
            versao_prompt=versao_prompt,
            decisao=decisao,
        )
        self._indice[chave] = entrada
        self.caminho_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with self.caminho_jsonl.open("a", encoding="utf-8") as fh:
            fh.write(entrada.model_dump_json() + "\n")
        return entrada

"""Persistência e aplicação determinística de overrides humanos sem sobrescrita silenciosa."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from catalogo_icmbio.schemas import AlocacaoSemantica, RevisaoHumana


def carregar_overrides(caminho_jsonl: Path) -> list[RevisaoHumana]:
    if not caminho_jsonl.exists():
        return []
    revisoes: list[RevisaoHumana] = []
    for linha in caminho_jsonl.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if linha:
            revisoes.append(RevisaoHumana.model_validate_json(linha))
    return revisoes


def registrar_override(caminho_jsonl: Path, revisao: RevisaoHumana) -> None:
    """Adiciona revisão em modo append-only, preservando histórico integral."""
    caminho_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with caminho_jsonl.open("a", encoding="utf-8") as fh:
        fh.write(revisao.model_dump_json() + "\n")


def aplicar_overrides(
    alocacoes: list[AlocacaoSemantica],
    revisoes: list[RevisaoHumana],
) -> tuple[list[AlocacaoSemantica], list[dict[str, Any]]]:
    """Aplica revisões humanas em ordem cronológica, retornando alocações atualizadas e diff."""
    mapa = {a.caso_id: a.model_dump() for a in alocacoes}
    diffs: list[dict[str, Any]] = []

    for rev in sorted(revisoes, key=lambda r: r.data_revisao):
        if rev.caso_id not in mapa:
            continue
        atual = mapa[rev.caso_id]
        campo = rev.campo_alterado
        if campo not in atual:
            raise ValueError(f"Campo inválido no override {rev.override_id}: {campo}")
        anterior = atual[campo]
        atual[campo] = rev.valor_novo
        atual["origem_decisao"] = "revisao_humana"
        diffs.append(
            {
                "override_id": rev.override_id,
                "caso_id": rev.caso_id,
                "campo": campo,
                "anterior": anterior,
                "novo": rev.valor_novo,
                "justificativa": rev.justificativa,
            }
        )

    atualizadas = [AlocacaoSemantica.model_validate(d) for d in mapa.values()]
    return atualizadas, diffs

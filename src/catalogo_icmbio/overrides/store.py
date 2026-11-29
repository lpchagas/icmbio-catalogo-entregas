"""Persistência e aplicação determinística de overrides humanos sem sobrescrita silenciosa."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from catalogo_icmbio.normalize import contem_padrao_lgpd
from catalogo_icmbio.schemas import AlocacaoSemantica, ClasseDiagnostico, RevisaoHumana
from catalogo_icmbio.scoring import classificar_faixa_certeza

_CAMPOS_LISTA = frozenset({"ids_entregas_adicionais", "alternativas_plausiveis"})
_CAMPOS_FLOAT = frozenset(
    {"coef_certeza_familia", "coef_certeza_entrega", "coef_certeza_diagnostico"}
)


def _validar_lgpd_revisao(revisao: RevisaoHumana) -> None:
    """Bloqueia persistência de qualquer override contendo CPF ou e-mail (RNF-01)."""
    for nome_campo, valor in (
        ("justificativa", revisao.justificativa),
        ("valor_novo", revisao.valor_novo),
        ("valor_anterior", revisao.valor_anterior),
    ):
        achados = contem_padrao_lgpd(valor)
        if achados:
            raise ValueError(
                f"Violação LGPD no override {revisao.override_id} ({nome_campo}): {', '.join(achados)}"
            )


def _coercionar_valor_campo(campo: str, valor_novo: str | None) -> Any:
    if campo in _CAMPOS_LISTA:
        if not valor_novo:
            return []
        texto = valor_novo.strip()
        if texto.startswith("["):
            parsed = json.loads(texto)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        return [p.strip() for p in texto.replace(",", ";").split(";") if p.strip()]
    if campo in _CAMPOS_FLOAT:
        if valor_novo is None or not str(valor_novo).strip():
            return 0.0
        return round(min(max(0.0, float(valor_novo)), 0.99), 4)
    if campo in {"id_entrega_principal", "familia_alocada", "id_proposta_sugerida"}:
        if valor_novo is None or not str(valor_novo).strip():
            return None
        return str(valor_novo).strip()
    return valor_novo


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
    """Adiciona revisão em modo append-only, preservando histórico integral e LGPD."""
    _validar_lgpd_revisao(revisao)
    caminho_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with caminho_jsonl.open("a", encoding="utf-8") as fh:
        fh.write(revisao.model_dump_json() + "\n")


def registrar_overrides_em_lote(
    caminho_jsonl: Path,
    revisoes: list[RevisaoHumana],
) -> tuple[int, int]:
    """Insere revisões em modo append-only com idempotência por override_id.

    Retorna (qtd_inseridos, qtd_ignorados_duplicados).
    """
    existentes = {r.override_id for r in carregar_overrides(caminho_jsonl)}
    inseridos = 0
    ignorados = 0
    novos: list[RevisaoHumana] = []

    for rev in revisoes:
        if rev.override_id in existentes:
            ignorados += 1
            continue
        _validar_lgpd_revisao(rev)
        existentes.add(rev.override_id)
        novos.append(rev)
        inseridos += 1

    if novos:
        caminho_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with caminho_jsonl.open("a", encoding="utf-8") as fh:
            for rev in novos:
                fh.write(rev.model_dump_json() + "\n")

    return inseridos, ignorados


def aplicar_overrides(
    alocacoes: list[AlocacaoSemantica],
    revisoes: list[RevisaoHumana],
) -> tuple[list[AlocacaoSemantica], list[dict[str, Any]]]:
    """Aplica revisões humanas em ordem cronológica, preservando precedência humana e coerência."""
    mapa = {a.caso_id: a.model_dump() for a in alocacoes}
    diffs: list[dict[str, Any]] = []
    casos_tocados: set[str] = set()
    classe_explicita_por_caso: set[str] = set()

    for rev in sorted(revisoes, key=lambda r: (r.data_revisao, r.override_id)):
        if rev.caso_id not in mapa:
            continue
        atual = mapa[rev.caso_id]
        campo = rev.campo_alterado
        if campo not in atual:
            raise ValueError(f"Campo inválido no override {rev.override_id}: {campo}")
        anterior = atual[campo]
        valor_coerc = _coercionar_valor_campo(campo, rev.valor_novo)
        atual[campo] = valor_coerc
        atual["origem_decisao"] = "revisao_humana"
        casos_tocados.add(rev.caso_id)
        if campo == "classe_diagnostico":
            classe_explicita_por_caso.add(rev.caso_id)

        diffs.append(
            {
                "override_id": rev.override_id,
                "caso_id": rev.caso_id,
                "campo": campo,
                "anterior": anterior,
                "novo": valor_coerc,
                "justificativa": rev.justificativa,
                "papel_revisor": rev.papel_revisor,
            }
        )

    # Ajustar coerência de classe e recalcular faixa de certeza após consolidar todos os campos do caso
    for caso_id in casos_tocados:
        atual = mapa[caso_id]
        classe_atual = str(atual["classe_diagnostico"])
        id_princ = atual.get("id_entrega_principal")
        adicionais = atual.get("ids_entregas_adicionais") or []

        if caso_id not in classe_explicita_por_caso:
            if id_princ is None:
                atual["classe_diagnostico"] = ClasseDiagnostico.SEM_CORRESPONDENCIA.value
            elif adicionais:
                atual["classe_diagnostico"] = ClasseDiagnostico.ENTREGA_COMPOSTA.value
            elif classe_atual == ClasseDiagnostico.SEM_CORRESPONDENCIA.value:
                atual["classe_diagnostico"] = ClasseDiagnostico.CORRESPONDENCIA_DIRETA.value
        else:
            if classe_atual == ClasseDiagnostico.SEM_CORRESPONDENCIA.value:
                atual["id_entrega_principal"] = None
                atual["ids_entregas_adicionais"] = []
            elif classe_atual != ClasseDiagnostico.ENTREGA_COMPOSTA.value and not adicionais:
                atual["ids_entregas_adicionais"] = []

        atual["faixa_certeza"] = classificar_faixa_certeza(
            float(atual["coef_certeza_entrega"])
        ).value

    atualizadas = [AlocacaoSemantica.model_validate(d) for d in mapa.values()]
    return atualizadas, diffs

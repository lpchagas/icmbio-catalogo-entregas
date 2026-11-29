"""Serviço de registro seguro de revisões humanas via app local (ADR-005 + LGPD)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from catalogo_icmbio.normalize import contem_padrao_lgpd
from catalogo_icmbio.overrides.store import registrar_overrides_em_lote
from catalogo_icmbio.schemas import AlocacaoSemantica, ClasseDiagnostico, RevisaoHumana
from catalogo_icmbio.semantic.batch import CatalogoSSOT

PapelRevisor = Literal["analista_cgov", "coordenador_cgov", "gestor_unidade"]

_CODIGOS_CURTOS = {
    "familia_alocada": "FAM",
    "id_entrega_principal": "ENT",
    "ids_entregas_adicionais": "ADD",
    "classe_diagnostico": "CLS",
}


@dataclass(frozen=True)
class ResultadoRegistroRevisaoUI:
    caso_id: str
    revisoes_geradas: list[RevisaoHumana]
    inseridos: int
    ignorados_duplicados: int


def _override_id_ui(
    bloco: str,
    caso_id: str,
    campo: str,
    valor_novo: str | None,
    justificativa: str,
) -> str:
    chave = f"app|{bloco.lower()}|{caso_id}|{campo}|{valor_novo or ''}|{justificativa.strip()}"
    digest = hashlib.sha256(chave.encode("utf-8")).hexdigest()[:8].upper()
    curto = _CODIGOS_CURTOS.get(campo, campo[:3].upper())
    return f"APP-{bloco.upper()}-{caso_id}-{curto}-{digest}"


def registrar_revisao_caso_ui(
    *,
    bloco: str,
    alocacao_atual: AlocacaoSemantica,
    novo_id_entrega_principal: str | None,
    novos_ids_adicionais: list[str],
    nova_classe_diagnostico: ClasseDiagnostico,
    justificativa: str,
    papel_revisor: PapelRevisor,
    catalogo: CatalogoSSOT,
    caminho_overrides: Path,
) -> ResultadoRegistroRevisaoUI:
    """Valida regras SSOT/LGPD/coerência e grava revisão append-only em revisoes_humanas.jsonl."""
    just_limpa = justificativa.strip()
    if len(just_limpa) < 5:
        raise ValueError("Justificativa obrigatória com no mínimo 5 caracteres.")

    achados_lgpd = contem_padrao_lgpd(just_limpa)
    if achados_lgpd:
        raise ValueError(
            f"Violação LGPD detectada na justificativa ({', '.join(achados_lgpd)}). "
            "Remova qualquer CPF, e-mail ou dado pessoal."
        )

    id_princ = (novo_id_entrega_principal or "").strip().upper() or None
    adicionais = list(
        dict.fromkeys(c.strip().upper() for c in novos_ids_adicionais if c and c.strip())
    )
    if id_princ and id_princ in adicionais:
        adicionais = [c for c in adicionais if c != id_princ]

    if nova_classe_diagnostico == ClasseDiagnostico.SEM_CORRESPONDENCIA:
        id_princ = None
        adicionais = []
        nova_familia: str | None = None
    else:
        if not id_princ:
            raise ValueError(
                "Selecione uma entrega principal do SSOT ou escolha a classe "
                "'sem_correspondencia_significativa'."
            )
        if id_princ not in catalogo.entregas_por_id:
            raise ValueError(f"Entrega principal inexistente no SSOT: {id_princ}")
        inexistentes = [c for c in adicionais if c not in catalogo.entregas_por_id]
        if inexistentes:
            raise ValueError(f"Entrega(s) adicional(is) inexistente(s) no SSOT: {', '.join(inexistentes)}")
        if nova_classe_diagnostico == ClasseDiagnostico.ENTREGA_COMPOSTA and not adicionais:
            raise ValueError(
                "Classe 'entrega_composta' exige ao menos uma entrega adicional selecionada."
            )
        if adicionais and nova_classe_diagnostico != ClasseDiagnostico.ENTREGA_COMPOSTA:
            nova_classe_diagnostico = ClasseDiagnostico.ENTREGA_COMPOSTA
        nova_familia = catalogo.entregas_por_id[id_princ]["id_familia"]

    mudancas: list[tuple[str, str | None, str | None]] = []
    if nova_familia != alocacao_atual.familia_alocada:
        mudancas.append(("familia_alocada", alocacao_atual.familia_alocada, nova_familia))
    if id_princ != alocacao_atual.id_entrega_principal:
        mudancas.append(("id_entrega_principal", alocacao_atual.id_entrega_principal, id_princ))
    ant_add = "; ".join(alocacao_atual.ids_entregas_adicionais)
    novo_add = "; ".join(adicionais)
    if novo_add != ant_add:
        mudancas.append(("ids_entregas_adicionais", ant_add, novo_add))
    if nova_classe_diagnostico != alocacao_atual.classe_diagnostico:
        mudancas.append(
            (
                "classe_diagnostico",
                alocacao_atual.classe_diagnostico.value,
                nova_classe_diagnostico.value,
            )
        )

    if not mudancas:
        raise ValueError("Nenhuma alteração detectada em relação à alocação atual do caso.")

    revisoes = [
        RevisaoHumana(
            override_id=_override_id_ui(bloco, alocacao_atual.caso_id, campo, novo, just_limpa),
            caso_id=alocacao_atual.caso_id,
            campo_alterado=campo,
            valor_anterior=anterior,
            valor_novo=novo,
            justificativa=just_limpa,
            papel_revisor=papel_revisor,
        )
        for campo, anterior, novo in mudancas
    ]

    inseridos, ignorados = registrar_overrides_em_lote(caminho_overrides, revisoes)
    return ResultadoRegistroRevisaoUI(
        caso_id=alocacao_atual.caso_id,
        revisoes_geradas=revisoes,
        inseridos=inseridos,
        ignorados_duplicados=ignorados,
    )

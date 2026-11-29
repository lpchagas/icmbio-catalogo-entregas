"""Extração auditável de revisões humanas (CNPC v4 + Deliberação D1 + UC v5) para JSONL."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from catalogo_icmbio.ingest.models_raw import PacoteIngestaoFase1, RawAlocacaoUC
from catalogo_icmbio.normalize import normalizar_texto_auxiliar
from catalogo_icmbio.overrides import registrar_overrides_em_lote
from catalogo_icmbio.schemas import ClasseDiagnostico, DiagnosticoDetalhado, RevisaoHumana
from catalogo_icmbio.semantic.batch import (
    CatalogoSSOT,
    preparar_casos_cnpc,
    preparar_casos_uc,
)
from catalogo_icmbio.semantic.provider import (
    _mapear_classe_uc,
    _prioridade_origem_uc,
    _sanitizar_texto_lgpd,
    resolver_codigo_ssot,
)

ID_VOLUNTARIADO_D1 = "ENT-SOC-004"
DATA_DELIBERACAO_D1 = datetime(2026, 11, 29, 12, 0, 0)
DATA_BASE_CNPC_V4 = datetime(2026, 8, 7, 12, 0, 0)
DATA_BASE_UC_V5 = datetime(2026, 11, 28, 12, 0, 0)


@dataclass(frozen=True)
class ResultadoExtracaoOverrides:
    total_revisoes_geradas: int
    inseridos: int
    ignorados_duplicados: int
    cnpc_d1_voluntariado_casos: int
    cnpc_d1_sem_corresp_casos: int
    cnpc_revisao_merito_casos: int
    uc_revisao_usuario_casos: int
    caminho_jsonl: Path


def _gerar_overrides_cnpc(
    pacote: PacoteIngestaoFase1,
    catalogo: CatalogoSSOT,
) -> tuple[list[RevisaoHumana], int, int, int]:
    _, casos_cnpc = preparar_casos_cnpc(pacote)
    caso_id_por_chave = {c.chave_normalizada: c.caso_id for c in casos_cnpc}

    revisoes: list[RevisaoHumana] = []
    d1_vol = 0
    d1_sem = 0
    merito_v4 = 0

    for raw in pacote.casos_cnpc:
        chave = (
            f"{normalizar_texto_auxiliar(raw.nome_entrega_realizada)} || "
            f"{normalizar_texto_auxiliar(raw.descricao_entrega)}"
        )
        caso_id = caso_id_por_chave.get(chave)
        if not caso_id:
            continue

        texto_full = f"{raw.nome_entrega_realizada} {raw.descricao_entrega}".lower()

        # 1) Casos sem ID final -> Deliberação D1 (29/11/2026)
        if not raw.id_entrega_padronizada.strip():
            if "voluntar" in texto_full:
                d1_vol += 1
                ent_vol = catalogo.entregas_por_id[ID_VOLUNTARIADO_D1]
                just_d1 = (
                    "Deliberação D1 (29/11/2026 — Coordenador CGOV): aplicabilidade da entrega "
                    f"de Voluntariado ({ID_VOLUNTARIADO_D1}) estendida para CNPC_BASES."
                )
                revisoes.extend(
                    [
                        RevisaoHumana(
                            override_id=f"OVR-CNPC-D1-VOL-{raw.cluster_id}-ENT",
                            caso_id=caso_id,
                            campo_alterado="id_entrega_principal",
                            valor_anterior=None,
                            valor_novo=ID_VOLUNTARIADO_D1,
                            justificativa=just_d1,
                            papel_revisor="coordenador_cgov",
                            data_revisao=DATA_DELIBERACAO_D1,
                        ),
                        RevisaoHumana(
                            override_id=f"OVR-CNPC-D1-VOL-{raw.cluster_id}-FAM",
                            caso_id=caso_id,
                            campo_alterado="familia_alocada",
                            valor_anterior=None,
                            valor_novo=ent_vol["id_familia"],
                            justificativa=just_d1,
                            papel_revisor="coordenador_cgov",
                            data_revisao=DATA_DELIBERACAO_D1,
                        ),
                        RevisaoHumana(
                            override_id=f"OVR-CNPC-D1-VOL-{raw.cluster_id}-CLS",
                            caso_id=caso_id,
                            campo_alterado="classe_diagnostico",
                            valor_anterior=ClasseDiagnostico.SEM_CORRESPONDENCIA.value,
                            valor_novo=ClasseDiagnostico.CORRESPONDENCIA_DIRETA.value,
                            justificativa=just_d1,
                            papel_revisor="coordenador_cgov",
                            data_revisao=DATA_DELIBERACAO_D1,
                        ),
                        RevisaoHumana(
                            override_id=f"OVR-CNPC-D1-VOL-{raw.cluster_id}-DIAG",
                            caso_id=caso_id,
                            campo_alterado="diagnostico_detalhado",
                            valor_anterior=DiagnosticoDetalhado.ENTREGA_AGREGADORA.value,
                            valor_novo=DiagnosticoDetalhado.NENHUM.value,
                            justificativa=just_d1,
                            papel_revisor="coordenador_cgov",
                            data_revisao=DATA_DELIBERACAO_D1,
                        ),
                        RevisaoHumana(
                            override_id=f"OVR-CNPC-D1-VOL-{raw.cluster_id}-COEF",
                            caso_id=caso_id,
                            campo_alterado="coef_certeza_entrega",
                            valor_anterior=None,
                            valor_novo="0.92",
                            justificativa=just_d1,
                            papel_revisor="coordenador_cgov",
                            data_revisao=DATA_DELIBERACAO_D1,
                        ),
                    ]
                )
            else:
                d1_sem += 1
                just_sem = (
                    "Deliberação D1 (29/11/2026 — Coordenador CGOV): manter como "
                    "sem_correspondencia_significativa para orientar desdobramento/redação no próximo ciclo PGD."
                )
                revisoes.append(
                    RevisaoHumana(
                        override_id=f"OVR-CNPC-D1-SEM-{raw.cluster_id}-CLS",
                        caso_id=caso_id,
                        campo_alterado="classe_diagnostico",
                        valor_anterior=None,
                        valor_novo=ClasseDiagnostico.SEM_CORRESPONDENCIA.value,
                        justificativa=just_sem,
                        papel_revisor="coordenador_cgov",
                        data_revisao=DATA_DELIBERACAO_D1,
                    )
                )
            continue

        # 2) Casos CNPC v4 com revisão de mérito consolidada (abrange as 52 revisões humanas do CNPC)
        if "revisao de merito" in normalizar_texto_auxiliar(raw.metodo_alocacao):
            id_mestre = resolver_codigo_ssot(
                "CNPC", raw.id_entrega_padronizada, raw.entrega_padronizada, catalogo
            )
            if id_mestre:
                merito_v4 += 1
                fam = catalogo.entregas_por_id[id_mestre]["id_familia"]
                just_v4 = _sanitizar_texto_lgpd(
                    f"Revisão de mérito consolidada no Bloco CNPC v4 (cluster {raw.cluster_id}): "
                    f"{raw.justificativa_alocacao or raw.entrega_padronizada}"
                )
                revisoes.extend(
                    [
                        RevisaoHumana(
                            override_id=f"OVR-CNPC-V4-{raw.cluster_id}-ENT",
                            caso_id=caso_id,
                            campo_alterado="id_entrega_principal",
                            valor_anterior=None,
                            valor_novo=id_mestre,
                            justificativa=just_v4,
                            papel_revisor="analista_cgov",
                            data_revisao=DATA_BASE_CNPC_V4,
                        ),
                        RevisaoHumana(
                            override_id=f"OVR-CNPC-V4-{raw.cluster_id}-FAM",
                            caso_id=caso_id,
                            campo_alterado="familia_alocada",
                            valor_anterior=None,
                            valor_novo=fam,
                            justificativa=just_v4,
                            papel_revisor="analista_cgov",
                            data_revisao=DATA_BASE_CNPC_V4,
                        ),
                    ]
                )

    return revisoes, d1_vol, d1_sem, merito_v4


def _gerar_overrides_uc(
    pacote: PacoteIngestaoFase1,
    catalogo: CatalogoSSOT,
) -> tuple[list[RevisaoHumana], int]:
    _, casos_uc = preparar_casos_uc(pacote)
    caso_id_por_chave = {c.chave_normalizada: c.caso_id for c in casos_uc}

    # Seleciona a linha mais autoritativa com marcação de revisão humana por caso consolidado
    humanos_por_chave: dict[str, RawAlocacaoUC] = {}
    for raw in pacote.alocacoes_uc:
        origem_norm = normalizar_texto_auxiliar(raw.origem_decisao)
        tem_revisao_humana = (
            "revisao do usuario" in origem_norm
            or "orientacao do usuario" in origem_norm
            or bool(raw.correcao_usuario.strip())
        )
        if not tem_revisao_humana:
            continue
        chave = (
            f"{normalizar_texto_auxiliar(raw.nome_entrega_registrada)} || "
            f"{normalizar_texto_auxiliar(raw.descricao_entrega)}"
        )
        atual = humanos_por_chave.get(chave)
        if atual is None or _prioridade_origem_uc(raw) > _prioridade_origem_uc(atual):
            humanos_por_chave[chave] = raw

    revisoes: list[RevisaoHumana] = []
    casos_extraidos = 0

    for chave, raw in sorted(humanos_por_chave.items()):
        caso_id = caso_id_por_chave.get(chave)
        if not caso_id:
            continue

        classe, diag = _mapear_classe_uc(raw.status_correspondencia)
        id_mestre = resolver_codigo_ssot(
            "UC", raw.id_entrega_padronizada, raw.entrega_padronizada, catalogo
        )
        adicionais: list[str] = []
        if raw.ids_entregas_adicionais:
            for p in re.split(r"[;,+/\n]+", raw.ids_entregas_adicionais):
                cod_add = resolver_codigo_ssot("UC", p.strip(), "", catalogo)
                if cod_add and cod_add != id_mestre and cod_add not in adicionais:
                    adicionais.append(cod_add)

        if id_mestre is None:
            classe = ClasseDiagnostico.SEM_CORRESPONDENCIA
            adicionais = []
            fam = None
        else:
            fam = catalogo.entregas_por_id[id_mestre]["id_familia"]
            if classe == ClasseDiagnostico.SEM_CORRESPONDENCIA:
                classe = ClasseDiagnostico.CORRESPONDENCIA_APROXIMADA
            if classe == ClasseDiagnostico.ENTREGA_COMPOSTA and not adicionais:
                classe = ClasseDiagnostico.CORRESPONDENCIA_APROXIMADA

        correcao_txt = _sanitizar_texto_lgpd(raw.correcao_usuario)
        just_raw = _sanitizar_texto_lgpd(raw.justificativa_revisao or raw.diagnostico_revisao)
        just = (
            f"Revisão humana UC v5 ({raw.origem_decisao or 'correção'}; "
            f"marcação='{correcao_txt or 'confirmada'}'): {just_raw or raw.status_correspondencia}"
        )
        papel = (
            "gestor_unidade"
            if "usuario" in normalizar_texto_auxiliar(raw.origem_decisao)
            else "analista_cgov"
        )
        prefixo = f"OVR-UC-V5-{caso_id}"
        casos_extraidos += 1

        revisoes.append(
            RevisaoHumana(
                override_id=f"{prefixo}-ENT",
                caso_id=caso_id,
                campo_alterado="id_entrega_principal",
                valor_anterior=None,
                valor_novo=id_mestre,
                justificativa=just,
                papel_revisor=papel,
                data_revisao=DATA_BASE_UC_V5,
            )
        )
        revisoes.append(
            RevisaoHumana(
                override_id=f"{prefixo}-FAM",
                caso_id=caso_id,
                campo_alterado="familia_alocada",
                valor_anterior=None,
                valor_novo=fam,
                justificativa=just,
                papel_revisor=papel,
                data_revisao=DATA_BASE_UC_V5,
            )
        )
        revisoes.append(
            RevisaoHumana(
                override_id=f"{prefixo}-ADD",
                caso_id=caso_id,
                campo_alterado="ids_entregas_adicionais",
                valor_anterior=None,
                valor_novo=json.dumps(adicionais, ensure_ascii=False),
                justificativa=just,
                papel_revisor=papel,
                data_revisao=DATA_BASE_UC_V5,
            )
        )
        revisoes.append(
            RevisaoHumana(
                override_id=f"{prefixo}-CLS",
                caso_id=caso_id,
                campo_alterado="classe_diagnostico",
                valor_anterior=None,
                valor_novo=classe.value,
                justificativa=just,
                papel_revisor=papel,
                data_revisao=DATA_BASE_UC_V5,
            )
        )
        revisoes.append(
            RevisaoHumana(
                override_id=f"{prefixo}-DIAG",
                caso_id=caso_id,
                campo_alterado="diagnostico_detalhado",
                valor_anterior=None,
                valor_novo=diag.value,
                justificativa=just,
                papel_revisor=papel,
                data_revisao=DATA_BASE_UC_V5,
            )
        )

    return revisoes, casos_extraidos


def extrair_revisoes_humanas_fase2(
    pacote: PacoteIngestaoFase1,
    catalogo: CatalogoSSOT,
    caminho_overrides_jsonl: Path,
) -> ResultadoExtracaoOverrides:
    """Extrai revisões humanas de CNPC v4 (+ D1) e UC v5 para revisoes_humanas.jsonl (idempotente)."""
    rev_cnpc, d1_vol, d1_sem, merito_v4 = _gerar_overrides_cnpc(pacote, catalogo)
    rev_uc, uc_casos = _gerar_overrides_uc(pacote, catalogo)
    todas = rev_cnpc + rev_uc
    inseridos, ignorados = registrar_overrides_em_lote(caminho_overrides_jsonl, todas)
    return ResultadoExtracaoOverrides(
        total_revisoes_geradas=len(todas),
        inseridos=inseridos,
        ignorados_duplicados=ignorados,
        cnpc_d1_voluntariado_casos=d1_vol,
        cnpc_d1_sem_corresp_casos=d1_sem,
        cnpc_revisao_merito_casos=merito_v4,
        uc_revisao_usuario_casos=uc_casos,
        caminho_jsonl=caminho_overrides_jsonl,
    )

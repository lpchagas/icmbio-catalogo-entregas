"""Aplicativo local Streamlit — Catálogo Mestre de Entregas do ICMBio (CGOV/CGGE)."""

from __future__ import annotations

import io
from pathlib import Path

import streamlit as st

from catalogo_icmbio.app.data_service import (
    BaseCatalogoApp,
    calcular_resumo_governanca,
    carregar_base_catalogo,
    carregar_itens_curadoria,
    filtrar_entregas,
    filtrar_itens_curadoria,
)
from catalogo_icmbio.app.review_service import registrar_revisao_caso_ui
from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.export.cgov_xlsx import carregar_alocacoes_jsonl
from catalogo_icmbio.overrides import (
    aplicar_overrides,
    carregar_overrides,
    extrair_diff_planilha_cgov,
    importar_diff_planilha_cgov,
)
from catalogo_icmbio.schemas import ClasseDiagnostico, FaixaCerteza, StatusCarta, TipologiaUORG
from catalogo_icmbio.semantic.batch import carregar_catalogo_ssot


def _assinatura_arquivo(caminho: Path) -> tuple[bool, int, int]:
    if not caminho.exists():
        return (False, 0, 0)
    stat = caminho.stat()
    return (True, stat.st_size, stat.st_mtime_ns)


@st.cache_data(show_spinner=False)
def _load_base_cached(catalog_dir_str: str) -> BaseCatalogoApp:
    return carregar_base_catalogo(Path(catalog_dir_str))


@st.cache_data(show_spinner=False)
def _load_curadoria_cached(
    bloco: str,
    data_out_str: str,
    overrides_str: str,
    _overrides_sig: tuple[bool, int, int],
):
    return carregar_itens_curadoria(
        bloco=bloco,
        data_out_dir=Path(data_out_str),
        caminho_overrides=Path(overrides_str),
    )


def _render_aba_catalogo(base: BaseCatalogoApp) -> None:
    st.subheader("Explorar Catálogo Mestre (SSOT)")
    st.caption(
        f"Versão `{base.versao}` · {len(base.entregas)} entregas canônicas · "
        f"{len(base.familias_por_id)} famílias · 8/8 tipologias do RI (Portaria ICMBio nº 5.592/2025)."
    )

    c1, c2, c3, c4 = st.columns(4)
    tipologia_opt = c1.selectbox(
        "Tipologia RI",
        options=["(Todas)"] + [t.value for t in TipologiaUORG],
    )
    familias_opts = ["(Todas)"] + [
        f"{fid} — {fam['nome']}" for fid, fam in sorted(base.familias_por_id.items())
    ]
    familia_opt = c2.selectbox("Família", options=familias_opts)
    cv_opts = ["(Todos)", "__SEM_CV__ (Sem vínculo CV)"] + base.processos_cv_disponiveis
    cv_opt = c3.selectbox("Processo Cadeia de Valor", options=cv_opts)
    carta_opt = c4.selectbox(
        "Status Carta de Serviços",
        options=["(Todos)"] + [s.value for s in StatusCarta],
    )

    b1, b2 = st.columns([3, 1])
    busca = b1.text_input(
        "Busca rápida (código, nome, descrição, artigo RI ou código legado)",
        placeholder="Ex.: fiscalização, Art. 16, EQ-GR, voluntariado...",
    )
    somente_carta = b2.checkbox("Somente candidatos Carta", value=False)

    tip_val = None if tipologia_opt == "(Todas)" else tipologia_opt
    fam_val = None if familia_opt == "(Todas)" else familia_opt.split(" — ")[0]
    cv_val = (
        None
        if cv_opt == "(Todos)"
        else ("__SEM_CV__" if cv_opt.startswith("__SEM_CV__") else cv_opt)
    )
    carta_val = None if carta_opt == "(Todos)" else carta_opt

    filtradas = filtrar_entregas(
        base,
        tipologia=tip_val,
        familia=fam_val,
        proc_id_cv=cv_val,
        status_carta=carta_val,
        somente_candidatos_carta=somente_carta,
        busca=busca,
    )

    st.markdown(f"**{len(filtradas)} entrega(s) encontrada(s)**")
    tabela = [
        {
            "ID": e["id_entrega"],
            "Família": e["id_familia"],
            "Nome Padronizado": e["nome_padronizado"],
            "Unidade": e["unidade_medida"],
            "Proc. CV": e.get("proc_id_cv") or "—",
            "Tipologias RI": ", ".join(base.aplicabilidades_por_entrega.get(e["id_entrega"], [])),
            "Carta": e.get("status_carta", "nao_aplicavel"),
        }
        for e in filtradas
    ]
    st.dataframe(tabela, width="stretch", hide_index=True)

    if not filtradas:
        return

    st.divider()
    opcoes_detalhe = [f"{e['id_entrega']} — {e['nome_padronizado']}" for e in filtradas]
    selecionada = st.selectbox("Inspecionar detalhes da entrega", options=opcoes_detalhe)
    eid = selecionada.split(" — ")[0]
    ent = base.entregas_por_id[eid]

    if ent.get("candidato_carta_servicos", "").lower() == "true":
        st.warning(
            "Candidato à Carta de Serviços — **candidato não é serviço confirmado**. "
            "Requer validação formal da unidade responsável (SEI 02070.009248/2026-85)."
        )

    d1, d2 = st.columns([2, 1])
    with d1:
        st.markdown(f"### `{eid}` — {ent['nome_padronizado']}")
        st.write(ent.get("descricao", ""))
        st.markdown(
            f"**Unidade de medida:** {ent.get('unidade_medida', '—')} · "
            f"**Natureza:** `{ent.get('natureza', '—')}` · "
            f"**Destinatário:** `{ent.get('destinatario_tipo', '—')}` · "
            f"**Homologação:** `{ent.get('status_homologacao', '—')}`"
        )
        st.markdown(
            f"**Cadeia de Valor (`proc_id_cv`):** `{ent.get('proc_id_cv') or '—'}` · "
            f"**DFT associada:** {ent.get('entrega_dft_associada') or '—'}"
        )
    with d2:
        st.markdown("**Tipologias aplicáveis (RI)**")
        for tip in base.aplicabilidades_por_entrega.get(eid, []):
            st.code(tip, language=None)

    ri_list = base.vinculos_ri_por_entrega.get(eid, [])
    de_para_list = base.de_para_por_entrega.get(eid, [])
    t1, t2 = st.columns(2)
    with t1:
        st.markdown(f"**Vínculos Regimento Interno ({len(ri_list)})**")
        if ri_list:
            st.dataframe(
                [
                    {
                        "Dispositivo RI": r.get("dispositivo_ri", ""),
                        "Tipologia": r.get("tipologia_aplicavel", ""),
                        "Origem": r.get("bloco_origem", ""),
                    }
                    for r in ri_list
                ],
                width="stretch",
                hide_index=True,
            )
        else:
            st.info("Sem vínculos RI registrados para esta entrega.")
    with t2:
        st.markdown(f"**De-Para Legado ({len(de_para_list)})**")
        if de_para_list:
            st.dataframe(
                [
                    {
                        "Bloco": d.get("bloco", ""),
                        "Código Legado": d.get("codigo_legado", ""),
                        "Nome Legado": d.get("nome_legado", ""),
                    }
                    for d in de_para_list
                ],
                width="stretch",
                hide_index=True,
            )
        else:
            st.info("Sem registros de-para para esta entrega.")


def _render_aba_curadoria(paths: ProjectPaths, base: BaseCatalogoApp) -> None:
    st.subheader("Curadoria de Alocações & Evidências (Human-in-the-Loop)")
    st.info(
        "**Aviso metodológico (RNF-02):** os coeficientes de certeza são calculados de forma "
        "determinística pela rubrica 40/25/15/20 e **não representam probabilidades estatísticas**. "
        "Revisões gravadas aqui têm precedência absoluta sobre a IA (ADR-005) e passam por guarda LGPD."
    )

    caminho_overrides = paths.data_overrides / "revisoes_humanas.jsonl"
    sig = _assinatura_arquivo(caminho_overrides)

    f1, f2, f3, f4 = st.columns(4)
    bloco = f1.selectbox("Bloco de alocação", options=["cnpc", "uc"])
    faixa_opt = f2.selectbox(
        "Faixa de certeza", options=["(Todas)"] + [f.value for f in FaixaCerteza]
    )
    classe_opt = f3.selectbox(
        "Classe diagnóstica", options=["(Todas)"] + [c.value for c in ClasseDiagnostico]
    )
    origem_opt = f4.selectbox("Origem da decisão", options=["(Todas)", "ia", "revisao_humana"])

    b1, b2 = st.columns([3, 1])
    busca = b1.text_input(
        "Buscar caso (caso_id, unidade, nome/descrição original, entrega)",
        key="busca_curadoria",
    )
    somente_alertas = b2.checkbox("Somente com alerta de confusão", value=False)

    itens = _load_curadoria_cached(bloco, str(paths.data_out), str(caminho_overrides), sig)
    if not itens:
        st.warning(
            f"Nenhuma alocação encontrada para o bloco `{bloco}` em `data/out/auditoria/`. "
            f"Execute `catalogo run-semantic --bloco {bloco}` primeiro."
        )
        return

    filtrados = filtrar_itens_curadoria(
        itens,
        faixa_certeza=None if faixa_opt == "(Todas)" else faixa_opt,
        classe_diagnostico=None if classe_opt == "(Todas)" else classe_opt,
        origem_decisao=None if origem_opt == "(Todas)" else origem_opt,
        somente_com_alertas=somente_alertas,
        busca=busca,
    )

    st.markdown(f"**{len(filtrados)} de {len(itens)} casos exibidos**")
    st.dataframe(
        [
            {
                "Caso ID": it.caso_id,
                "Ocorr.": it.qtd_ocorrencias,
                "Entrega": it.alocacao.id_entrega_principal or "SEM_CORRESP",
                "Classe": it.alocacao.classe_diagnostico.value,
                "Certeza Ent.": f"{it.alocacao.coef_certeza_entrega:.1%}",
                "Faixa": it.alocacao.faixa_certeza.value,
                "Origem": it.alocacao.origem_decisao,
                "Alertas": "; ".join(it.alertas_confusao),
                "Nome original": it.nome_original[:90],
            }
            for it in filtrados[:300]
        ],
        width="stretch",
        hide_index=True,
    )
    if len(filtrados) > 300:
        st.caption("Exibindo os primeiros 300 casos na tabela. Refine os filtros para localizar casos específicos.")

    if not filtrados:
        return

    st.divider()
    opcoes_caso = [
        f"{it.caso_id} ({it.qtd_ocorrencias} reg.) — {it.nome_original[:70] or it.alocacao.id_entrega_principal or 'sem texto'}"
        for it in filtrados[:300]
    ]
    escolha_caso = st.selectbox("Selecionar caso para inspeção e revisão", options=opcoes_caso)
    cid_sel = escolha_caso.split(" ")[0]
    item_sel = next(it for it in filtrados if it.caso_id == cid_sel)
    aloc = item_sel.alocacao

    col_esq, col_dir = st.columns([3, 2])
    with col_esq:
        st.markdown(f"### Caso `{item_sel.caso_id}` ({item_sel.qtd_ocorrencias} ocorrência(s))")
        if item_sel.unidades_origem:
            st.caption(f"Unidades de origem: {item_sel.unidades_origem}")
        st.markdown(f"**Nome original:** {item_sel.nome_original or '—'}")
        st.markdown(f"**Descrição original:** {item_sel.descricao_original or '—'}")
        st.markdown(f"**Evidências textuais:** {aloc.evidencias_textuais or '—'}")
        st.markdown(f"**Justificativa atual:** {aloc.justificativa}")
        if item_sel.alertas_confusao:
            st.warning(f"Alertas de confusão recorrente: {', '.join(item_sel.alertas_confusao)}")
        if aloc.alternativas_plausiveis:
            st.markdown(f"**Alternativas plausíveis:** {', '.join(aloc.alternativas_plausiveis)}")

    with col_dir:
        st.markdown("**Subescores da Rubrica (40/25/15/20)**")
        sub = aloc.subescores
        st.dataframe(
            [
                {"Dimensão": "Objeto / Resultado (40%)", "Subescore": f"{sub.objeto_resultado:.2f}"},
                {"Dimensão": "Evidência na Descrição (25%)", "Subescore": f"{sub.evidencia_descricao:.2f}"},
                {"Dimensão": "Aplicabilidade / Contexto (15%)", "Subescore": f"{sub.aplicabilidade_contexto:.2f}"},
                {"Dimensão": "Distinção de Alternativas (20%)", "Subescore": f"{sub.distincao_alternativas:.2f}"},
                {"Dimensão": "Penalidade total", "Subescore": f"-{sub.penalidade_total:.2f}"},
            ],
            width="stretch",
            hide_index=True,
        )
        m1, m2, m3 = st.columns(3)
        m1.metric("Família", f"{aloc.coef_certeza_familia:.1%}")
        m2.metric("Entrega", f"{aloc.coef_certeza_entrega:.1%}")
        m3.metric("Diagnóstico", f"{aloc.coef_certeza_diagnostico:.1%}")

    if item_sel.historico_overrides:
        with st.expander(f"Histórico de revisões humanas ({len(item_sel.historico_overrides)})"):
            st.dataframe(
                [
                    {
                        "Override ID": r.override_id,
                        "Campo": r.campo_alterado,
                        "Anterior": r.valor_anterior or "",
                        "Novo": r.valor_novo or "",
                        "Papel": r.papel_revisor,
                        "Justificativa": r.justificativa,
                    }
                    for r in item_sel.historico_overrides
                ],
                width="stretch",
                hide_index=True,
            )

    st.markdown("#### Registrar nova revisão humana (append-only)")
    opcoes_entregas = ["(Sem entrega — SEM_CORRESPONDENCIA)"] + [
        f"{e['id_entrega']} — {e['nome_padronizado']}" for e in sorted(base.entregas, key=lambda x: x["id_entrega"])
    ]
    default_idx = 0
    if aloc.id_entrega_principal:
        for i, opt in enumerate(opcoes_entregas):
            if opt.startswith(f"{aloc.id_entrega_principal} — "):
                default_idx = i
                break

    with st.form(key=f"form_revisao_{item_sel.caso_id}"):
        nova_ent_opt = st.selectbox("Entrega principal no SSOT", options=opcoes_entregas, index=default_idx)
        adicionais_opts = [opt for opt in opcoes_entregas[1:]]
        default_add = [
            opt for opt in adicionais_opts if opt.split(" — ")[0] in aloc.ids_entregas_adicionais
        ]
        novos_add_opts = st.multiselect(
            "Entregas adicionais (somente se entrega composta)",
            options=adicionais_opts,
            default=default_add,
        )
        c_cls, c_pap = st.columns(2)
        classes_list = list(ClasseDiagnostico)
        nova_classe = c_cls.selectbox(
            "Classe diagnóstica",
            options=classes_list,
            index=classes_list.index(aloc.classe_diagnostico),
            format_func=lambda c: c.value,
        )
        papel = c_pap.selectbox(
            "Papel do revisor (sem nome pessoal / LGPD)",
            options=["analista_cgov", "coordenador_cgov", "gestor_unidade"],
        )
        justificativa = st.text_area(
            "Justificativa técnica obrigatória (mín. 5 caracteres; sem CPF, e-mail ou nome de servidor)",
            height=90,
        )
        submitted = st.form_submit_button("Gravar revisão em revisoes_humanas.jsonl")

        if submitted:
            id_princ_sel = (
                None if nova_ent_opt.startswith("(Sem entrega") else nova_ent_opt.split(" — ")[0]
            )
            ids_add_sel = [opt.split(" — ")[0] for opt in novos_add_opts]
            try:
                catalogo_ssot = carregar_catalogo_ssot(paths.data_catalog)
                res_ui = registrar_revisao_caso_ui(
                    bloco=bloco,
                    alocacao_atual=aloc,
                    novo_id_entrega_principal=id_princ_sel,
                    novos_ids_adicionais=ids_add_sel,
                    nova_classe_diagnostico=nova_classe,
                    justificativa=justificativa,
                    papel_revisor=papel,  # type: ignore[arg-type]
                    catalogo=catalogo_ssot,
                    caminho_overrides=caminho_overrides,
                )
                st.success(
                    f"Revisão registrada para `{res_ui.caso_id}`: "
                    f"{res_ui.inseridos} novo(s) override(s), {res_ui.ignorados_duplicados} duplicado(s) ignorado(s)."
                )
                st.cache_data.clear()
            except ValueError as exc:
                st.error(str(exc))


def _render_aba_importar_excel(paths: ProjectPaths) -> None:
    st.subheader("Importar Diff de Planilha Excel Revisada (Ida-e-Volta ADR-005)")
    st.caption(
        "Envie uma planilha `.xlsx` no padrão CGOV com as colunas `revisao_humana_id` e "
        "`revisao_humana_justificativa` preenchidas. A pré-visualização (dry-run) é obrigatória antes de gravar."
    )

    c1, c2 = st.columns(2)
    bloco = c1.selectbox("Bloco de referência", options=["cnpc", "uc"], key="diff_bloco")
    papel = c2.selectbox(
        "Papel do revisor",
        options=["analista_cgov", "coordenador_cgov", "gestor_unidade"],
        key="diff_papel",
    )
    uploaded = st.file_uploader("Selecionar planilha `.xlsx` revisada", type=["xlsx"])
    if uploaded is None:
        return

    arq_jsonl = paths.data_out / "auditoria" / f"alocacoes_{bloco}.jsonl"
    if not arq_jsonl.exists():
        st.error(f"Base de alocações não encontrada: `{arq_jsonl}`.")
        return

    caminho_overrides = paths.data_overrides / "revisoes_humanas.jsonl"
    alocacoes_base = carregar_alocacoes_jsonl(arq_jsonl)
    alocacoes_atuais, _ = aplicar_overrides(alocacoes_base, carregar_overrides(caminho_overrides))
    catalogo = carregar_catalogo_ssot(paths.data_catalog)

    conteudo = uploaded.getvalue()
    try:
        preview = extrair_diff_planilha_cgov(
            io.BytesIO(conteudo),
            bloco=bloco,
            alocacoes_base=alocacoes_atuais,
            catalogo=catalogo,
            papel_revisor=papel,  # type: ignore[arg-type]
        )
    except ValueError as exc:
        st.error(f"Erro ao ler planilha: {exc}")
        return

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Linhas lidas", preview.linhas_lidas)
    m2.metric("Casos alterados", preview.casos_revisados)
    m3.metric("Conflitos", len(preview.conflitos))
    m4.metric("Erros LGPD / Validação", len(preview.erros_lgpd) + len(preview.erros_validacao))

    if preview.erros_lgpd:
        st.error("Gravação BLOQUEADA por violação LGPD:")
        for err in preview.erros_lgpd:
            st.write(f"- {err}")

    if preview.conflitos:
        st.warning("Conflitos detectados (casos bloqueados até resolução na planilha):")
        st.dataframe(
            [
                {
                    "Caso ID": c.caso_id,
                    "Linhas Excel": ", ".join(str(x) for x in c.linhas_excel),
                    "Propostas divergentes": " vs ".join(c.propostas_divergentes),
                }
                for c in preview.conflitos
            ],
            width="stretch",
            hide_index=True,
        )

    if preview.erros_validacao:
        st.warning("Erros de validação / justificativa obrigatória:")
        for err in preview.erros_validacao:
            st.write(f"- {err}")

    if preview.itens_diff:
        st.markdown("**Pré-visualização das alterações prontas para gravação (dry-run):**")
        st.dataframe(
            [
                {
                    "Caso ID": d.caso_id,
                    "Campo": d.campo,
                    "Anterior": d.valor_anterior or "",
                    "Novo": d.valor_novo or "",
                    "Origem": d.origem_deteccao,
                    "Justificativa": d.justificativa,
                }
                for d in preview.itens_diff
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("Nenhuma alteração válida pendente de gravação nesta planilha.")

    pode_gravar = bool(preview.revisoes_prontas) and not preview.bloqueado_por_lgpd
    if st.button(
        "Confirmar e gravar em data/overrides/revisoes_humanas.jsonl",
        disabled=not pode_gravar,
        type="primary",
    ):
        res_apply = importar_diff_planilha_cgov(
            io.BytesIO(conteudo),
            bloco=bloco,
            alocacoes_base=alocacoes_atuais,
            catalogo=catalogo,
            caminho_overrides=caminho_overrides,
            papel_revisor=papel,  # type: ignore[arg-type]
            aplicar=True,
        )
        st.success(
            f"Importação concluída: {res_apply.inseridos} override(s) inserido(s), "
            f"{res_apply.ignorados_duplicados} duplicado(s) ignorado(s)."
        )
        st.cache_data.clear()


def _render_aba_governanca(paths: ProjectPaths, base: BaseCatalogoApp) -> None:
    st.subheader("Painel de Cobertura & Governança")
    caminho_overrides = paths.data_overrides / "revisoes_humanas.jsonl"
    resumo = calcular_resumo_governanca(base, caminho_overrides)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Entregas Mestre (SSOT)", resumo["total_entregas"])
    k2.metric("Tipologias RI cobertas", f"{resumo['tipologias_cobertas']}/8")
    k3.metric("Candidatos Carta (não conf.)", resumo["candidatos_carta"])
    k4.metric("Overrides Humanos (append-only)", resumo["total_overrides"])

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Cobertura por Tipologia Organizacional (Portaria nº 5.592/2025)**")
        st.dataframe(
            [
                {"Tipologia RI": tip, "Entregas aplicáveis": qtd}
                for tip, qtd in resumo["por_tipologia"].items()
            ],
            width="stretch",
            hide_index=True,
        )
    with c2:
        st.markdown("**Cobertura Cadeia de Valor / DFT & Carta de Serviços**")
        st.dataframe(
            [
                {"Indicador": "Entregas com proc_id_cv", "Valor": resumo["com_proc_id_cv"]},
                {"Indicador": "Entregas com DFT associada", "Valor": resumo["com_dft"]},
                {"Indicador": "Total de vínculos RI (M:N)", "Valor": resumo["total_vinculos_ri"]},
                {"Indicador": "Casos distintos com revisão humana", "Valor": resumo["casos_com_override"]},
            ],
            width="stretch",
            hide_index=True,
        )

    st.markdown("**Trilha recente de revisões humanas (`revisoes_humanas.jsonl` — LGPD sanitizado)**")
    recentes = resumo["revisoes_recentes"]
    if recentes:
        st.dataframe(
            [
                {
                    "Data": r.data_revisao.strftime("%Y-%m-%d %H:%M"),
                    "Override ID": r.override_id,
                    "Caso ID": r.caso_id,
                    "Campo": r.campo_alterado,
                    "Novo valor": r.valor_novo or "",
                    "Papel": r.papel_revisor,
                    "Justificativa": r.justificativa,
                }
                for r in recentes
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("Nenhuma revisão humana registrada ainda.")


def main() -> None:
    st.set_page_config(
        page_title="Catálogo Mestre de Entregas — ICMBio (CGOV)",
        layout="wide",
    )
    paths = ProjectPaths.default()
    base = _load_base_cached(str(paths.data_catalog))

    st.title("Catálogo Mestre de Entregas e Serviços — ICMBio (CGOV/CGGE)")
    st.caption(
        "Interface local de consulta e curadoria (ADR-008 / RF-14) · "
        "Zero conexão com PETRVS/SEI · Conformidade LGPD absoluta."
    )

    aba1, aba2, aba3, aba4 = st.tabs(
        [
            "1. Explorar Catálogo (SSOT)",
            "2. Curadoria de Alocações (HITL)",
            "3. Importar Diff Excel",
            "4. Governança & Cobertura",
        ]
    )
    with aba1:
        _render_aba_catalogo(base)
    with aba2:
        _render_aba_curadoria(paths, base)
    with aba3:
        _render_aba_importar_excel(paths)
    with aba4:
        _render_aba_governanca(paths, base)


if __name__ == "__main__":
    main()

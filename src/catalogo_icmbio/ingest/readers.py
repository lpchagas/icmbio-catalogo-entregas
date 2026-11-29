"""Leitores determinísticos dedicados para as 6 planilhas-base da Fase 1."""

from __future__ import annotations

from pathlib import Path

from catalogo_icmbio.ingest.models_raw import (
    PacoteIngestaoFase1,
    RawAlocacaoUC,
    RawCasoCNPC,
    RawCorrespondenciaGR,
    RawEntregaCNPC,
    RawEntregaGR,
    RawEntregaSede,
    RawEntregaUC,
    RawItemEqualizador,
    RawProcessoCV,
)
from catalogo_icmbio.ingest.xlsx_reader import (
    ler_aba_xlsx,
    limpar_sharepoint,
    normalizar_proc_id,
)


def _to_int(val: str | int | float | None, default: int = 0) -> int:
    if val is None or str(val).strip() == "":
        return default
    try:
        return int(float(str(val).strip().replace(",", ".")))
    except ValueError:
        return default


def _to_float_opt(val: str | int | float | None) -> float | None:
    if val is None or str(val).strip() == "":
        return None
    try:
        return float(str(val).strip().replace(",", "."))
    except ValueError:
        return None


def ler_cadeia_valor(path: Path) -> list[RawProcessoCV]:
    """Lê 00_cadeia-valor-icmbio_v2.xlsx limpando lookups do SharePoint."""
    rows = ler_aba_xlsx(path, "cadeia-valor-icmbio", header_row=1)
    saida: list[RawProcessoCV] = []
    for r in rows:
        proc_id = str(r.get("proc_id", "")).strip()
        processo = str(r.get("processo", "")).strip()
        if not proc_id and not processo:
            continue
        saida.append(
            RawProcessoCV(
                linha_excel=int(r["_linha_excel"]),
                proc_id=proc_id,
                proc_id_norm=normalizar_proc_id(proc_id),
                processo=processo,
                proc_tipo=str(r.get("proc_tipo", "")).strip(),
                macro_id=str(r.get("macro_id", "")).strip(),
                macroprocesso=str(r.get("macroprocesso", "")).strip(),
                orientador=limpar_sharepoint(r.get("orientador", "")),
                supervisor=limpar_sharepoint(r.get("supervisor", "")),
                lider=limpar_sharepoint(r.get("lider", "")),
                lider_sigla=limpar_sharepoint(r.get("lider_sigla", "")),
                colaborador=limpar_sharepoint(r.get("colaborador", "")),
                colaborador_sigla=limpar_sharepoint(r.get("colaborador_sigla", "")),
            )
        )
    return saida


def ler_grs_v4(path: Path) -> tuple[list[RawEntregaGR], list[RawCorrespondenciaGR]]:
    """Lê 01_alocacao_entregas_GRs_corrigida_v4.xlsx (Resumo por Entrega + Detalhamento)."""
    resumo_rows = ler_aba_xlsx(path, "Resumo por Entrega", header_row=1)
    entregas: list[RawEntregaGR] = []
    seq = 0
    for r in resumo_rows:
        uorg = str(r.get("UORG", "")).strip()
        entrega = str(r.get("Entrega Padronizada", "")).strip()
        if not uorg or uorg.upper() == "TOTAIS" or not entrega:
            continue
        seq += 1
        sigla_cod = uorg.split()[0].upper()
        entregas.append(
            RawEntregaGR(
                linha_excel=int(r["_linha_excel"]),
                codigo_legado=f"GR-{sigla_cod}-{seq:03d}",
                uorg=uorg,
                macroentrega=str(r.get("Macroentrega Padronizada (Processo)", "")).strip(),
                entrega_padronizada=entrega,
                tipo=str(r.get("tipo", "")).strip(),
                destinatario=str(r.get("destinatario", "")).strip(),
                descricao=str(r.get("Descrição da Entrega Padronizada", "")).strip(),
                referencia_ri=str(
                    r.get("Fundamento Normativo (Portaria ICMBio nº 5.592/2025)", "")
                    or r.get("Fundamento Normativo (Portaria ICMBio nº 5.592/202", "")
                ).strip(),
                cg_responsavel=str(r.get("CG Responsável", "")).strip(),
                macroentrega_sede_ref=str(
                    r.get("Macroentrega de Referência (Sede)", "")
                ).strip(),
                qtd_petrvs=_to_int(r.get("Nº Entregas PETRVS Correspondentes")),
                cobertura=str(r.get("Cobertura", "")).strip(),
                observacao=str(r.get("Observação / Diagnóstico", "")).strip(),
            )
        )

    det_rows = ler_aba_xlsx(
        path, "Detalhamento Correspondências", header_row=2, redigir_texto_livre_lgpd=True
    )
    correspondencias: list[RawCorrespondenciaGR] = []
    for r in det_rows:
        uorg_t1 = str(r.get("UORG (T1)", "")).strip()
        ent_t1 = str(r.get("Entrega Padronizada CGOV (T1)", "")).strip()
        if not uorg_t1 and not ent_t1:
            continue
        correspondencias.append(
            RawCorrespondenciaGR(
                linha_excel=int(r["_linha_excel"]),
                uorg_t1=uorg_t1,
                entrega_padronizada_t1=ent_t1,
                ordem=_to_int(r.get("Nº Ordem")),
                uorg_petrvs=str(r.get("UORG PETRVS (T2)", "")).strip(),
                nome_entrega_petrvs=str(r.get("Nome da Entrega PETRVS (T2)", "")).strip(),
                id_petrvs=str(r.get("ID PETRVS", "")).strip(),
            )
        )
    return entregas, correspondencias


def ler_cnpc_v4(path: Path) -> tuple[list[RawEntregaCNPC], list[RawCasoCNPC]]:
    """Lê 02_alocacao_entregas_CNPC_corrigida_v4.xlsx (Catálogo + Correspondências)."""
    cat_rows = ler_aba_xlsx(path, "Catálogo de Entregas", header_row=1)
    entregas: list[RawEntregaCNPC] = []
    for r in cat_rows:
        id_ent = str(r.get("id_entrega", "")).strip()
        nome = str(r.get("entrega_padronizada", "")).strip()
        if not id_ent and not nome:
            continue
        desc = str(r.get("descricao (rana)", "") or r.get("descricao", "")).strip()
        entregas.append(
            RawEntregaCNPC(
                linha_excel=int(r["_linha_excel"]),
                id_entrega=id_ent,
                familia=str(r.get("familia", "")).strip(),
                entrega_padronizada=nome,
                descricao=desc,
                unidades_previstas=str(r.get("unidades_previstas", "")).strip(),
                referencia_ri=str(r.get("referencia_ri", "")).strip(),
                texto_ri_consolidado=str(r.get("texto_ri_consolidado", "")).strip(),
                qtd_alocacoes=_to_int(r.get("qtd_alocacoes")),
            )
        )

    cor_rows = ler_aba_xlsx(
        path, "Correspondências com PETRVS", header_row=1, redigir_texto_livre_lgpd=True
    )
    casos: list[RawCasoCNPC] = []
    for r in cor_rows:
        cid = str(r.get("cluster_id", "")).strip()
        nome_real = str(r.get("nome_entrega_realizada", "")).strip()
        if not cid and not nome_real:
            continue
        casos.append(
            RawCasoCNPC(
                linha_excel=int(r["_linha_excel"]),
                cluster_id=cid,
                quantidade=_to_int(r.get("quantidade"), default=1),
                unidade_sigla=str(r.get("unidade_sigla", "")).strip(),
                unidade_nome=str(r.get("unidade_nome", "")).strip(),
                nome_entrega_realizada=nome_real,
                descricao_entrega=str(r.get("descricao_entrega", "")).strip(),
                id_entrega_padronizada=str(r.get("id_entrega_padronizada", "")).strip(),
                familia_alocada=str(r.get("familia_alocada", "")).strip(),
                entrega_padronizada=str(r.get("entrega_padronizada", "")).strip(),
                coef_certeza_familia=_to_float_opt(r.get("coef_certeza_familia")),
                coef_certeza_entrega=_to_float_opt(r.get("coef_certeza_entrega")),
                faixa_certeza=str(r.get("faixa_certeza", "")).strip(),
                metodo_alocacao=str(r.get("metodo_alocacao", "")).strip(),
                justificativa_alocacao=str(r.get("justificativa_alocacao", "")).strip(),
                id_alternativa=str(r.get("id_alternativa", "")).strip(),
                entrega_alternativa=str(r.get("entrega_alternativa", "")).strip(),
            )
        )
    return entregas, casos


def ler_uc(path: Path) -> tuple[list[RawEntregaUC], list[RawAlocacaoUC]]:
    """Lê 03_alocacao_entregas_UC_corrigida_v5.xlsx (ou v4) — Catalogo_atualizado + Alocacao."""
    cat_rows = ler_aba_xlsx(path, "Catalogo_atualizado", header_row=1)
    entregas: list[RawEntregaUC] = []
    for r in cat_rows:
        linha = int(r["_linha_excel"])
        id_raw = str(r.get("id_entrega", "")).strip()
        nome = str(r.get("entrega_padronizada", "")).strip()
        if not id_raw and not nome:
            continue
        id_vazio = not bool(id_raw)
        id_final = id_raw if id_raw else f"UC-V5-SEMID-{linha:03d}"
        desc = str(
            r.get("descrição_da_entrega", "") or r.get("descricao_da_entrega", "")
        ).strip()
        entregas.append(
            RawEntregaUC(
                linha_excel=linha,
                id_entrega=id_final,
                id_original_vazio=id_vazio,
                familia=str(r.get("familia", "")).strip(),
                processo=str(r.get("processo", "")).strip(),
                entrega_padronizada=nome,
                tipo=str(r.get("Tipo", "") or r.get("tipo", "")).strip(),
                objetivo_estrategico=str(
                    r.get("Objetivo estratégico 2025–2027", "")
                    or r.get("Objetivo estratégico 2025-2027", "")
                ).strip(),
                descricao=desc,
                aplicabilidade=str(r.get("aplicabilidade", "")).strip(),
                referencia_ri=str(r.get("referencia_ri", "")).strip(),
                unidade_medida=str(r.get("unidade_medida_sugerida", "")).strip(),
                natureza=str(r.get("natureza", "")).strip(),
                observacao_aplicacao=str(r.get("observacao_aplicacao", "")).strip(),
                tipo_item=str(r.get("tipo_item", "")).strip(),
                etapa_catalogo=str(r.get("etapa_catalogo", "")).strip(),
            )
        )

    aloc_rows = ler_aba_xlsx(path, "Alocacao", header_row=1, redigir_texto_livre_lgpd=True)
    alocacoes: list[RawAlocacaoUC] = []
    for r in aloc_rows:
        nome_reg = str(r.get("nome_entrega_registrada", "")).strip()
        linha_orig = _to_int(r.get("linha_origem"))
        if not nome_reg and not linha_orig:
            continue
        alocacoes.append(
            RawAlocacaoUC(
                linha_excel=int(r["_linha_excel"]),
                linha_origem=linha_orig,
                cluster_id=str(r.get("cluster_id", "")).strip(),
                qtd_no_cluster=_to_int(r.get("qtd_no_cluster"), default=1),
                nome_entrega_registrada=nome_reg,
                descricao_entrega=str(r.get("descricao_entrega", "")).strip(),
                status_correspondencia=str(r.get("status_correspondencia", "")).strip(),
                multiplas_entregas=str(r.get("multiplas_entregas", "")).strip(),
                familia_alocada=str(r.get("familia_alocada_ou_sugerida", "")).strip(),
                correcao_usuario=str(r.get("correção", "") or r.get("correcao", "")).strip(),
                id_entrega_padronizada=str(r.get("id_entrega_padronizada", "")).strip(),
                entrega_padronizada=str(r.get("entrega_padronizada", "")).strip(),
                ids_entregas_adicionais=str(r.get("ids_entregas_adicionais", "")).strip(),
                origem_decisao=str(r.get("origem_decisao", "")).strip(),
                diagnostico_revisao=str(r.get("diagnostico_revisao", "")).strip(),
                tipo_item_principal=str(r.get("tipo_item_principal", "")).strip(),
                justificativa_revisao=str(r.get("justificativa_revisao", "")).strip(),
            )
        )
    return entregas, alocacoes


def ler_sede_v4(path: Path) -> list[RawEntregaSede]:
    """Lê 04_catalogo_sede_consolidado_v4.xlsx."""
    rows = ler_aba_xlsx(path, "Catalogo_sede", header_row=1)
    entregas: list[RawEntregaSede] = []
    for r in rows:
        id_ent = str(r.get("id_entrega_padronizada", "")).strip()
        nome = str(r.get("entrega_padronizada", "")).strip()
        if not id_ent and not nome:
            continue
        proc_id = str(r.get("proc_id", "")).strip()
        entregas.append(
            RawEntregaSede(
                linha_excel=int(r["_linha_excel"]),
                id_entrega=id_ent,
                familia=str(r.get("familia", "")).strip(),
                entrega_padronizada=nome,
                origem_fundamentacao=str(r.get("origem_fundamentacao", "")).strip(),
                processo_cv=str(r.get("processo_cv", "")).strip(),
                proc_id=proc_id,
                proc_id_norm=normalizar_proc_id(proc_id),
                lider_sigla_cv=str(r.get("lider_sigla_cv", "")).strip(),
                colaborador_sigla_cv=str(r.get("colaborador_sigla_cv", "")).strip(),
                referencia_ri=str(r.get("referencia_ri", "")).strip(),
                uorg_nome_ri=str(r.get("uorg_nome_ri", "")).strip(),
                entrega_dft_associada=str(r.get("entrega_DFT_associada", "")).strip(),
                uorgs_aplicaveis=str(r.get("uorgs_aplicaveis_identificadas", "")).strip(),
                unidade_medida=str(r.get("unidade_medida_sugerida", "")).strip(),
            )
        )
    return entregas


def ler_equalizador(path: Path) -> list[RawItemEqualizador]:
    """Lê 20260519_Equalizador_DFT-Petrvs_Pedro.xlsx (aba Equalizador)."""
    rows = ler_aba_xlsx(path, "Equalizador", header_row=1)
    itens: list[RawItemEqualizador] = []
    for seq, r in enumerate(rows, start=1):
        uorg = str(r.get("UORG", "")).strip()
        entrega = str(r.get("Entrega Padronizada para GR", "")).strip()
        if not uorg and not entrega:
            continue
        sigla = uorg.split()[0].upper() if uorg else "GR"
        itens.append(
            RawItemEqualizador(
                linha_excel=int(r["_linha_excel"]),
                codigo_legado=f"EQ-{sigla}-{seq:03d}",
                uorg=uorg,
                macroentrega_gr=str(r.get("Macroentrega Padronizada para GR", "")).strip(),
                entrega_gr=entrega,
                macroentrega_sede_ref=str(
                    r.get("Macroentrega de Referência (Sede)", "")
                ).strip(),
                cg=str(r.get("CG", "")).strip(),
            )
        )
    return itens


def resolver_caminhos_fase1(data_raw: Path) -> dict[str, Path]:
    """Resolve os caminhos das 6 planilhas-base, priorizando UC v5 quando disponível."""
    uc_v5 = data_raw / "catalogo_v4" / "03_alocacao_entregas_UC_corrigida_v5.xlsx"
    uc_v4 = data_raw / "catalogo_v4" / "03_alocacao_entregas_UC_corrigida_v4.xlsx"
    uc_path = uc_v5 if uc_v5.exists() else uc_v4
    return {
        "cadeia_valor": data_raw / "catalogo_v4" / "00_cadeia-valor-icmbio_v2.xlsx",
        "grs_v4": data_raw / "catalogo_v4" / "01_alocacao_entregas_GRs_corrigida_v4.xlsx",
        "cnpc_v4": data_raw / "catalogo_v4" / "02_alocacao_entregas_CNPC_corrigida_v4.xlsx",
        "uc": uc_path,
        "sede_v4": data_raw / "catalogo_v4" / "04_catalogo_sede_consolidado_v4.xlsx",
        "equalizador": data_raw / "equalizador" / "20260519_Equalizador_DFT-Petrvs_Pedro.xlsx",
    }


def carregar_fontes_fase1(data_raw: Path) -> PacoteIngestaoFase1:
    """Executa leitura determinística e auditada LGPD das 6 planilhas-base."""
    caminhos = resolver_caminhos_fase1(data_raw)
    cv = ler_cadeia_valor(caminhos["cadeia_valor"])
    gr_ent, gr_cor = ler_grs_v4(caminhos["grs_v4"])
    cnpc_ent, cnpc_casos = ler_cnpc_v4(caminhos["cnpc_v4"])
    uc_ent, uc_aloc = ler_uc(caminhos["uc"])
    sede_ent = ler_sede_v4(caminhos["sede_v4"])
    eq_itens = ler_equalizador(caminhos["equalizador"])

    versao_uc = "v5" if "v5" in caminhos["uc"].name.lower() else "v4"
    return PacoteIngestaoFase1(
        cadeia_valor=cv,
        entregas_gr=gr_ent,
        correspondencias_gr=gr_cor,
        entregas_cnpc=cnpc_ent,
        casos_cnpc=cnpc_casos,
        entregas_uc=uc_ent,
        alocacoes_uc=uc_aloc,
        entregas_sede=sede_ent,
        equalizador=eq_itens,
        versao_uc_utilizada=versao_uc,
    )

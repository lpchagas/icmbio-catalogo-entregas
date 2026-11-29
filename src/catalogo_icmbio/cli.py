"""CLI inicial do projeto Catálogo Mestre de Entregas do ICMBio."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from catalogo_icmbio import __version__
from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.export import (
    carregar_alocacoes_jsonl,
    exportar_pacote_cadeia_valor_dft,
    exportar_planilha_cgov_xlsx,
    exportar_ponte_carta_servicos,
    exportar_visao_pgd_gr,
)
from catalogo_icmbio.ingest import (
    carregar_fontes_fase1,
    construir_ssot_e_cadernos,
    resolver_caminhos_fase1,
    verificar_arquivos_manifesto,
)
from catalogo_icmbio.schemas import TipologiaUORG
from catalogo_icmbio.semantic import (
    CacheSemantico,
    MotorSemantico,
    ProvedorAPIOpcional,
    ProvedorArquivoJSONL,
    ProvedorBaselineLegado,
    carregar_catalogo_ssot,
    exportar_lote_pendente_jsonl,
    extrair_revisoes_humanas_fase2,
    preparar_casos_cnpc,
    preparar_casos_uc,
    salvar_relatorio_execucao,
)


def cmd_info() -> int:
    paths = ProjectPaths.default()
    print(f"icmbio-catalogo-entregas v{__version__}")
    print(f"Repositório : {paths.repo_root} (existe={paths.repo_root.exists()})")
    print(f"Legado      : {paths.legacy_root} (existe={paths.legacy_root.exists()})")
    print(f"SEI Catálogo: {paths.sei_catalogo_dir} (existe={paths.sei_catalogo_dir.exists()})")
    print(f"SEI Carta   : {paths.sei_carta_dir} (existe={paths.sei_carta_dir.exists()})")
    print(f"SEI Cadeia  : {paths.sei_cadeia_valor_dir} (existe={paths.sei_cadeia_valor_dir.exists()})")
    print(f"Tipologias RI ({len(TipologiaUORG)}): {', '.join(t.value for t in TipologiaUORG)}")
    return 0


def cmd_ingest_check() -> int:
    paths = ProjectPaths.default()
    caminhos = resolver_caminhos_fase1(paths.data_raw)
    manifesto = paths.data_raw / "MANIFESTO_SHA256.json"
    verificacoes = verificar_arquivos_manifesto(list(caminhos.values()), manifesto)
    falhas = 0
    print("=== Verificação SHA-256 dos insumos Fase 1 ===")
    for v in verificacoes:
        marca = "OK" if v.integro else "FAIL"
        if not v.integro:
            falhas += 1
        print(f"  [{marca}] {v.caminho.name}: {v.observacao}")
    if falhas:
        return 1
    pacote = carregar_fontes_fase1(paths.data_raw)
    print("\n=== Volumetria Lida (LGPD validado) ===")
    print(f"  Cadeia de Valor : {len(pacote.cadeia_valor)} processos")
    print(f"  GRs v4          : {len(pacote.entregas_gr)} entregas | {len(pacote.correspondencias_gr)} corresp.")
    print(f"  CNPC v4         : {len(pacote.entregas_cnpc)} entregas | {len(pacote.casos_cnpc)} casos")
    print(f"  UC ({pacote.versao_uc_utilizada})         : {len(pacote.entregas_uc)} entregas | {len(pacote.alocacoes_uc)} registros")
    print(f"  Sede v4         : {len(pacote.entregas_sede)} entregas")
    print(f"  Equalizador     : {len(pacote.equalizador)} itens")
    return 0


def cmd_build_ssot() -> int:
    paths = ProjectPaths.default()
    pacote = carregar_fontes_fase1(paths.data_raw)
    res = construir_ssot_e_cadernos(pacote, paths.data_catalog, paths.data_out)
    print("=== SSOT v1.0-rc1 e Cadernos D1–D4 Gerados ===")
    print(f"  Famílias canônicas        : {res.total_familias}")
    print(f"  Entregas Mestre únicas    : {res.total_entregas_mestre}")
    print(f"  Linhas legadas mapeadas   : {res.total_linhas_legadas_mapeadas}")
    print(f"  Deduplicações exatas      : {res.total_deduplicacoes_entre_blocos}")
    print(f"  Aplicabilidades M:N       : {res.total_aplicabilidades}")
    print(f"  Vínculos RI M:N           : {res.total_vinculos_ri}")
    print(f"  Tipologias RI cobertas    : {len(res.tipologias_cobertas)}/8")
    for arq in res.arquivos_gerados:
        print(f"  -> {arq}")
    return 0


def _preparar_bloco(bloco: str, paths: ProjectPaths):
    pacote = carregar_fontes_fase1(paths.data_raw)
    if bloco == "cnpc":
        total, casos = preparar_casos_cnpc(pacote)
        return pacote, total, casos, TipologiaUORG.CNPC_BASES
    if bloco == "uc":
        total, casos = preparar_casos_uc(pacote)
        return pacote, total, casos, TipologiaUORG.UC_NGI_BASES
    raise ValueError(f"Bloco não suportado: {bloco}")


def cmd_extract_overrides() -> int:
    paths = ProjectPaths.default()
    pacote = carregar_fontes_fase1(paths.data_raw)
    catalogo = carregar_catalogo_ssot(paths.data_catalog)
    destino = paths.data_overrides / "revisoes_humanas.jsonl"
    res = extrair_revisoes_humanas_fase2(pacote, catalogo, destino)
    print("=== Extração de Overrides Humanos (ADR-005 + D1) ===")
    print(f"  Arquivo append-only       : {res.caminho_jsonl}")
    print(f"  CNPC D1 (Voluntariado)    : {res.cnpc_d1_voluntariado_casos} casos -> ENT-SOC-004")
    print(f"  CNPC D1 (Sem corresp.)    : {res.cnpc_d1_sem_corresp_casos} casos")
    print(f"  CNPC v4 (Revisão mérito)  : {res.cnpc_revisao_merito_casos} casos")
    print(f"  UC v5 (Revisão usuário)   : {res.uc_revisao_usuario_casos} casos")
    print(f"  Registros gerados         : {res.total_revisoes_geradas}")
    print(f"  Inseridos / Duplicados    : {res.inseridos} / {res.ignorados_duplicados}")
    return 0


def cmd_export_batch(bloco: str, saida: str | None) -> int:
    paths = ProjectPaths.default()
    _, total_linhas, casos, tipologia = _preparar_bloco(bloco, paths)
    catalogo = carregar_catalogo_ssot(paths.data_catalog)
    cache = CacheSemantico(paths.data_out / "cache" / "semantic_cache.jsonl")
    arq_saida = (
        Path(saida)
        if saida
        else paths.data_out / "lotes" / f"lote_pendente_{bloco}.jsonl"
    )
    exportados, hits = exportar_lote_pendente_jsonl(
        casos,
        bloco=bloco,  # type: ignore[arg-type]
        tipologia=tipologia,
        versao_catalogo=catalogo.versao,
        caminho_saida=arq_saida,
        cache=cache,
    )
    print(f"=== Exportação de Lote Semântico ({bloco.upper()}) ===")
    print(f"  Linhas fonte / Casos      : {total_linhas} / {len(casos)}")
    print(f"  Cache HITs (RNF-10)       : {hits}")
    print(f"  Exportados (cache MISS)   : {exportados}")
    print(f"  Arquivo JSONL             : {arq_saida}")
    return 0


def cmd_run_semantic(bloco: str, modo: str, lote_respostas: str | None) -> int:
    paths = ProjectPaths.default()
    pacote, total_linhas, casos, tipologia = _preparar_bloco(bloco, paths)
    catalogo = carregar_catalogo_ssot(paths.data_catalog)
    cache = CacheSemantico(paths.data_out / "cache" / "semantic_cache.jsonl")

    if modo == "baseline":
        provedor = ProvedorBaselineLegado(pacote, casos, bloco)
    elif modo == "jsonl":
        if not lote_respostas:
            raise ValueError("Modo 'jsonl' exige --lote-respostas <caminho.jsonl>")
        provedor = ProvedorArquivoJSONL(Path(lote_respostas))
    elif modo == "api":
        provedor = ProvedorAPIOpcional()
    else:
        raise ValueError(f"Modo inválido: {modo}")

    motor = MotorSemantico(catalogo, cache=cache)
    relatorio = motor.executar(
        bloco=bloco,  # type: ignore[arg-type]
        tipologia=tipologia,
        total_linhas_fonte=total_linhas,
        casos=casos,
        provedor=provedor,
        caminho_overrides=paths.data_overrides / "revisoes_humanas.jsonl",
    )
    arq_jsonl, arq_md = salvar_relatorio_execucao(relatorio, paths.data_out / "auditoria")
    m = relatorio.metricas
    print(f"=== Execução Semântica + Overrides ({bloco.upper()}) ===")
    print(f"  Reconciliação 1:1         : {'APROVADA' if relatorio.reconciliacao_aprovada else 'FALHA'}")
    print(f"  Linhas fonte / Casos      : {relatorio.total_linhas_fonte} / {relatorio.total_casos_consolidados}")
    print(f"  Cache HITs / MISSes       : {relatorio.cache_hits} / {relatorio.cache_misses}")
    print(f"  Overrides aplicados       : {relatorio.overrides_aplicados}")
    print(f"  Cobertura (registros)     : {m['registros_alocados']}/{m['total_registros']} ({m['cobertura_registros_pct']}%)")
    print(f"  Média pond. entrega       : {m['media_ponderada_entrega']}")
    print(f"  Alertas de confusão       : {relatorio.casos_com_alerta_confusao}")
    print(f"  Violações LGPD            : {len(relatorio.violacoes_lgpd)}")
    print(f"  Alocações JSONL           : {arq_jsonl}")
    print(f"  Relatório Markdown        : {arq_md}")
    return 0 if relatorio.reconciliacao_aprovada else 1


def _localizar_cps_2024(data_raw: Path) -> Path | None:
    candidato = (
        data_raw
        / "carta_servicos"
        / "Fontes_de_Dados_CPS"
        / "ICMBio_Carta de Serviços_CPS"
        / "20240822_CPS - Dados BI_080221_v3.xlsx"
    )
    return candidato if candidato.exists() else None


def cmd_export_cgov_xlsx(bloco: str, paths: ProjectPaths | None = None) -> int:
    paths = paths or ProjectPaths.default()
    _, total_linhas, casos, tipologia = _preparar_bloco(bloco, paths)
    catalogo = carregar_catalogo_ssot(paths.data_catalog)
    arq_jsonl = paths.data_out / "auditoria" / f"alocacoes_{bloco}.jsonl"
    if not arq_jsonl.exists():
        raise FileNotFoundError(
            f"Arquivo de alocações não encontrado: {arq_jsonl}. Execute 'catalogo run-semantic --bloco {bloco}' primeiro."
        )
    alocacoes = carregar_alocacoes_jsonl(arq_jsonl)
    destino = paths.data_out / "export" / "cgov" / f"alocacao_{bloco}_padrao_cgov.xlsx"
    res = exportar_planilha_cgov_xlsx(
        bloco=bloco,
        tipologia=tipologia,
        casos=casos,
        alocacoes=alocacoes,
        catalogo=catalogo,
        destino_xlsx=destino,
        total_linhas_fonte=total_linhas,
    )
    print(f"=== Exportação Planilha CGOV 8 Abas ({bloco.upper()}) ===")
    print(f"  Arquivo .xlsx             : {res.caminho_xlsx}")
    print(f"  Registros / Casos únicos  : {res.total_registros} / {res.total_casos_unicos}")
    print(f"  Abas / Fórmulas válidas   : {len(res.validacao.abas_encontradas)} / {res.validacao.total_formulas}")
    print(f"  LGPD / Validação          : {'APROVADA' if res.validacao.aprovado else 'FALHA'}")
    return 0 if res.validacao.aprovado else 1


def cmd_export_pgd_gr(tipologia_str: str | None = None, paths: ProjectPaths | None = None) -> int:
    paths = paths or ProjectPaths.default()
    tipologia = TipologiaUORG(tipologia_str) if tipologia_str else None
    res = exportar_visao_pgd_gr(
        paths.data_catalog,
        paths.data_out / "export" / "pgd_gr",
        tipologia=tipologia,
    )
    print("=== Exportação Visão PGD / Gerências Regionais (ADR-006 / D4) ===")
    print(f"  Tipologias                : {', '.join(res.tipologias_exportadas)}")
    print(f"  Entregas regionais únicas : {res.total_entregas_regionais}")
    if tipologia is None:
        print(f"  SAT-GR atual / propostas  : {res.total_sat_atual} / {res.total_propostas_ampliacao_sat}")
        print(f"  De-Para Equalizador/GR    : {res.total_de_para_equalizador}")
    print(f"  Planilha .xlsx            : {res.caminho_xlsx} ({res.validacao.total_formulas} fórmulas)")
    print(f"  Resumo .md                : {res.caminho_md}")
    return 0 if res.validacao.aprovado else 1


def cmd_export_carta_servicos(paths: ProjectPaths | None = None) -> int:
    paths = paths or ProjectPaths.default()
    res = exportar_ponte_carta_servicos(
        paths.data_catalog,
        paths.data_out / "export" / "carta_servicos",
        caminho_cps_2024=_localizar_cps_2024(paths.data_raw),
    )
    print("=== Exportação Ponte Carta de Serviços (ADR-007 / D8) ===")
    print(f"  Candidatos (não confirm.) : {res.total_candidatos}")
    print(f"  Triagem externo_orgao     : {res.total_externo_orgao}")
    print(f"  Base CPS 2024 sanitizada  : {res.total_registros_cps_2024}")
    print(f"  Planilha .xlsx            : {res.caminho_xlsx} ({res.validacao.total_formulas} fórmulas)")
    print(f"  CSVs (|)                  : {res.caminho_csv_candidatos.name}, {res.caminho_csv_fichas.name}")
    print(f"  Caderno SEI .md           : {res.caminho_md_sei}")
    return 0 if res.validacao.aprovado else 1


def cmd_export_cv_dft(paths: ProjectPaths | None = None) -> int:
    paths = paths or ProjectPaths.default()
    pacote = carregar_fontes_fase1(paths.data_raw)
    res = exportar_pacote_cadeia_valor_dft(
        paths.data_catalog,
        pacote.cadeia_valor,
        paths.data_out / "export" / "cv_dft",
    )
    print("=== Exportação Pacote Cadeia de Valor / DFT (RF-12) ===")
    print(f"  Entregas SSOT             : {res.total_entregas}")
    print(f"  Com proc_id_cv / com DFT  : {res.total_com_cv} / {res.total_com_dft}")
    print(f"  Processos CV cobertos     : {res.processos_cv_cobertos}/{res.total_processos_cv}")
    print(f"  Planilha .xlsx            : {res.caminho_xlsx} ({res.validacao.total_formulas} fórmulas)")
    print(f"  CSV / Resumo .md          : {res.caminho_csv.name}, {res.caminho_md.name}")
    return 0 if res.validacao.aprovado else 1


def cmd_export_all() -> int:
    paths = ProjectPaths.default()
    rc = 0
    for bloco in ("cnpc", "uc"):
        if (paths.data_out / "auditoria" / f"alocacoes_{bloco}.jsonl").exists():
            rc |= cmd_export_cgov_xlsx(bloco, paths)
    rc |= cmd_export_pgd_gr(None, paths)
    rc |= cmd_export_carta_servicos(paths)
    rc |= cmd_export_cv_dft(paths)
    return rc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="catalogo",
        description="CLI do Catálogo Mestre de Entregas e Serviços do ICMBio (CGOV/CGGE)",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="Exibe versão, caminhos canônicos e tipologias do RI")
    sub.add_parser("ingest-check", help="Valida SHA-256, LGPD e volumetria das 6 fontes-base")
    sub.add_parser("build-ssot", help="Gera SSOT v1.0-rc1 em data/catalog/ e cadernos D1–D4")
    sub.add_parser(
        "extract-overrides",
        help="Extrai revisões humanas (CNPC v4 + D1 + UC v5) para data/overrides/revisoes_humanas.jsonl",
    )

    p_exp = sub.add_parser(
        "export-batch",
        help="Exporta lote JSONL de casos pendentes (cache MISS) para classificação assistida",
    )
    p_exp.add_argument("--bloco", choices=["cnpc", "uc"], required=True)
    p_exp.add_argument("--saida", default=None, help="Caminho opcional do arquivo JSONL de saída")

    p_run = sub.add_parser(
        "run-semantic",
        help="Executa motor semântico, rubrica 40/25/15/20, overrides humanos e auditoria 1:1",
    )
    p_run.add_argument("--bloco", choices=["cnpc", "uc"], required=True)
    p_run.add_argument("--modo", choices=["baseline", "jsonl", "api"], default="baseline")
    p_run.add_argument("--lote-respostas", default=None, help="Arquivo JSONL de respostas (modo jsonl)")

    p_export = sub.add_parser(
        "export",
        help="Gera produtos institucionais da Fase 3 (RF-11 e RF-12)",
    )
    exp_sub = p_export.add_subparsers(dest="export_target", required=True)
    p_cgov = exp_sub.add_parser("cgov-xlsx", help="Planilha .xlsx padrão CGOV (8 abas + fórmulas)")
    p_cgov.add_argument("--bloco", choices=["cnpc", "uc"], required=True)

    p_pgd = exp_sub.add_parser("pgd-gr", help="Visão PGD / Gerências Regionais (ADR-006 / D4)")
    p_pgd.add_argument(
        "--tipologia",
        choices=[t.value for t in TipologiaUORG],
        default=None,
        help="Opcional: filtra uma única tipologia das 8 do RI em vez do pacote regional completo",
    )

    exp_sub.add_parser("carta-servicos", help="Ponte Carta de Serviços (ADR-007 / D8)")
    exp_sub.add_parser("cv-dft", help="Pacote Cadeia de Valor / DFT (RF-12)")
    exp_sub.add_parser("all", help="Executa todos os exportadores institucionais da Fase 3")

    args = parser.parse_args(argv)
    if args.command == "info":
        return cmd_info()
    if args.command == "ingest-check":
        return cmd_ingest_check()
    if args.command == "build-ssot":
        return cmd_build_ssot()
    if args.command == "extract-overrides":
        return cmd_extract_overrides()
    if args.command == "export-batch":
        return cmd_export_batch(args.bloco, args.saida)
    if args.command == "run-semantic":
        return cmd_run_semantic(args.bloco, args.modo, args.lote_respostas)
    if args.command == "export":
        if args.export_target == "cgov-xlsx":
            return cmd_export_cgov_xlsx(args.bloco)
        if args.export_target == "pgd-gr":
            return cmd_export_pgd_gr(args.tipologia)
        if args.export_target == "carta-servicos":
            return cmd_export_carta_servicos()
        if args.export_target == "cv-dft":
            return cmd_export_cv_dft()
        if args.export_target == "all":
            return cmd_export_all()
    return 1


if __name__ == "__main__":
    sys.exit(main())

"""CLI inicial do projeto Catálogo Mestre de Entregas do ICMBio."""

from __future__ import annotations

import argparse
import sys

from catalogo_icmbio import __version__
from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.ingest import (
    carregar_fontes_fase1,
    construir_ssot_e_cadernos,
    resolver_caminhos_fase1,
    verificar_arquivos_manifesto,
)
from catalogo_icmbio.schemas import TipologiaUORG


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="catalogo",
        description="CLI do Catálogo Mestre de Entregas e Serviços do ICMBio (CGOV/CGGE)",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="Exibe versão, caminhos canônicos e tipologias do RI")
    sub.add_parser("ingest-check", help="Valida SHA-256, LGPD e volumetria das 6 fontes-base")
    sub.add_parser("build-ssot", help="Gera SSOT v1.0-rc1 em data/catalog/ e cadernos D1–D4")
    args = parser.parse_args(argv)
    if args.command == "info":
        return cmd_info()
    if args.command == "ingest-check":
        return cmd_ingest_check()
    if args.command == "build-ssot":
        return cmd_build_ssot()
    return 1


if __name__ == "__main__":
    sys.exit(main())

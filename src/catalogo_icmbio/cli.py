"""CLI inicial do projeto Catálogo Mestre de Entregas do ICMBio."""

from __future__ import annotations

import argparse
import sys

from catalogo_icmbio import __version__
from catalogo_icmbio.config import ProjectPaths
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="catalogo",
        description="CLI do Catálogo Mestre de Entregas e Serviços do ICMBio (CGOV/CGGE)",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="Exibe versão, caminhos canônicos e tipologias do RI")
    args = parser.parse_args(argv)
    if args.command == "info":
        return cmd_info()
    return 1


if __name__ == "__main__":
    sys.exit(main())

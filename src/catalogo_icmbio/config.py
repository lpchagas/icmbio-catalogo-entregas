"""Configuração de caminhos canônicos do projeto (ADR-001)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProjectPaths:
    repo_root: Path
    data_catalog: Path
    data_overrides: Path
    data_raw: Path
    data_out: Path
    legacy_root: Path
    sei_catalogo_dir: Path
    sei_carta_dir: Path
    sei_cadeia_valor_dir: Path

    @classmethod
    def default(cls) -> "ProjectPaths":
        repo_root = Path(
            os.getenv("ICMBIO_CATALOGO_ROOT", r"C:\Projetos\icmbio-catalogo-entregas")
        )
        cgov_root = Path(
            os.getenv(
                "ICMBIO_CGOV_ROOT",
                r"C:\Users\leand\My Drive\10_Institucional\CGOV",
            )
        )
        legacy_root = Path(
            os.getenv(
                "ICMBIO_LEGACY_ROOT",
                str(
                    cgov_root
                    / "99_arquivo"
                    / "2026-11-29_legado-cgov-catalogo-entregas-icmbio"
                ),
            )
        )
        return cls(
            repo_root=repo_root,
            data_catalog=repo_root / "data" / "catalog",
            data_overrides=repo_root / "data" / "overrides",
            data_raw=repo_root / "data" / "raw",
            data_out=repo_root / "data" / "out",
            legacy_root=legacy_root,
            sei_catalogo_dir=cgov_root
            / "01_processos"
            / "SEI_02070.012071_2026-02_catalogo-produtos-servicos",
            sei_carta_dir=cgov_root
            / "01_processos"
            / "SEI_02070.009248_2026-85_carta-servicos-icmbio",
            sei_cadeia_valor_dir=cgov_root
            / "01_processos"
            / "SEI_02070.005259_2024-24_cadeia-valor",
        )

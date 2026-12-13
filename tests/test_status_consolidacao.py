"""Enquanto não há homologação pela CGGE, o catálogo se declara consolidado pela CGOV."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

import openpyxl

from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.export import exportar_visao_pgd_gr
from catalogo_icmbio.ingest import carregar_fontes_fase1, construir_ssot_e_cadernos


def _status(csv_entregas: Path) -> set[str]:
    with csv_entregas.open(encoding="utf-8-sig", newline="") as fh:
        return {r["status_homologacao"] for r in csv.DictReader(fh)}


class TestStatusConsolidadaCGOV(unittest.TestCase):
    def test_catalogo_versionado_nao_se_declara_homologado(self) -> None:
        paths = ProjectPaths.default()
        self.assertEqual(_status(paths.data_catalog / "entregas.csv"), {"consolidada_cgov"})

    def test_build_ssot_gera_consolidada_cgov(self) -> None:
        paths = ProjectPaths.default()
        if not paths.data_raw.joinpath("catalogo_v4").exists():
            self.skipTest("fontes brutas ausentes em data/raw")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            construir_ssot_e_cadernos(
                carregar_fontes_fase1(paths.data_raw), out / "catalog", out / "out"
            )
            self.assertEqual(_status(out / "catalog" / "entregas.csv"), {"consolidada_cgov"})

    def test_visao_pgd_nao_exibe_homologada(self) -> None:
        paths = ProjectPaths.default()
        with tempfile.TemporaryDirectory() as tmp:
            res = exportar_visao_pgd_gr(paths.data_catalog, Path(tmp))
            wb = openpyxl.load_workbook(res.caminho_xlsx, read_only=True)
            celulas = {c for ws in wb for r in ws.iter_rows(values_only=True) for c in r}
            wb.close()
            self.assertNotIn("homologada", celulas)
            self.assertIn("consolidada_cgov", celulas)


if __name__ == "__main__":
    unittest.main()

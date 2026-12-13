"""Rótulo de versão: toda saída usa catalogo_icmbio.__version__ (fonte única)."""

from __future__ import annotations

import csv
import tempfile
import tomllib
import unittest
from pathlib import Path

import openpyxl

from catalogo_icmbio import __version__
from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.export import (
    exportar_pacote_cadeia_valor_dft,
    exportar_ponte_carta_servicos,
    exportar_visao_pgd_gr,
)
from catalogo_icmbio.ingest import carregar_fontes_fase1, construir_ssot_e_cadernos
from catalogo_icmbio.publish import planejar_publicacao_sei
from catalogo_icmbio.schemas import models

ROTULO = f"v{__version__}"


def _texto_das_saidas(pasta: Path) -> dict[str, str]:
    """Nome + conteúdo textual de cada arquivo gerado (inclui células de .xlsx)."""
    saidas: dict[str, str] = {}
    for arq in sorted(p for p in pasta.rglob("*") if p.is_file()):
        if arq.suffix == ".xlsx":
            wb = openpyxl.load_workbook(arq, read_only=True)
            texto = "\n".join(
                str(c) for ws in wb for linha in ws.iter_rows(values_only=True) for c in linha if c
            )
            wb.close()
        else:
            texto = arq.read_text(encoding="utf-8-sig", errors="replace")
        saidas[arq.name] = f"{arq.name}\n{texto}"
    return saidas


class TestVersaoUnica(unittest.TestCase):
    def assert_sem_rc(self, saidas: dict[str, str]) -> None:
        self.assertTrue(saidas)
        com_rc = [n for n, t in saidas.items() if "rc1" in t.lower()]
        self.assertEqual(com_rc, [], "saídas ainda rotuladas como rc1")

    def test_exportadores_rotulam_com_a_versao_vigente(self) -> None:
        paths = ProjectPaths.default()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            exportar_visao_pgd_gr(paths.data_catalog, out / "pgd_gr")
            exportar_ponte_carta_servicos(paths.data_catalog, out / "carta")
            exportar_pacote_cadeia_valor_dft(paths.data_catalog, [], out / "cv_dft")
            saidas = _texto_das_saidas(out)
            self.assert_sem_rc(saidas)
            self.assertIn(f"visao_pgd_grs_{ROTULO}.xlsx", saidas)

    def test_build_ssot_rotula_com_a_versao_vigente(self) -> None:
        paths = ProjectPaths.default()
        if not paths.data_raw.joinpath("catalogo_v4").exists():
            self.skipTest("fontes brutas ausentes em data/raw")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            construir_ssot_e_cadernos(carregar_fontes_fase1(paths.data_raw), out / "catalog", out / "out")
            saidas = _texto_das_saidas(out / "out")
            self.assert_sem_rc(saidas)
            self.assertIn(f"00_diagnostico_unificacao_{ROTULO}.md", saidas)
            with (out / "catalog" / "entregas.csv").open(encoding="utf-8-sig", newline="") as fh:
                self.assertEqual({r["versao"] for r in csv.DictReader(fh)}, {__version__})

    def test_publicacao_sei_usa_a_versao_vigente_por_padrao(self) -> None:
        plano = planejar_publicacao_sei(ProjectPaths.default(), validar_conteudo=False)
        self.assertEqual(plano.versao, ROTULO)
        caminhos = [f"{i.origem} {i.destino}" for i in plano.itens]
        self.assertEqual([c for c in caminhos if "rc1" in c.lower()], [])

    def test_schema_usa_a_versao_vigente(self) -> None:
        self.assertEqual(models.EntregaMestre.model_fields["versao"].default, __version__)

    def test_pacote_le_a_versao_do_modulo(self) -> None:
        raiz = ProjectPaths.default().repo_root
        dados = tomllib.loads((raiz / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertNotIn("version", dados["project"])
        self.assertEqual(
            dados["tool"]["setuptools"]["dynamic"]["version"], {"attr": "catalogo_icmbio.__version__"}
        )


if __name__ == "__main__":
    unittest.main()

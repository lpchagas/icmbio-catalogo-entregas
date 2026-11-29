"""Testes unitários da publicação controlada para pastas SEI (ADR-001)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import openpyxl

from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.publish import executar_publicacao_sei, planejar_publicacao_sei


def _criar_paths_sinteticos(base: Path) -> ProjectPaths:
    repo = base / "repo"
    cgov = base / "cgov"
    return ProjectPaths(
        repo_root=repo,
        data_catalog=repo / "data" / "catalog",
        data_overrides=repo / "data" / "overrides",
        data_raw=repo / "data" / "raw",
        data_out=repo / "data" / "out",
        legacy_root=cgov / "99_arquivo" / "legado",
        sei_catalogo_dir=cgov / "01_processos" / "SEI_02070.012071_2026-02_catalogo-produtos-servicos",
        sei_carta_dir=cgov / "01_processos" / "SEI_02070.009248_2026-85_carta-servicos-icmbio",
        sei_cadeia_valor_dir=cgov / "01_processos" / "SEI_02070.005259_2024-24_cadeia-valor",
    )


def _popular_artefatos_validos(paths: ProjectPaths) -> None:
    plano = planejar_publicacao_sei(paths, versao="v1.0-rc1", validar_conteudo=False)
    for it in plano.itens:
        it.origem.parent.mkdir(parents=True, exist_ok=True)
        if it.origem.suffix.lower() == ".xlsx":
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Resumo"
            ws.append(["Indicador", "Valor"])
            ws.append(["Total", 10])
            ws.append(["Soma", "=SUM(B2:B2)"])
            wb.save(it.origem)
            wb.close()
        else:
            it.origem.write_text(f"# Artefato validado: {it.origem.name}\nSem dados pessoais.\n", encoding="utf-8")


class TestPublishSEI(unittest.TestCase):
    def test_dry_run_nao_copia_e_apply_copia_com_sha256_e_idempotencia(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = _criar_paths_sinteticos(Path(tmp))
            _popular_artefatos_validos(paths)

            # Dry-run não cria pastas de destino
            dry = executar_publicacao_sei(paths, versao="v1.0-rc1", aplicar=False)
            self.assertFalse(dry.aplicado)
            self.assertEqual(len(dry.itens), 18)
            self.assertTrue(dry.pronto_para_aplicar)
            self.assertFalse((paths.sei_catalogo_dir / "produtos").exists())
            self.assertFalse((paths.sei_carta_dir / "trabalho").exists())

            # Apply copia todos com integridade SHA-256
            res1 = executar_publicacao_sei(paths, versao="v1.0-rc1", aplicar=True)
            self.assertTrue(res1.aplicado)
            self.assertEqual(res1.copiados, 18)
            self.assertEqual(res1.ignorados_identicos, 0)
            self.assertIsNotNone(res1.caminho_manifesto)
            assert res1.caminho_manifesto is not None
            manifesto = json.loads(res1.caminho_manifesto.read_text(encoding="utf-8"))
            self.assertEqual(manifesto["copiados"], 18)

            # Reexecutar apply é idempotente (ignora todos os idênticos)
            res2 = executar_publicacao_sei(paths, versao="v1.0-rc1", aplicar=True)
            self.assertEqual(res2.copiados, 0)
            self.assertEqual(res2.ignorados_identicos, 18)

            # Se destino divergir, bloqueia sem --overwrite
            alvo = res1.itens[0].destino
            alvo.write_bytes(b"conteudo-alterado-no-destino")
            res3 = executar_publicacao_sei(paths, versao="v1.0-rc1", aplicar=True, sobrescrever=False)
            self.assertEqual(res3.bloqueados_conflito, 1)
            self.assertEqual(alvo.read_bytes(), b"conteudo-alterado-no-destino")

    def test_bloqueio_lgpd_impede_publicacao(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = _criar_paths_sinteticos(Path(tmp))
            _popular_artefatos_validos(paths)
            # Injetar CPF em um arquivo .md
            md_alvo = paths.data_out / "export" / "pgd_gr" / "resumo_visao_pgd_grs.md"
            md_alvo.write_text("Servidor CPF 123.456.789-00", encoding="utf-8")

            plano = planejar_publicacao_sei(paths, versao="v1.0-rc1")
            self.assertTrue(plano.bloqueado_por_lgpd)
            with self.assertRaises(ValueError):
                executar_publicacao_sei(paths, versao="v1.0-rc1", aplicar=True)
            self.assertFalse((paths.sei_catalogo_dir / "produtos").exists())


if __name__ == "__main__":
    unittest.main()

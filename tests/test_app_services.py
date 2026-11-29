"""Testes dos serviços do app local Streamlit (consulta < 2s, filtros e registro HITL/LGPD)."""

from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

from catalogo_icmbio.app import (
    calcular_resumo_governanca,
    carregar_base_catalogo,
    carregar_itens_curadoria,
    filtrar_entregas,
    filtrar_itens_curadoria,
    registrar_revisao_caso_ui,
)
from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.overrides import carregar_overrides
from catalogo_icmbio.schemas import ClasseDiagnostico, TipologiaUORG
from catalogo_icmbio.semantic.batch import carregar_catalogo_ssot


class TestAppServices(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.paths = ProjectPaths.default()
        cls.base = carregar_base_catalogo(cls.paths.data_catalog)
        cls.catalogo_ssot = carregar_catalogo_ssot(cls.paths.data_catalog)

    def test_consulta_rapida_abaixo_2_segundos_e_8_tipologias(self) -> None:
        t0 = time.perf_counter()
        base_fresca = carregar_base_catalogo(self.paths.data_catalog)
        for tip in TipologiaUORG:
            filtradas = filtrar_entregas(base_fresca, tipologia=tip.value)
            self.assertGreater(len(filtradas), 0, f"Tipologia sem entregas: {tip.value}")
        filtradas_carta = filtrar_entregas(base_fresca, somente_candidatos_carta=True)
        self.assertGreater(len(filtradas_carta), 0)
        filtradas_busca = filtrar_entregas(base_fresca, busca="voluntariado")
        self.assertGreater(len(filtradas_busca), 0)
        duracao = time.perf_counter() - t0
        self.assertLess(duracao, 2.0, f"Consulta excedeu 2s: {duracao:.3f}s")

    def test_resumo_governanca_cobre_8_tipologias(self) -> None:
        resumo = calcular_resumo_governanca(
            self.base,
            self.paths.data_overrides / "revisoes_humanas.jsonl",
        )
        self.assertEqual(resumo["tipologias_cobertas"], 8)
        self.assertEqual(resumo["total_entregas"], 497)
        self.assertGreater(resumo["total_vinculos_ri"], 2000)

    def test_curadoria_e_registro_revisao_ui_com_guarda_lgpd(self) -> None:
        arq_cnpc = self.paths.data_out / "auditoria" / "alocacoes_cnpc.jsonl"
        if not arq_cnpc.exists():
            self.skipTest("alocacoes_cnpc.jsonl ainda não gerado neste ambiente")

        itens = carregar_itens_curadoria(
            bloco="cnpc",
            data_out_dir=self.paths.data_out,
            caminho_overrides=self.paths.data_overrides / "revisoes_humanas.jsonl",
        )
        self.assertGreater(len(itens), 300)
        com_busca = filtrar_itens_curadoria(itens, busca=itens[0].caso_id)
        self.assertEqual(len(com_busca), 1)

        alvo = itens[0].alocacao
        entregas_validas = sorted(self.catalogo_ssot.entregas_por_id.keys())
        nova_entrega = next(e for e in entregas_validas if e != alvo.id_entrega_principal)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_overrides = Path(tmp) / "revisoes_ui.jsonl"

            # Guarda LGPD bloqueia e-mail
            with self.assertRaises(ValueError):
                registrar_revisao_caso_ui(
                    bloco="cnpc",
                    alocacao_atual=alvo,
                    novo_id_entrega_principal=nova_entrega,
                    novos_ids_adicionais=[],
                    nova_classe_diagnostico=ClasseDiagnostico.CORRESPONDENCIA_DIRETA,
                    justificativa="Contato servidor@icmbio.gov.br solicitou ajuste",
                    papel_revisor="analista_cgov",
                    catalogo=self.catalogo_ssot,
                    caminho_overrides=tmp_overrides,
                )
            self.assertFalse(tmp_overrides.exists())

            # Gravação válida em modo append-only + idempotência
            res = registrar_revisao_caso_ui(
                bloco="cnpc",
                alocacao_atual=alvo,
                novo_id_entrega_principal=nova_entrega,
                novos_ids_adicionais=[],
                nova_classe_diagnostico=ClasseDiagnostico.CORRESPONDENCIA_DIRETA,
                justificativa="Ajuste técnico validado em oficina CGOV conforme RI.",
                papel_revisor="coordenador_cgov",
                catalogo=self.catalogo_ssot,
                caminho_overrides=tmp_overrides,
            )
            self.assertGreater(res.inseridos, 0)
            gravadas = carregar_overrides(tmp_overrides)
            self.assertEqual(len(gravadas), res.inseridos)

            # Reenvio idêntico é idempotente
            res_dup = registrar_revisao_caso_ui(
                bloco="cnpc",
                alocacao_atual=alvo,
                novo_id_entrega_principal=nova_entrega,
                novos_ids_adicionais=[],
                nova_classe_diagnostico=ClasseDiagnostico.CORRESPONDENCIA_DIRETA,
                justificativa="Ajuste técnico validado em oficina CGOV conforme RI.",
                papel_revisor="coordenador_cgov",
                catalogo=self.catalogo_ssot,
                caminho_overrides=tmp_overrides,
            )
            self.assertEqual(res_dup.inseridos, 0)
            self.assertEqual(res_dup.ignorados_duplicados, res.inseridos)


if __name__ == "__main__":
    unittest.main()

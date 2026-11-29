"""Testes automatizados de ingestão, tipologias RI, LGPD e reconciliação da Fase 1."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from catalogo_icmbio.audit import verificar_lgpd_em_textos
from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.ingest import (
    FAMILIAS_CANONICAS,
    carregar_fontes_fase1,
    construir_ssot_e_cadernos,
    limpar_sharepoint,
    mapear_familia_canonica,
    mapear_tipologias_cnpc,
    mapear_tipologias_gr,
    mapear_tipologias_sede,
    mapear_tipologias_uc,
    normalizar_proc_id,
    resolver_caminhos_fase1,
    verificar_arquivos_manifesto,
)
from catalogo_icmbio.ingest.xlsx_reader import sanitizar_texto_lgpd
from catalogo_icmbio.schemas import TipologiaUORG


class TestIngestHelpers(unittest.TestCase):
    def test_limpar_sharepoint(self) -> None:
        self.assertEqual(limpar_sharepoint("CGA;#8"), "CGA")
        self.assertEqual(limpar_sharepoint("10.0004;#8"), "10.0004")
        self.assertEqual(limpar_sharepoint("GABIN;#1;#CGA;#8"), "GABIN; CGA")
        self.assertEqual(limpar_sharepoint("sem ruido"), "sem ruido")

    def test_normalizar_proc_id(self) -> None:
        self.assertEqual(normalizar_proc_id("1.01.1"), "1011")
        self.assertEqual(normalizar_proc_id("1011"), "1011")
        self.assertEqual(normalizar_proc_id(""), "")

    def test_sanitizar_texto_lgpd_preserva_sei_e_redige_pii(self) -> None:
        txt = "Processo 02070012071/2026-02 enviado para teste@icmbio.gov.br CPF 123.456.789-00"
        limpo = sanitizar_texto_lgpd(txt)
        self.assertIn("02070012071/2026-02", limpo)
        self.assertIn("[REDIGIDO-LGPD-EMAIL]", limpo)
        self.assertIn("[REDIGIDO-LGPD-CPF]", limpo)
        self.assertNotIn("teste@icmbio.gov.br", limpo)
        self.assertNotIn("123.456.789-00", limpo)

    def test_mapeamento_8_tipologias_ri(self) -> None:
        self.assertEqual(mapear_tipologias_gr("COAGR"), [TipologiaUORG.COAGR_DILOC_SEFIN])
        self.assertEqual(mapear_tipologias_gr("CT"), [TipologiaUORG.CT_SAP_CT])
        self.assertEqual(mapear_tipologias_gr("SAT"), [TipologiaUORG.GR_DAS_SAT])
        self.assertEqual(
            set(mapear_tipologias_gr("GR / DAS / COAGR")),
            {TipologiaUORG.GR_DAS_SAT, TipologiaUORG.COAGR_DILOC_SEFIN},
        )
        self.assertIn(
            TipologiaUORG.ACADEBIO,
            mapear_tipologias_cnpc(
                "ACADEBio - Div. de Gestão Administrativa",
                "Art. 65, Parágrafo único, item I",
            ),
        )
        self.assertIn(
            TipologiaUORG.CNPC_BASES,
            mapear_tipologias_cnpc("TAMAR - BAV Sergipe", "Art. 9º, I"),
        )
        self.assertEqual(mapear_tipologias_uc("UCs e NGIs", "Art. 18"), [TipologiaUORG.UC_NGI_BASES])
        self.assertIn(
            TipologiaUORG.SEDE_PRESIDENCIA_SECCIONAIS,
            mapear_tipologias_sede("CGOV; CGGE", "Coordenação de Governança", "Art. 37"),
        )
        self.assertIn(
            TipologiaUORG.SEDE_DIRETORIAS,
            mapear_tipologias_sede("DIPLAN; CGGP", "Diretoria de Planejamento", "Art. 5º"),
        )

    def test_mapear_familia_canonica_retorna_id_valido(self) -> None:
        ids_validos = {f.id_familia for f in FAMILIAS_CANONICAS}
        self.assertIn(mapear_familia_canonica("Manejo integrado do fogo"), ids_validos)
        self.assertEqual(mapear_familia_canonica("Manejo integrado do fogo"), "FAM-MIF")
        self.assertEqual(mapear_familia_canonica("Gestão administrativa"), "FAM-ADM")


class TestIngestIntegracaoReal(unittest.TestCase):
    def setUp(self) -> None:
        self.paths = ProjectPaths.default()
        self.raw_disponivel = (
            self.paths.data_raw / "catalogo_v4" / "00_cadeia-valor-icmbio_v2.xlsx"
        ).exists()

    def test_manifesto_e_volumetria_fase1(self) -> None:
        if not self.raw_disponivel:
            self.skipTest("Insumos data/raw não disponíveis neste ambiente")

        caminhos = resolver_caminhos_fase1(self.paths.data_raw)
        verifs = verificar_arquivos_manifesto(
            list(caminhos.values()),
            self.paths.data_raw / "MANIFESTO_SHA256.json",
        )
        self.assertTrue(all(v.integro for v in verifs))

        pacote = carregar_fontes_fase1(self.paths.data_raw)
        self.assertEqual(len(pacote.cadeia_valor), 90)
        self.assertEqual(len(pacote.entregas_gr), 184)
        self.assertEqual(len(pacote.entregas_cnpc), 101)
        self.assertEqual(len(pacote.casos_cnpc), 389)
        self.assertIn(len(pacote.entregas_uc), (49, 50))
        self.assertEqual(len(pacote.alocacoes_uc), 7450)
        self.assertEqual(len(pacote.entregas_sede), 166)
        self.assertEqual(len(pacote.equalizador), 184)

        # D1: exatamente 36 casos sem ID no CNPC somando 53 registros
        sem_id_cnpc = [c for c in pacote.casos_cnpc if not c.id_entrega_padronizada]
        self.assertEqual(len(sem_id_cnpc), 36)
        self.assertEqual(sum(c.quantidade for c in sem_id_cnpc), 53)

        # Unificação em diretório temporário + reconciliação 100% + 8/8 tipologias + zero LGPD
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            res = construir_ssot_e_cadernos(pacote, tmp_path / "catalog", tmp_path / "out")
            total_esperado_de_para = (
                len(pacote.entregas_sede)
                + len(pacote.entregas_cnpc)
                + len(pacote.entregas_uc)
                + len(pacote.entregas_gr)
                + len(pacote.equalizador)
            )
            self.assertEqual(res.total_linhas_legadas_mapeadas, total_esperado_de_para)
            self.assertEqual(len(res.tipologias_cobertas), 8)
            self.assertEqual(set(res.tipologias_cobertas), {t.value for t in TipologiaUORG})

            # Verifica integridade referencial do de_para_legado.csv e ausência de LGPD
            with (tmp_path / "catalog" / "entregas.csv").open("r", encoding="utf-8-sig") as f:
                entregas_rows = list(csv.DictReader(f))
            ids_mestre = {r["id_entrega"] for r in entregas_rows}
            self.assertEqual(len(ids_mestre), res.total_entregas_mestre)

            with (tmp_path / "catalog" / "de_para_legado.csv").open("r", encoding="utf-8-sig") as f:
                de_para_rows = list(csv.DictReader(f))
            self.assertEqual(len(de_para_rows), total_esperado_de_para)
            for row in de_para_rows:
                self.assertIn(row["id_entrega_mestre"], ids_mestre)

            textos_saida = [r["nome_padronizado"] for r in entregas_rows] + [
                r["descricao"] for r in entregas_rows
            ]
            self.assertEqual(verificar_lgpd_em_textos(textos_saida), [])


if __name__ == "__main__":
    unittest.main()

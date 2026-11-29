"""Testes de deduplicação exata, reconciliação 1:1 e confusões recorrentes (RF-02, RF-13)."""

import unittest

from catalogo_icmbio.audit import auditar_reconciliacao, detectar_confusoes_recorrentes
from catalogo_icmbio.normalize import consolidar_casos_exatos


class TestDedupReconciliation(unittest.TestCase):
    def test_deduplicacao_exata_preserva_originais_e_reconcilia(self) -> None:
        registros = [
            {
                "linha_origem": 1,
                "nome_entrega": "Manifestação técnica emitida",
                "descricao_entrega": "Parecer no processo 02070.001234/2026-00.",
                "unidade_sigla": "GR-2",
            },
            {
                "linha_origem": 2,
                "nome_entrega": "manifestacao tecnica emitida!",
                "descricao_entrega": "Parecer no processo 02070.999999/2026-99",
                "unidade_sigla": "GR-1",
            },
            {
                "linha_origem": 3,
                "nome_entrega": "Manifestação técnica emitida",
                "descricao_entrega": "Descrição completamente distinta sobre licenciamento.",
                "unidade_sigla": "CENAP",
            },
        ]
        casos = consolidar_casos_exatos(registros)
        self.assertEqual(len(casos), 2)
        self.assertEqual(casos[0].qtd_ocorrencias, 2)
        self.assertEqual(casos[0].unidades_origem, ["GR-1", "GR-2"])
        self.assertEqual(casos[0].nome_original, "Manifestação técnica emitida")

        auditoria = auditar_reconciliacao(len(registros), casos)
        self.assertTrue(auditoria.aprovado)
        self.assertEqual(auditoria.erros, [])

    def test_guarda_confusoes_recorrentes(self) -> None:
        alertas = detectar_confusoes_recorrentes(
            "Fiscalização de contrato terceirizado de limpeza na DILOC"
        )
        self.assertIn("CONFLITO_FISCALIZACAO_CONTRATUAL_VS_AMBIENTAL", alertas)

        alertas_pmif = detectar_confusoes_recorrentes(
            "Elaboração de Plano de Manejo Integrado do Fogo"
        )
        self.assertIn("CONFLITO_PM_VS_PMIF", alertas_pmif)


if __name__ == "__main__":
    unittest.main()

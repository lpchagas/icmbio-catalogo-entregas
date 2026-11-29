"""Testes de proteção LGPD (RNF-01)."""

import unittest

from catalogo_icmbio.audit import verificar_lgpd_em_textos
from catalogo_icmbio.normalize import filtrar_colunas_lgpd


class TestLGPDFilter(unittest.TestCase):
    def test_bloqueia_colunas_proibidas_modo_estrito(self) -> None:
        registros = [{"nome_entrega": "Plano elaborado", "cpf": "123.456.789-00"}]
        with self.assertRaises(ValueError):
            filtrar_colunas_lgpd(registros, modo_estrito=True)

    def test_remove_colunas_proibidas_modo_saneamento(self) -> None:
        registros = [
            {
                "nome_entrega": "Plano elaborado",
                "matricula_siape": "1234567",
                "unidade_sigla": "CGOV",
            }
        ]
        limpos, removidas = filtrar_colunas_lgpd(registros, modo_estrito=False)
        self.assertEqual(removidas, ["matricula_siape"])
        self.assertEqual(limpos, [{"nome_entrega": "Plano elaborado", "unidade_sigla": "CGOV"}])

    def test_detecta_cpf_e_email_em_textos(self) -> None:
        violacoes = verificar_lgpd_em_textos(
            [
                "Manifestação técnica emitida pela unidade",
                "Contato fulano@icmbio.gov.br ou CPF 111.222.333-44",
            ]
        )
        self.assertEqual(len(violacoes), 1)
        self.assertIn("CPF", violacoes[0])
        self.assertIn("EMAIL", violacoes[0])


if __name__ == "__main__":
    unittest.main()

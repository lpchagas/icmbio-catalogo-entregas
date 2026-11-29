"""Testes da rubrica determinística de certeza 40/25/15/20 (RF-08, RNF-02)."""

import unittest

from catalogo_icmbio.schemas import FaixaCerteza, SubescoresRubrica
from catalogo_icmbio.scoring import (
    calcular_coeficiente_entrega,
    calcular_media_ponderada_global,
    classificar_faixa_certeza,
)


class TestScoringRubric(unittest.TestCase):
    def test_teto_99_porcento(self) -> None:
        sub = SubescoresRubrica(
            objeto_resultado=1.0,
            evidencia_descricao=1.0,
            aplicabilidade_contexto=1.0,
            distincao_alternativas=1.0,
        )
        coef = calcular_coeficiente_entrega(sub)
        self.assertEqual(coef, 0.99)
        self.assertEqual(classificar_faixa_certeza(coef), FaixaCerteza.ALTA)

    def test_calculo_ponderado_com_penalidade(self) -> None:
        # 0.9*0.4 + 0.8*0.25 + 1.0*0.15 + 0.7*0.20 = 0.36 + 0.20 + 0.15 + 0.14 = 0.85
        # com penalidade 0.10 -> 0.75 (Média)
        sub = SubescoresRubrica(
            objeto_resultado=0.9,
            evidencia_descricao=0.8,
            aplicabilidade_contexto=1.0,
            distincao_alternativas=0.7,
            penalidade_total=0.10,
            motivos_penalidade=["descricao_parcial"],
        )
        coef = calcular_coeficiente_entrega(sub)
        self.assertEqual(coef, 0.75)
        self.assertEqual(classificar_faixa_certeza(coef), FaixaCerteza.MEDIA)

    def test_media_ponderada_global(self) -> None:
        media = calcular_media_ponderada_global([(0.90, 10), (0.60, 2)])
        self.assertEqual(media, 0.85)


if __name__ == "__main__":
    unittest.main()

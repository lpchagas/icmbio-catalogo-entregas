"""Testes da camada append-only de overrides humanos e das 8 tipologias do RI (ADR-005)."""

import tempfile
import unittest
from pathlib import Path

from catalogo_icmbio.overrides import aplicar_overrides, carregar_overrides, registrar_override
from catalogo_icmbio.schemas import (
    AlocacaoSemantica,
    ClasseDiagnostico,
    FaixaCerteza,
    RevisaoHumana,
    SubescoresRubrica,
    TipologiaUORG,
)


class TestOverridesAndTipologias(unittest.TestCase):
    def test_oito_tipologias_regimento_interno(self) -> None:
        self.assertEqual(len(TipologiaUORG), 8)
        self.assertIn(TipologiaUORG.ACADEBIO, TipologiaUORG)
        self.assertIn(TipologiaUORG.CT_SAP_CT, TipologiaUORG)
        self.assertIn(TipologiaUORG.COAGR_DILOC_SEFIN, TipologiaUORG)

    def test_override_humano_prevalece_e_gera_diff(self) -> None:
        alocacao = AlocacaoSemantica(
            caso_id="CASO-00001-ABC123",
            familia_alocada="FAM-PESQ",
            id_entrega_principal="ENT-PESQ-001",
            classe_diagnostico=ClasseDiagnostico.CORRESPONDENCIA_APROXIMADA,
            subescores=SubescoresRubrica(
                objeto_resultado=0.8,
                evidencia_descricao=0.7,
                aplicabilidade_contexto=0.9,
                distincao_alternativas=0.7,
            ),
            coef_certeza_familia=0.88,
            coef_certeza_entrega=0.77,
            coef_certeza_diagnostico=0.80,
            faixa_certeza=FaixaCerteza.MEDIA,
            justificativa="Alocação preliminar pela IA.",
        )

        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "revisoes_humanas.jsonl"
            rev = RevisaoHumana(
                override_id="OVR-001",
                caso_id="CASO-00001-ABC123",
                campo_alterado="id_entrega_principal",
                valor_anterior="ENT-PESQ-001",
                valor_novo="ENT-PESQ-007",
                justificativa="Revisão técnica CGOV: objeto refere-se a monitoramento específico.",
                papel_revisor="analista_cgov",
            )
            registrar_override(caminho, rev)
            carregadas = carregar_overrides(caminho)
            atualizadas, diffs = aplicar_overrides([alocacao], carregadas)

        self.assertEqual(atualizadas[0].id_entrega_principal, "ENT-PESQ-007")
        self.assertEqual(atualizadas[0].origem_decisao, "revisao_humana")
        self.assertEqual(len(diffs), 1)
        self.assertEqual(diffs[0]["anterior"], "ENT-PESQ-001")
        self.assertEqual(diffs[0]["novo"], "ENT-PESQ-007")


if __name__ == "__main__":
    unittest.main()

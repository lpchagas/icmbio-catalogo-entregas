"""Testes unitários do importador de diff Excel (fluxo ida-e-volta ADR-005 / RF-09)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import openpyxl

from catalogo_icmbio.overrides import (
    aplicar_overrides,
    carregar_overrides,
    extrair_diff_planilha_cgov,
    importar_diff_planilha_cgov,
)
from catalogo_icmbio.schemas import (
    AlocacaoSemantica,
    ClasseDiagnostico,
    FaixaCerteza,
    SubescoresRubrica,
)
from catalogo_icmbio.semantic.batch import CatalogoSSOT


def _catalogo_mock() -> CatalogoSSOT:
    return CatalogoSSOT(
        versao="1.0.0-rc1",
        entregas_por_id={
            "ENT-PES-001": {"id_entrega": "ENT-PES-001", "id_familia": "FAM-PES", "nome_padronizado": "Pesquisa científica realizada"},
            "ENT-MON-002": {"id_entrega": "ENT-MON-002", "id_familia": "FAM-MON", "nome_padronizado": "Monitoramento da biodiversidade executado"},
            "ENT-SOC-004": {"id_entrega": "ENT-SOC-004", "id_familia": "FAM-SOC", "nome_padronizado": "Programa de voluntariado executado"},
        },
        familias_por_id={
            "FAM-PES": {"id_familia": "FAM-PES", "nome": "Pesquisa"},
            "FAM-MON": {"id_familia": "FAM-MON", "nome": "Monitoramento"},
            "FAM-SOC": {"id_familia": "FAM-SOC", "nome": "Socioambiental"},
        },
        de_para_por_bloco_codigo={},
        de_para_por_codigo={},
        de_para_por_bloco_nome={},
        aplicabilidades_por_entrega={
            "ENT-PES-001": {"cnpc_bases"},
            "ENT-MON-002": {"cnpc_bases", "uc_ngi_bases"},
            "ENT-SOC-004": {"cnpc_bases", "uc_ngi_bases"},
        },
    )


def _alocacao_mock(
    caso_id: str,
    id_entrega: str | None = "ENT-PES-001",
    familia: str | None = "FAM-PES",
    classe: ClasseDiagnostico = ClasseDiagnostico.CORRESPONDENCIA_DIRETA,
) -> AlocacaoSemantica:
    return AlocacaoSemantica(
        caso_id=caso_id,
        familia_alocada=familia,
        id_entrega_principal=id_entrega,
        ids_entregas_adicionais=[],
        classe_diagnostico=classe,
        subescores=SubescoresRubrica(
            objeto_resultado=0.85,
            evidencia_descricao=0.80,
            aplicabilidade_contexto=0.90,
            distincao_alternativas=0.80,
        ),
        coef_certeza_familia=0.85,
        coef_certeza_entrega=0.84,
        coef_certeza_diagnostico=0.85,
        faixa_certeza=FaixaCerteza.MEDIA,
        justificativa="Alocação inicial de referência para teste.",
    )


def _criar_xlsx_alocacao(caminho: Path, linhas: list[list[object]]) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Alocacao"
    ws.append(
        [
            "linha_origem",
            "caso_id",
            "unidade_origem",
            "nome_original",
            "descricao_original",
            "familia_alocada",
            "id_entrega_principal",
            "nome_entrega_padronizado",
            "ids_entregas_adicionais",
            "classe_diagnostico",
            "revisao_humana_id",
            "revisao_humana_justificativa",
        ]
    )
    for linha in linhas:
        ws.append(linha)
    wb.save(caminho)
    wb.close()


class TestExcelDiffImporter(unittest.TestCase):
    def test_diff_via_coluna_revisao_e_idempotencia(self) -> None:
        catalogo = _catalogo_mock()
        base = [
            _alocacao_mock("CNPC-0001"),
            _alocacao_mock("CNPC-0002"),
            _alocacao_mock("CNPC-0003"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            xlsx = Path(tmp) / "revisada.xlsx"
            overrides_jsonl = Path(tmp) / "revisoes_humanas.jsonl"
            _criar_xlsx_alocacao(
                xlsx,
                [
                    # Caso 1: troca simples para ENT-MON-002
                    [1, "CNPC-0001", "CENAP", "Monitorar fauna", "Desc", "FAM-PES", "ENT-PES-001", "", "", "correspondencia_direta", "ENT-MON-002", "Trata-se de monitoramento sistemático."],
                    # Caso 2: entrega composta via ';'
                    [2, "CNPC-0002", "CENAP", "Pesquisa + voluntariado", "Desc", "FAM-PES", "ENT-PES-001", "", "", "correspondencia_direta", "ENT-PES-001; ENT-SOC-004", "Envolve pesquisa e programa de voluntariado."],
                    # Caso 3: reclassificação para SEM_CORRESPONDENCIA
                    [3, "CNPC-0003", "CENAP", "Reunião interna", "Desc", "FAM-PES", "ENT-PES-001", "", "", "correspondencia_direta", "SEM_CORRESPONDENCIA", "Atividade meio sem produto verificável."],
                ],
            )

            # Dry-run não cria arquivo
            dry = importar_diff_planilha_cgov(
                xlsx,
                bloco="cnpc",
                alocacoes_base=base,
                catalogo=catalogo,
                caminho_overrides=overrides_jsonl,
                aplicar=False,
            )
            self.assertFalse(dry.aplicado)
            self.assertEqual(dry.casos_revisados, 3)
            self.assertFalse(overrides_jsonl.exists())

            # Apply grava append-only
            res1 = importar_diff_planilha_cgov(
                xlsx,
                bloco="cnpc",
                alocacoes_base=base,
                catalogo=catalogo,
                caminho_overrides=overrides_jsonl,
                aplicar=True,
            )
            self.assertTrue(res1.aplicado)
            self.assertGreater(res1.inseridos, 0)
            self.assertEqual(res1.ignorados_duplicados, 0)

            # Reimportar a mesma planilha é 100% idempotente (0 novos)
            res2 = importar_diff_planilha_cgov(
                xlsx,
                bloco="cnpc",
                alocacoes_base=base,
                catalogo=catalogo,
                caminho_overrides=overrides_jsonl,
                aplicar=True,
            )
            self.assertEqual(res2.inseridos, 0)
            self.assertEqual(res2.ignorados_duplicados, res1.inseridos)

            # Aplicar overrides sobre base valida coerência Pydantic
            revisoes = carregar_overrides(overrides_jsonl)
            atualizadas, _ = aplicar_overrides(base, revisoes)
            por_id = {a.caso_id: a for a in atualizadas}
            self.assertEqual(por_id["CNPC-0001"].id_entrega_principal, "ENT-MON-002")
            self.assertEqual(por_id["CNPC-0001"].familia_alocada, "FAM-MON")
            self.assertEqual(por_id["CNPC-0002"].classe_diagnostico, ClasseDiagnostico.ENTREGA_COMPOSTA)
            self.assertEqual(por_id["CNPC-0002"].ids_entregas_adicionais, ["ENT-SOC-004"])
            self.assertEqual(por_id["CNPC-0003"].classe_diagnostico, ClasseDiagnostico.SEM_CORRESPONDENCIA)
            self.assertIsNone(por_id["CNPC-0003"].id_entrega_principal)

    def test_bloqueio_estrito_sem_justificativa_e_conflito_e_lgpd(self) -> None:
        catalogo = _catalogo_mock()
        base = [
            _alocacao_mock("CNPC-0001"),
            _alocacao_mock("CNPC-0002"),
            _alocacao_mock("CNPC-0003"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            xlsx = Path(tmp) / "problemas.xlsx"
            overrides_jsonl = Path(tmp) / "revisoes_humanas.jsonl"
            _criar_xlsx_alocacao(
                xlsx,
                [
                    # Edição direta SEM justificativa -> bloqueada
                    [1, "CNPC-0001", "CENAP", "N1", "D1", "FAM-PES", "ENT-MON-002", "", "", "correspondencia_direta", "", ""],
                    # Conflito entre duas linhas do mesmo caso_id -> bloqueado
                    [2, "CNPC-0002", "CENAP", "N2", "D2", "FAM-PES", "ENT-PES-001", "", "", "correspondencia_direta", "ENT-MON-002", "Justificativa A válida"],
                    [3, "CNPC-0002", "CENAP", "N2", "D2", "FAM-PES", "ENT-PES-001", "", "", "correspondencia_direta", "ENT-SOC-004", "Justificativa B divergente"],
                    # Violação LGPD (CPF na justificativa) -> bloqueio geral da gravação
                    [4, "CNPC-0003", "CENAP", "N3", "D3", "FAM-PES", "ENT-PES-001", "", "", "correspondencia_direta", "ENT-MON-002", "Revisado por CPF 123.456.789-00"],
                ],
            )
            res = importar_diff_planilha_cgov(
                xlsx,
                bloco="cnpc",
                alocacoes_base=base,
                catalogo=catalogo,
                caminho_overrides=overrides_jsonl,
                aplicar=True,
            )
            self.assertEqual(len(res.erros_validacao), 1)
            self.assertEqual(len(res.conflitos), 1)
            self.assertEqual(res.conflitos[0].caso_id, "CNPC-0002")
            self.assertTrue(res.bloqueado_por_lgpd)
            self.assertFalse(res.aplicado)
            self.assertFalse(overrides_jsonl.exists())

    def test_codigo_inexistente_ssot_rejeitado(self) -> None:
        catalogo = _catalogo_mock()
        base = [_alocacao_mock("CNPC-0001")]
        with tempfile.TemporaryDirectory() as tmp:
            xlsx = Path(tmp) / "invalido.xlsx"
            _criar_xlsx_alocacao(
                xlsx,
                [
                    [1, "CNPC-0001", "CENAP", "N1", "D1", "FAM-PES", "ENT-PES-001", "", "", "correspondencia_direta", "ENT-XXX-999", "Código inventado que não está no SSOT."],
                ],
            )
            res = extrair_diff_planilha_cgov(
                xlsx,
                bloco="cnpc",
                alocacoes_base=base,
                catalogo=catalogo,
            )
            self.assertEqual(res.casos_revisados, 0)
            self.assertEqual(len(res.erros_validacao), 1)
            self.assertIn("ENT-XXX-999", res.erros_validacao[0])


if __name__ == "__main__":
    unittest.main()

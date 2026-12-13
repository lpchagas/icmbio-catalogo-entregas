"""Testes automatizados dos exportadores da Fase 3 (RF-11, RF-12, ADR-006, ADR-007 e LGPD)."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.export import (
    ABAS_PADRAO_CGOV,
    AVISO_CANDIDATO_NAO_E_SERVICO,
    LACUNA_CONFIRMAR,
    CellFormula,
    SheetSpec,
    col_letter,
    escrever_workbook_xlsx,
    exportar_pacote_cadeia_valor_dft,
    exportar_planilha_cgov_xlsx,
    exportar_ponte_carta_servicos,
    exportar_visao_pgd_gr,
    validar_workbook_xlsx,
)
from catalogo_icmbio.ingest.models_raw import RawProcessoCV
from catalogo_icmbio.schemas import (
    AlocacaoSemantica,
    CasoConsolidado,
    ClasseDiagnostico,
    DiagnosticoDetalhado,
    FaixaCerteza,
    SubescoresRubrica,
    TipologiaUORG,
)
from catalogo_icmbio.semantic.batch import CatalogoSSOT


def _criar_ssot_sintetico(pasta: Path) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    with (pasta / "familias.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id_familia", "nome", "escopo", "exemplos", "exclusoes"])
        w.writerow(["FAM-PRO", "Proteção e fiscalização", "Fiscalização ambiental e proteção.", "Auto lavrado", "Contratos"])
        w.writerow(["FAM-SOC", "Uso público e sociobiodiversidade", "Visitação e voluntariado.", "Autorização", "RH interno"])
        w.writerow(["FAM-ADM", "Administração e logística", "Contratos e apoio.", "Contrato gerido", "Ambiental"])

    with (pasta / "entregas.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "id_entrega", "id_familia", "nome_padronizado", "descricao", "unidade_medida",
            "natureza", "proc_id_cv", "entrega_dft_associada", "tipologias_aplicaveis",
            "destinatario_tipo", "candidato_carta_servicos", "status_carta",
            "status_homologacao", "codigos_legados", "versao",
        ])
        w.writerow([
            "ENT-PRO-001", "FAM-PRO", "Ação de fiscalização ambiental executada",
            "Operação de fiscalização ambiental executada em campo.", "operação", "servico",
            "1.01.1", "Auto de infração lavrado", "gr_das_sat;ct_sap_ct;uc_ngi_bases",
            "interno", "False", "nao_aplicavel", "consolidada_cgov", "EQUALIZADOR:EQ-GR-001", "1.0.0-rc1",
        ])
        w.writerow([
            "ENT-SOC-004", "FAM-SOC", "Autorização de pesquisa ou voluntariado emitida",
            "Emissão de autorização para atividade de voluntariado em unidade.", "autorização", "servico",
            "1.05.2", "", "gr_das_sat;cnpc_bases;uc_ngi_bases",
            "externo_cidadao", "True", "candidato", "consolidada_cgov", "EQUALIZADOR:EQ-SAT-002", "1.0.0-rc1",
        ])
        w.writerow([
            "ENT-ADM-001", "FAM-ADM", "Contrato administrativo regional executado",
            "Gestão e liquidação de contratos administrativos da COAGR.", "contrato", "produto",
            "", "", "coagr_diloc_sefin;sede_diretorias",
            "externo_orgao", "False", "nao_aplicavel", "pendente_homologacao", "SEDE_V4:SED-ADM-001;EQUALIZADOR:EQ-COAGR-001", "1.0.0-rc1",
        ])

    with (pasta / "aplicabilidade_uorg.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id_entrega", "tipologia_uorg", "bloco_origem", "detalhe_uorg"])
        w.writerow(["ENT-PRO-001", "gr_das_sat", "EQUALIZADOR", "GR"])
        w.writerow(["ENT-PRO-001", "ct_sap_ct", "EQUALIZADOR", "CT"])
        w.writerow(["ENT-SOC-004", "gr_das_sat", "EQUALIZADOR", "SAT"])
        w.writerow(["ENT-SOC-004", "cnpc_bases", "D1_DECISAO", "CNPC"])
        w.writerow(["ENT-ADM-001", "coagr_diloc_sefin", "EQUALIZADOR", "COAGR"])

    with (pasta / "vinculos_ri.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id_entrega", "dispositivo_ri", "artigos", "tipologia_aplicavel", "bloco_origem"])
        w.writerow(["ENT-PRO-001", "Art. 10, §1º, I", "10", "gr_das_sat", "GR_V4"])
        w.writerow(["ENT-SOC-004", "Art. 12, I", "12", "gr_das_sat", "GR_V4"])
        w.writerow(["ENT-ADM-001", "Art. 13, §1º, VII", "13", "coagr_diloc_sefin", "GR_V4"])

    with (pasta / "de_para_legado.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["bloco", "codigo_legado", "familia_legada", "nome_legado", "id_entrega_mestre", "observacao"])
        w.writerow(["EQUALIZADOR", "EQ-GR-001", "Proteção", "Fiscalização ambiental", "ENT-PRO-001", "Absorvido D4"])
        w.writerow(["EQUALIZADOR", "EQ-SAT-002", "Uso público", "Voluntariado", "ENT-SOC-004", "Absorvido D4"])
        w.writerow(["EQUALIZADOR", "EQ-COAGR-001", "Administração", "Contratos", "ENT-ADM-001", "Absorvido D4"])
    return pasta


class TestExportXlsxWriter(unittest.TestCase):
    def test_col_letter(self) -> None:
        self.assertEqual(col_letter(1), "A")
        self.assertEqual(col_letter(26), "Z")
        self.assertEqual(col_letter(27), "AA")

    def test_lgpd_bloqueia_cpf_e_coluna_proibida(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "bloqueado.xlsx"
            with self.assertRaises(ValueError):
                escrever_workbook_xlsx(
                    [SheetSpec(name="Teste", headers=["id", "cpf"], rows=[["1", "000"]])],
                    destino,
                )
            with self.assertRaises(ValueError):
                escrever_workbook_xlsx(
                    [SheetSpec(name="Teste", headers=["id", "obs"], rows=[["1", "Contato: pessoa@icmbio.gov.br"]])],
                    destino,
                )
            with self.assertRaises(ValueError):
                escrever_workbook_xlsx(
                    [SheetSpec(name="Teste", headers=["id", "obs"], rows=[["1", "CPF 123.456.789-01"]])],
                    destino,
                )

    def test_validacao_detecta_erro_de_formula(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "erro_formula.xlsx"
            escrever_workbook_xlsx(
                [SheetSpec(name="Resumo", headers=["A", "B"], rows=[["Total", CellFormula("=#REF!+1")]])],
                destino,
                forcar_stdlib=True,
            )
            rel = validar_workbook_xlsx(destino, abas_esperadas=["Resumo"], exigir_formulas=True)
            self.assertFalse(rel.aprovado)
            self.assertTrue(any("#REF!" in e for e in rel.erros))


class TestExportadoresInstitucionais(unittest.TestCase):
    def test_planilha_cgov_8_abas_reconciliacao_e_formulas(self) -> None:
        catalogo = CatalogoSSOT(
            versao="1.0.0-rc1",
            entregas_por_id={
                "ENT-SOC-004": {
                    "id_entrega": "ENT-SOC-004",
                    "id_familia": "FAM-SOC",
                    "nome_padronizado": "Programa de voluntariado implementado",
                    "unidade_medida": "ação",
                    "natureza": "servico",
                    "proc_id_cv": "1.05.2",
                    "tipologias_aplicaveis": "cnpc_bases",
                    "status_homologacao": "consolidada_cgov",
                },
                "ENT-PRO-001": {
                    "id_entrega": "ENT-PRO-001",
                    "id_familia": "FAM-PRO",
                    "nome_padronizado": "Ação de fiscalização ambiental executada",
                    "unidade_medida": "operação",
                    "natureza": "servico",
                    "proc_id_cv": "1.01.1",
                    "tipologias_aplicaveis": "cnpc_bases",
                    "status_homologacao": "consolidada_cgov",
                },
            },
            familias_por_id={
                "FAM-SOC": {"id_familia": "FAM-SOC", "nome": "Uso público e sociobiodiversidade"},
                "FAM-PRO": {"id_familia": "FAM-PRO", "nome": "Proteção"},
            },
            de_para_por_bloco_codigo={},
            de_para_por_codigo={},
            de_para_por_bloco_nome={},
            aplicabilidades_por_entrega={"ENT-SOC-004": {"cnpc_bases"}, "ENT-PRO-001": {"cnpc_bases"}},
        )
        casos = [
            CasoConsolidado(
                caso_id="CNPC-00001",
                chave_normalizada="voluntariado|acao",
                nome_original="Gestão de voluntariado",
                descricao_original="Apoio ao programa de voluntariado no centro.",
                qtd_ocorrencias=2,
                unidades_origem=["CEMAVE", "TAMAR"],
                linhas_origem=[1, 2],
            ),
            CasoConsolidado(
                caso_id="CNPC-00002",
                chave_normalizada="composta|acao",
                nome_original="Fiscalização e voluntariado",
                descricao_original="Execução conjunta de fiscalização ambiental e voluntariado.",
                qtd_ocorrencias=1,
                unidades_origem=["CEMAVE"],
                linhas_origem=[3],
            ),
            CasoConsolidado(
                caso_id="CNPC-00003",
                chave_normalizada="agregadora|geral",
                nome_original="Demandas diversas do centro",
                descricao_original="Atividades gerais agregadas sem produto único.",
                qtd_ocorrencias=1,
                unidades_origem=["TAMAR"],
                linhas_origem=[4],
            ),
        ]
        sub_alta = SubescoresRubrica(
            objeto_resultado=0.95, evidencia_descricao=0.9, aplicabilidade_contexto=0.9, distincao_alternativas=0.9
        )
        sub_baixa = SubescoresRubrica(
            objeto_resultado=0.3, evidencia_descricao=0.7, aplicabilidade_contexto=0.6, distincao_alternativas=0.6
        )
        alocacoes = [
            AlocacaoSemantica(
                caso_id="CNPC-00001",
                familia_alocada="FAM-SOC",
                id_entrega_principal="ENT-SOC-004",
                classe_diagnostico=ClasseDiagnostico.CORRESPONDENCIA_DIRETA,
                subescores=sub_alta,
                coef_certeza_familia=0.93,
                coef_certeza_entrega=0.92,
                coef_certeza_diagnostico=0.92,
                faixa_certeza=FaixaCerteza.ALTA,
                justificativa="Decisão D1 aplicada.",
                origem_decisao="revisao_humana",
            ),
            AlocacaoSemantica(
                caso_id="CNPC-00002",
                familia_alocada="FAM-PRO",
                id_entrega_principal="ENT-PRO-001",
                ids_entregas_adicionais=["ENT-SOC-004"],
                classe_diagnostico=ClasseDiagnostico.ENTREGA_COMPOSTA,
                subescores=sub_alta,
                coef_certeza_familia=0.90,
                coef_certeza_entrega=0.88,
                coef_certeza_diagnostico=0.88,
                faixa_certeza=FaixaCerteza.ALTA,
                justificativa="Entrega composta por dois produtos distintos.",
                origem_decisao="ia",
            ),
            AlocacaoSemantica(
                caso_id="CNPC-00003",
                familia_alocada=None,
                id_entrega_principal=None,
                classe_diagnostico=ClasseDiagnostico.SEM_CORRESPONDENCIA,
                diagnostico_detalhado=DiagnosticoDetalhado.ENTREGA_AGREGADORA,
                subescores=sub_baixa,
                coef_certeza_familia=0.0,
                coef_certeza_entrega=0.51,
                coef_certeza_diagnostico=0.70,
                faixa_certeza=FaixaCerteza.BAIXA,
                justificativa="Entrega agregadora mantida sem correspondência (D1).",
                origem_decisao="revisao_humana",
            ),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "cgov_cnpc.xlsx"
            res = exportar_planilha_cgov_xlsx(
                bloco="cnpc",
                tipologia=TipologiaUORG.CNPC_BASES,
                casos=casos,
                alocacoes=alocacoes,
                catalogo=catalogo,
                destino_xlsx=destino,
                total_linhas_fonte=4,
            )
            self.assertTrue(res.validacao.aprovado)
            self.assertEqual(res.validacao.abas_encontradas, ABAS_PADRAO_CGOV)
            self.assertEqual(res.total_registros, 4)
            self.assertEqual(res.total_casos_unicos, 3)
            self.assertGreater(res.validacao.total_formulas, 10)
            self.assertEqual(res.validacao.violacoes_lgpd, [])

    def test_pgd_gr_carta_e_cv_dft_sinteticos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cat_dir = _criar_ssot_sintetico(root / "catalog")

            # 1. Visão PGD / GR
            res_gr = exportar_visao_pgd_gr(cat_dir, root / "out_gr")
            self.assertTrue(res_gr.validacao.aprovado)
            self.assertIn("Ampliacao_SAT_GR", res_gr.validacao.abas_encontradas)
            self.assertEqual(res_gr.total_sat_atual, 1)
            self.assertEqual(res_gr.total_propostas_ampliacao_sat, 1)  # ENT-PRO-001 sugerida

            # 2. Visão PGD tipologia individual (ACADEBIO)
            res_tip = exportar_visao_pgd_gr(cat_dir, root / "out_tip", tipologia=TipologiaUORG.GR_DAS_SAT)
            self.assertTrue(res_tip.validacao.aprovado)
            self.assertEqual(res_tip.tipologias_exportadas, ["gr_das_sat"])

            # 3. Ponte Carta de Serviços
            res_carta = exportar_ponte_carta_servicos(cat_dir, root / "out_carta")
            self.assertTrue(res_carta.validacao.aprovado)
            self.assertEqual(res_carta.total_candidatos, 1)
            self.assertEqual(res_carta.total_externo_orgao, 1)
            md_carta = res_carta.caminho_md_sei.read_text(encoding="utf-8")
            self.assertIn(AVISO_CANDIDATO_NAO_E_SERVICO, md_carta)
            self.assertIn(LACUNA_CONFIRMAR, md_carta)
            fichas_txt = res_carta.caminho_csv_fichas.read_text(encoding="utf-8-sig")
            self.assertIn("CANDIDATO — NÃO CONFIRMADO", fichas_txt)
            self.assertIn(LACUNA_CONFIRMAR, fichas_txt)

            # 4. Pacote Cadeia de Valor / DFT
            procs_cv = [
                RawProcessoCV(
                    linha_excel=2, proc_id="1.01.1", proc_id_norm="1011", processo="Fiscalização Ambiental",
                    proc_tipo="Finalístico", macro_id="M1", macroprocesso="Proteção", orientador="",
                    supervisor="", lider="CGPRO", lider_sigla="CGPRO", colaborador="", colaborador_sigla="",
                ),
                RawProcessoCV(
                    linha_excel=3, proc_id="2.01.1", proc_id_norm="2011", processo="Governança de Processos",
                    proc_tipo="Gerencial", macro_id="M2", macroprocesso="Governança", orientador="",
                    supervisor="", lider="CGOV", lider_sigla="CGOV", colaborador="", colaborador_sigla="",
                ),
            ]
            res_cv = exportar_pacote_cadeia_valor_dft(cat_dir, procs_cv, root / "out_cv")
            self.assertTrue(res_cv.validacao.aprovado)
            self.assertEqual(res_cv.total_entregas, 3)
            self.assertEqual(res_cv.processos_cv_cobertos, 1)
            self.assertEqual(res_cv.total_com_dft, 1)

    def test_integracao_real_ssot_v1rc1(self) -> None:
        paths = ProjectPaths.default()
        if not (paths.data_catalog / "entregas.csv").exists():
            self.skipTest("SSOT real não encontrado no workspace")
        with tempfile.TemporaryDirectory() as tmp:
            out_tmp = Path(tmp)
            res_gr = exportar_visao_pgd_gr(paths.data_catalog, out_tmp / "pgd_gr")
            self.assertTrue(res_gr.validacao.aprovado)
            self.assertEqual(res_gr.validacao.violacoes_lgpd, [])
            self.assertGreater(res_gr.total_propostas_ampliacao_sat, 0)

            res_carta = exportar_ponte_carta_servicos(paths.data_catalog, out_tmp / "carta")
            self.assertTrue(res_carta.validacao.aprovado)
            self.assertEqual(res_carta.validacao.violacoes_lgpd, [])
            self.assertEqual(res_carta.total_candidatos, 92)


if __name__ == "__main__":
    unittest.main()

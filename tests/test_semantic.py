"""Testes automatizados da Fase 2: motor semântico dual, cache RNF-10, overrides e reconciliação."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.ingest import carregar_fontes_fase1
from catalogo_icmbio.normalize import consolidar_casos_exatos
from catalogo_icmbio.overrides import (
    aplicar_overrides,
    carregar_overrides,
    registrar_override,
    registrar_overrides_em_lote,
)
from catalogo_icmbio.schemas import (
    ClasseDiagnostico,
    DiagnosticoDetalhado,
    FaixaCerteza,
    RevisaoHumana,
    SubescoresRubrica,
    TipologiaUORG,
)
from catalogo_icmbio.scoring import (
    VERSAO_RUBRICA,
    calcular_coeficiente_diagnostico,
    calcular_coeficiente_entrega,
    calcular_coeficiente_familia,
)
from catalogo_icmbio.semantic import (
    ID_VOLUNTARIADO_D1,
    CacheSemantico,
    CatalogoSSOT,
    DecisaoSemanticaBruta,
    MotorSemantico,
    ProvedorAPIOpcional,
    ProvedorArquivoJSONL,
    ProvedorBaselineLegado,
    carregar_catalogo_ssot,
    exportar_lote_pendente_jsonl,
    extrair_revisoes_humanas_fase2,
    importar_respostas_jsonl,
    preparar_casos_cnpc,
    preparar_casos_uc,
)


def _catalogo_minimo() -> CatalogoSSOT:
    return CatalogoSSOT(
        versao="1.0.0-test",
        entregas_por_id={
            "ENT-ADM-001": {"id_entrega": "ENT-ADM-001", "id_familia": "FAM-ADM"},
            "ENT-PRO-001": {"id_entrega": "ENT-PRO-001", "id_familia": "FAM-PRO"},
            "ENT-SOC-004": {"id_entrega": "ENT-SOC-004", "id_familia": "FAM-SOC"},
        },
        familias_por_id={
            "FAM-ADM": {"id_familia": "FAM-ADM"},
            "FAM-PRO": {"id_familia": "FAM-PRO"},
            "FAM-SOC": {"id_familia": "FAM-SOC"},
        },
        de_para_por_bloco_codigo={},
        de_para_por_codigo={},
        de_para_por_bloco_nome={},
        aplicabilidades_por_entrega={
            "ENT-ADM-001": {TipologiaUORG.COAGR_DILOC_SEFIN.value},
            "ENT-PRO-001": {TipologiaUORG.UC_NGI_BASES.value},
            "ENT-SOC-004": {TipologiaUORG.UC_NGI_BASES.value, TipologiaUORG.CNPC_BASES.value},
        },
    )


class TestMotorSemanticoUnitario(unittest.TestCase):
    def test_rubrica_familia_entrega_diagnostico(self) -> None:
        sub = SubescoresRubrica(
            objeto_resultado=0.90,
            evidencia_descricao=0.80,
            aplicabilidade_contexto=1.00,
            distincao_alternativas=0.70,
        )
        c_ent = calcular_coeficiente_entrega(sub)
        c_fam = calcular_coeficiente_familia(sub, tem_familia=True)
        c_diag = calcular_coeficiente_diagnostico(sub, ClasseDiagnostico.CORRESPONDENCIA_DIRETA)
        self.assertEqual(c_ent, 0.85)
        self.assertGreaterEqual(c_fam, c_ent)
        self.assertLessEqual(c_fam, 0.99)
        self.assertEqual(c_diag, c_ent)
        self.assertEqual(calcular_coeficiente_familia(sub, tem_familia=False), 0.0)

    def test_exportar_importar_jsonl_cache_e_precedencia_humana(self) -> None:
        catalogo = _catalogo_minimo()
        registros = [
            {
                "linha_origem": 1,
                "nome_entrega": "Fiscalização de contrato de limpeza",
                "descricao_entrega": "Atesto de nota fiscal e fiscalização contratual de terceirizado.",
                "unidade_sigla": "DILOC-GR2",
            },
            {
                "linha_origem": 2,
                "nome_entrega": "Fiscalização de contrato de limpeza",
                "descricao_entrega": "Atesto de nota fiscal e fiscalização contratual de terceirizado.",
                "unidade_sigla": "DILOC-GR3",
            },
            {
                "linha_origem": 3,
                "nome_entrega": "Voluntariado no centro",
                "descricao_entrega": "Execução de ciclo anual de voluntariado.",
                "unidade_sigla": "TAMAR",
            },
        ]
        casos = consolidar_casos_exatos(registros, prefixo_id="TST")
        self.assertEqual(len(casos), 2)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            cache = CacheSemantico(tmp_dir / "cache.jsonl")
            lote_path = tmp_dir / "lote_pendente.jsonl"
            resp_path = tmp_dir / "respostas.jsonl"
            ovr_path = tmp_dir / "revisoes_humanas.jsonl"

            # 1) Exporta lote pendente (2 MISS, 0 HIT)
            exp, hits = exportar_lote_pendente_jsonl(
                casos,
                bloco="petrvs",
                tipologia=TipologiaUORG.COAGR_DILOC_SEFIN,
                versao_catalogo=catalogo.versao,
                caminho_saida=lote_path,
                cache=cache,
            )
            self.assertEqual(exp, 2)
            self.assertEqual(hits, 0)

            # 2) Simula respostas JSONL (modo Antigravity)
            decisoes = [
                DecisaoSemanticaBruta(
                    caso_id=casos[0].caso_id,
                    familia_alocada="FAM-PRO",  # IA errou deliberadamente (confusão contratual vs ambiental)
                    id_entrega_principal="ENT-PRO-001",
                    classe_diagnostico=ClasseDiagnostico.CORRESPONDENCIA_APROXIMADA,
                    subescores=SubescoresRubrica(
                        objeto_resultado=0.75,
                        evidencia_descricao=0.75,
                        aplicabilidade_contexto=0.60,
                        distincao_alternativas=0.70,
                    ),
                    justificativa="Classificação preliminar simulada da IA.",
                ),
                DecisaoSemanticaBruta(
                    caso_id=casos[1].caso_id,
                    familia_alocada="FAM-SOC",
                    id_entrega_principal="ENT-SOC-004",
                    classe_diagnostico=ClasseDiagnostico.CORRESPONDENCIA_DIRETA,
                    subescores=SubescoresRubrica(
                        objeto_resultado=0.95,
                        evidencia_descricao=0.90,
                        aplicabilidade_contexto=0.95,
                        distincao_alternativas=0.90,
                    ),
                    justificativa="Correspondência direta com ciclo de voluntariado.",
                ),
            ]
            resp_path.write_text(
                "\n".join(d.model_dump_json() for d in decisoes) + "\n", encoding="utf-8"
            )

            # 3) Registra override humano corrigindo o caso 0 (precedência humana)
            rev_ent = RevisaoHumana(
                override_id="OVR-TST-01",
                caso_id=casos[0].caso_id,
                campo_alterado="id_entrega_principal",
                valor_anterior="ENT-PRO-001",
                valor_novo="ENT-ADM-001",
                justificativa="Fiscalização contratual de terceirizado pertence à gestão de contratos (FAM-ADM).",
                papel_revisor="analista_cgov",
                data_revisao=datetime(2026, 11, 29, 14, 0, 0),
            )
            rev_fam = RevisaoHumana(
                override_id="OVR-TST-02",
                caso_id=casos[0].caso_id,
                campo_alterado="familia_alocada",
                valor_anterior="FAM-PRO",
                valor_novo="FAM-ADM",
                justificativa="Ajuste coerente de família após revisão humana.",
                papel_revisor="analista_cgov",
                data_revisao=datetime(2026, 11, 29, 14, 0, 1),
            )
            ins, dup = registrar_overrides_em_lote(ovr_path, [rev_ent, rev_fam])
            self.assertEqual((ins, dup), (2, 0))
            # Reimportação idempotente não duplica
            ins2, dup2 = registrar_overrides_em_lote(ovr_path, [rev_ent, rev_fam])
            self.assertEqual((ins2, dup2), (0, 2))

            # 4) Primeira execução popula o cache e aplica overrides
            motor = MotorSemantico(catalogo, cache=cache)
            rel1 = motor.executar(
                bloco="petrvs",
                tipologia=TipologiaUORG.COAGR_DILOC_SEFIN,
                total_linhas_fonte=3,
                casos=casos,
                provedor=ProvedorArquivoJSONL(resp_path),
                caminho_overrides=ovr_path,
            )
            self.assertTrue(rel1.reconciliacao_aprovada)
            self.assertEqual(rel1.cache_hits, 0)
            self.assertEqual(rel1.cache_misses, 2)
            self.assertEqual(rel1.overrides_aplicados, 2)
            self.assertEqual(rel1.casos_com_alerta_confusao, 1)
            self.assertIn("CONFLITO_FISCALIZACAO_CONTRATUAL_VS_AMBIENTAL", rel1.alertas_confusao_por_tipo)
            self.assertEqual(rel1.alocacoes[0].id_entrega_principal, "ENT-ADM-001")
            self.assertEqual(rel1.alocacoes[0].familia_alocada, "FAM-ADM")
            self.assertEqual(rel1.alocacoes[0].origem_decisao, "revisao_humana")
            self.assertEqual(rel1.metricas["total_registros"], 3)
            self.assertEqual(rel1.metricas["cobertura_registros_pct"], 100.0)

            # 5) Segunda execução sem provedor usa 100% cache HIT e mantém override humano intacto
            rel2 = motor.executar(
                bloco="petrvs",
                tipologia=TipologiaUORG.COAGR_DILOC_SEFIN,
                total_linhas_fonte=3,
                casos=casos,
                provedor=None,
                caminho_overrides=ovr_path,
            )
            self.assertEqual(rel2.cache_hits, 2)
            self.assertEqual(rel2.cache_misses, 0)
            self.assertEqual(rel2.alocacoes[0].id_entrega_principal, "ENT-ADM-001")
            self.assertEqual(rel2.alocacoes[0].origem_decisao, "revisao_humana")

            # 6) Mudança na versão da rubrica invalida cache (RNF-10)
            exp_v2, hits_v2 = exportar_lote_pendente_jsonl(
                casos,
                bloco="petrvs",
                tipologia=TipologiaUORG.COAGR_DILOC_SEFIN,
                versao_catalogo=catalogo.versao,
                caminho_saida=lote_path,
                cache=cache,
                versao_rubrica="2.0.0",
            )
            self.assertEqual(exp_v2, 2)
            self.assertEqual(hits_v2, 0)

    def test_bloqueio_lgpd_em_respostas_e_overrides(self) -> None:
        catalogo = _catalogo_minimo()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            resp_path = tmp_dir / "resp_lgpd.jsonl"
            dec_vazamento = DecisaoSemanticaBruta(
                caso_id="TST-00001-AAAAAA",
                familia_alocada="FAM-SOC",
                id_entrega_principal="ENT-SOC-004",
                classe_diagnostico=ClasseDiagnostico.CORRESPONDENCIA_DIRETA,
                subescores=SubescoresRubrica(
                    objeto_resultado=0.9,
                    evidencia_descricao=0.9,
                    aplicabilidade_contexto=0.9,
                    distincao_alternativas=0.9,
                ),
                justificativa="Contato do servidor fulano@icmbio.gov.br na descrição.",
            )
            resp_path.write_text(dec_vazamento.model_dump_json() + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                importar_respostas_jsonl(resp_path, catalogo)

            ovr_path = tmp_dir / "ovr.jsonl"
            rev_cpf = RevisaoHumana(
                override_id="OVR-LGPD-1",
                caso_id="TST-00001-AAAAAA",
                campo_alterado="id_entrega_principal",
                valor_novo="ENT-SOC-004",
                justificativa="Validado pelo CPF 123.456.789-00.",
            )
            with self.assertRaises(ValueError):
                registrar_override(ovr_path, rev_cpf)

    def test_provedor_api_opcional_exige_env_vars(self) -> None:
        prov = ProvedorAPIOpcional(api_url="", api_key="")
        with self.assertRaises(RuntimeError):
            prov.classificar_lote([], _catalogo_minimo())

    def test_override_composto_e_recalculo_faixa(self) -> None:
        catalogo = _catalogo_minimo()
        dec = DecisaoSemanticaBruta(
            caso_id="TST-00001-BBBBBB",
            familia_alocada="FAM-ADM",
            id_entrega_principal="ENT-ADM-001",
            classe_diagnostico=ClasseDiagnostico.CORRESPONDENCIA_APROXIMADA,
            subescores=SubescoresRubrica(
                objeto_resultado=0.75,
                evidencia_descricao=0.70,
                aplicabilidade_contexto=0.80,
                distincao_alternativas=0.70,
            ),
            justificativa="Alocação aproximada inicial.",
        )
        from catalogo_icmbio.semantic import converter_decisao_em_alocacao

        aloc = converter_decisao_em_alocacao(dec)
        self.assertEqual(aloc.faixa_certeza, FaixaCerteza.MEDIA)

        revs = [
            RevisaoHumana(
                override_id="OVR-C1",
                caso_id=aloc.caso_id,
                campo_alterado="ids_entregas_adicionais",
                valor_novo='["ENT-SOC-004"]',
                justificativa="Entrega envolve também ciclo de voluntariado.",
            ),
            RevisaoHumana(
                override_id="OVR-C2",
                caso_id=aloc.caso_id,
                campo_alterado="coef_certeza_entrega",
                valor_novo="0.91",
                justificativa="Validação humana confirmou ambas as frentes.",
            ),
        ]
        atualizadas, diffs = aplicar_overrides([aloc], revs)
        self.assertEqual(len(diffs), 2)
        self.assertEqual(atualizadas[0].classe_diagnostico, ClasseDiagnostico.ENTREGA_COMPOSTA)
        self.assertEqual(atualizadas[0].ids_entregas_adicionais, ["ENT-SOC-004"])
        self.assertEqual(atualizadas[0].faixa_certeza, FaixaCerteza.ALTA)
        self.assertIn("ENT-SOC-004", catalogo.entregas_por_id)


class TestReconciliacaoRealFase2(unittest.TestCase):
    """Testes de integração sobre as bases reais CNPC v4 e UC v5 + SSOT v1.0-rc1."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.paths = ProjectPaths.default()
        cls.bases_disponiveis = (
            (cls.paths.data_catalog / "entregas.csv").exists()
            and (cls.paths.data_raw / "MANIFESTO_SHA256.json").exists()
        )

    def test_d1_voluntariado_no_ssot(self) -> None:
        if not self.bases_disponiveis:
            self.skipTest("Bases reais não disponíveis neste ambiente.")
        cat = carregar_catalogo_ssot(self.paths.data_catalog)
        self.assertIn(ID_VOLUNTARIADO_D1, cat.entregas_por_id)
        self.assertIn(
            TipologiaUORG.CNPC_BASES.value,
            cat.aplicabilidades_por_entrega[ID_VOLUNTARIADO_D1],
        )

    def test_reconciliacao_integral_cnpc_com_d1_e_overrides(self) -> None:
        if not self.bases_disponiveis:
            self.skipTest("Bases reais não disponíveis neste ambiente.")
        pacote = carregar_fontes_fase1(self.paths.data_raw)
        cat = carregar_catalogo_ssot(self.paths.data_catalog)
        total_linhas, casos = preparar_casos_cnpc(pacote)
        self.assertEqual(total_linhas, 569)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            ovr_path = tmp_dir / "revisoes_humanas.jsonl"
            cache = CacheSemantico(tmp_dir / "cache.jsonl")

            res_ext = extrair_revisoes_humanas_fase2(pacote, cat, ovr_path)
            self.assertEqual(res_ext.cnpc_d1_voluntariado_casos, 2)
            self.assertEqual(res_ext.cnpc_d1_sem_corresp_casos, 34)

            motor = MotorSemantico(cat, cache=cache, versao_rubrica=VERSAO_RUBRICA)
            rel = motor.executar(
                bloco="cnpc",
                tipologia=TipologiaUORG.CNPC_BASES,
                total_linhas_fonte=total_linhas,
                casos=casos,
                provedor=ProvedorBaselineLegado(pacote, casos, "cnpc"),
                revisoes=carregar_overrides(ovr_path),
            )
            self.assertTrue(rel.reconciliacao_aprovada, msg=str(rel.erros_auditoria))
            self.assertEqual(len(rel.violacoes_lgpd), 0)
            self.assertEqual(rel.metricas["total_registros"], 569)
            # Os 2 casos de Voluntariado (4 registros) devem estar alocados em ENT-SOC-004 via revisão humana
            alocs_vol = [
                a for a in rel.alocacoes if a.id_entrega_principal == ID_VOLUNTARIADO_D1
            ]
            self.assertEqual(len(alocs_vol), 2)
            self.assertTrue(all(a.origem_decisao == "revisao_humana" for a in alocs_vol))

    def test_reconciliacao_integral_uc_v5_7450_registros(self) -> None:
        if not self.bases_disponiveis:
            self.skipTest("Bases reais não disponíveis neste ambiente.")
        pacote = carregar_fontes_fase1(self.paths.data_raw)
        cat = carregar_catalogo_ssot(self.paths.data_catalog)
        total_linhas, casos = preparar_casos_uc(pacote)
        self.assertEqual(total_linhas, 7450)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            ovr_path = tmp_dir / "revisoes_humanas.jsonl"
            cache = CacheSemantico(tmp_dir / "cache.jsonl")
            extrair_revisoes_humanas_fase2(pacote, cat, ovr_path)

            motor = MotorSemantico(cat, cache=cache)
            rel = motor.executar(
                bloco="uc",
                tipologia=TipologiaUORG.UC_NGI_BASES,
                total_linhas_fonte=total_linhas,
                casos=casos,
                provedor=ProvedorBaselineLegado(pacote, casos, "uc"),
                revisoes=carregar_overrides(ovr_path),
            )
            self.assertTrue(rel.reconciliacao_aprovada, msg=str(rel.erros_auditoria))
            self.assertEqual(len(rel.violacoes_lgpd), 0)
            self.assertEqual(rel.metricas["total_registros"], 7450)
            self.assertGreater(rel.overrides_aplicados, 0)


if __name__ == "__main__":
    unittest.main()

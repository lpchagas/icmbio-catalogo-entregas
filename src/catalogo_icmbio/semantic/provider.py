"""Provedores semânticos plugáveis da arquitetura dual (ADR-003)."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Protocol

from catalogo_icmbio.ingest.models_raw import PacoteIngestaoFase1, RawAlocacaoUC, RawCasoCNPC
from catalogo_icmbio.normalize import normalizar_texto_auxiliar
from catalogo_icmbio.schemas import (
    CasoConsolidado,
    ClasseDiagnostico,
    DiagnosticoDetalhado,
    SubescoresRubrica,
)
from catalogo_icmbio.semantic.batch import CatalogoSSOT, importar_respostas_jsonl
from catalogo_icmbio.semantic.contracts import (
    VERSAO_PROMPT_PADRAO,
    DecisaoSemanticaBruta,
    LoteSemanticoItem,
)

_RE_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
_RE_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def _sanitizar_texto_lgpd(texto: str) -> str:
    limpo = _RE_CPF.sub("[REDIGIDO_LGPD]", texto or "")
    limpo = _RE_EMAIL.sub("[REDIGIDO_LGPD]", limpo)
    return limpo.strip()


_ALIASES_BLOCO = {
    "CNPC": ("CNPC", "CNPC_V4"),
    "UC": ("UC", "UC_V5", "UC_V4"),
    "GR": ("GR", "GR_V4", "EQUALIZADOR"),
    "SEDE": ("SEDE", "SEDE_V4"),
}


def resolver_codigo_ssot(
    bloco: str,
    codigo_legado: str,
    nome_entrega_legada: str,
    catalogo: CatalogoSSOT,
) -> str | None:
    """Resolve um código legado (CNPC/UC/GR/Sede) para o ID canônico ENT-<FAM>-<SEQ>."""
    cod = (codigo_legado or "").strip().upper()
    if cod in catalogo.entregas_por_id:
        return cod
    bloco_up = bloco.strip().upper()
    candidatos_bloco = _ALIASES_BLOCO.get(bloco_up, (bloco_up,))
    for blk in candidatos_bloco:
        if cod and (blk, cod) in catalogo.de_para_por_bloco_codigo:
            return catalogo.de_para_por_bloco_codigo[(blk, cod)]
    nome_norm = normalizar_texto_auxiliar(nome_entrega_legada)
    if nome_norm:
        for blk in candidatos_bloco:
            if (blk, nome_norm) in catalogo.de_para_por_bloco_nome:
                return catalogo.de_para_por_bloco_nome[(blk, nome_norm)]
    if cod and cod in catalogo.de_para_por_codigo:
        return catalogo.de_para_por_codigo[cod]
    return None


class ProvedorSemantico(Protocol):
    """Interface plugável para a etapa semântica (ADR-003)."""

    def classificar_lote(
        self,
        itens: list[LoteSemanticoItem],
        catalogo: CatalogoSSOT,
    ) -> dict[str, DecisaoSemanticaBruta]:
        ...


class ProvedorArquivoJSONL:
    """Modo Antigravity / offline: lê respostas pré-processadas de um arquivo JSONL."""

    def __init__(self, caminho_respostas: Path) -> None:
        self.caminho_respostas = caminho_respostas

    def classificar_lote(
        self,
        itens: list[LoteSemanticoItem],
        catalogo: CatalogoSSOT,
    ) -> dict[str, DecisaoSemanticaBruta]:
        if not self.caminho_respostas.exists():
            raise FileNotFoundError(
                f"Arquivo de respostas JSONL não encontrado: {self.caminho_respostas}"
            )
        todas = importar_respostas_jsonl(self.caminho_respostas, catalogo)
        return {item.caso_id: todas[item.caso_id] for item in itens if item.caso_id in todas}


class ProvedorAPIOpcional:
    """Adaptador HTTP opcional para API LLM (compatível com chat/completions JSON).

    Desabilitado por padrão; exige variáveis de ambiente ICMBIO_LLM_API_URL e ICMBIO_LLM_API_KEY
    (nunca versionadas no repositório — RNF-04).
    """

    def __init__(
        self,
        *,
        api_url: str | None = None,
        api_key: str | None = None,
        modelo: str | None = None,
        prompt_sistema: str = "",
        timeout_segundos: int = 60,
    ) -> None:
        self.api_url = api_url or os.getenv("ICMBIO_LLM_API_URL", "")
        self.api_key = api_key or os.getenv("ICMBIO_LLM_API_KEY", "")
        self.modelo = modelo or os.getenv("ICMBIO_LLM_MODEL", "gpt-4o-mini")
        self.prompt_sistema = prompt_sistema
        self.timeout_segundos = timeout_segundos

    def classificar_lote(
        self,
        itens: list[LoteSemanticoItem],
        catalogo: CatalogoSSOT,
    ) -> dict[str, DecisaoSemanticaBruta]:
        if not self.api_url or not self.api_key:
            raise RuntimeError(
                "ProvedorAPIOpcional não configurado: defina ICMBIO_LLM_API_URL e "
                "ICMBIO_LLM_API_KEY no ambiente (ou use ProvedorArquivoJSONL no modo Antigravity)."
            )
        decisoes: dict[str, DecisaoSemanticaBruta] = {}
        for item in itens:
            payload = {
                "model": self.modelo,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": self.prompt_sistema
                        or "Retorne exclusivamente um objeto JSON válido aderente ao schema DecisaoSemanticaBruta.",
                    },
                    {"role": "user", "content": item.model_dump_json()},
                ],
            }
            req = urllib.request.Request(
                self.api_url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout_segundos) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            conteudo = body["choices"][0]["message"]["content"]
            decisao = DecisaoSemanticaBruta.model_validate_json(conteudo)
            decisoes[item.caso_id] = decisao
        return decisoes


def _subescores_a_partir_de_coeficiente(
    coef_alvo: float | None,
    *,
    tem_entrega: bool,
    classe: ClasseDiagnostico,
) -> SubescoresRubrica:
    """Constrói subescores transparentes coerentes com o coeficiente histórico da base v4/v5."""
    if not tem_entrega or classe == ClasseDiagnostico.SEM_CORRESPONDENCIA:
        return SubescoresRubrica(
            objeto_resultado=0.25,
            evidencia_descricao=0.75,
            aplicabilidade_contexto=0.60,
            distincao_alternativas=0.70,
            penalidade_total=0.0,
            motivos_penalidade=[],
        )
    if coef_alvo is not None and 0.0 <= coef_alvo <= 1.0:
        base = min(max(coef_alvo, 0.35), 0.99)
        return SubescoresRubrica(
            objeto_resultado=round(base, 4),
            evidencia_descricao=round(base, 4),
            aplicabilidade_contexto=round(base, 4),
            distincao_alternativas=round(base, 4),
            penalidade_total=0.0,
            motivos_penalidade=[],
        )
    if classe == ClasseDiagnostico.CORRESPONDENCIA_DIRETA:
        return SubescoresRubrica(
            objeto_resultado=0.92,
            evidencia_descricao=0.90,
            aplicabilidade_contexto=0.95,
            distincao_alternativas=0.88,
        )
    if classe == ClasseDiagnostico.ENTREGA_COMPOSTA:
        return SubescoresRubrica(
            objeto_resultado=0.85,
            evidencia_descricao=0.82,
            aplicabilidade_contexto=0.90,
            distincao_alternativas=0.78,
            penalidade_total=0.03,
            motivos_penalidade=["entrega_composta_multiplas_frentes"],
        )
    return SubescoresRubrica(
        objeto_resultado=0.78,
        evidencia_descricao=0.75,
        aplicabilidade_contexto=0.85,
        distincao_alternativas=0.72,
    )


def _mapear_classe_uc(status_texto: str) -> tuple[ClasseDiagnostico, DiagnosticoDetalhado]:
    norm = normalizar_texto_auxiliar(status_texto)
    if "direta" in norm:
        return ClasseDiagnostico.CORRESPONDENCIA_DIRETA, DiagnosticoDetalhado.NENHUM
    if "aproximada" in norm:
        return ClasseDiagnostico.CORRESPONDENCIA_APROXIMADA, DiagnosticoDetalhado.NENHUM
    if "composta" in norm:
        return ClasseDiagnostico.ENTREGA_COMPOSTA, DiagnosticoDetalhado.NENHUM
    if "pendente" in norm:
        return ClasseDiagnostico.SEM_CORRESPONDENCIA, DiagnosticoDetalhado.VALIDACAO_INDIVIDUAL
    return ClasseDiagnostico.SEM_CORRESPONDENCIA, DiagnosticoDetalhado.LACUNA_CATALOGO


def _prioridade_origem_uc(aloc: RawAlocacaoUC) -> int:
    origem = normalizar_texto_auxiliar(aloc.origem_decisao)
    if "revisao do usuario" in origem:
        return 5
    if "orientacao do usuario" in origem:
        return 4
    if aloc.correcao_usuario.strip():
        return 3
    if "caso examinado" in origem:
        return 2
    if "revisao assistida" in origem:
        return 1
    return 0


class ProvedorBaselineLegado:
    """Adapta decisões já consolidadas nas planilhas CNPC v4 e UC v5 para o contrato canônico.

    Permite reprocessar e auditar 100% das bases atuais sob o novo SSOT, rubrica 40/25/15/20
    e camada de overrides humanos sem custo de API.
    """

    def __init__(
        self,
        pacote: PacoteIngestaoFase1,
        casos: list[CasoConsolidado],
        bloco: str,
    ) -> None:
        self.bloco = bloco.lower()
        self._chave_por_caso_id = {c.caso_id: c.chave_normalizada for c in casos}
        self._cnpc_por_chave: dict[str, RawCasoCNPC] = {}
        self._uc_por_chave: dict[str, RawAlocacaoUC] = {}

        if self.bloco == "cnpc":
            for raw in pacote.casos_cnpc:
                chave = (
                    f"{normalizar_texto_auxiliar(raw.nome_entrega_realizada)} || "
                    f"{normalizar_texto_auxiliar(raw.descricao_entrega)}"
                )
                self._cnpc_por_chave.setdefault(chave, raw)
        elif self.bloco == "uc":
            for raw_uc in pacote.alocacoes_uc:
                chave = (
                    f"{normalizar_texto_auxiliar(raw_uc.nome_entrega_registrada)} || "
                    f"{normalizar_texto_auxiliar(raw_uc.descricao_entrega)}"
                )
                atual = self._uc_por_chave.get(chave)
                if atual is None or _prioridade_origem_uc(raw_uc) > _prioridade_origem_uc(atual):
                    self._uc_por_chave[chave] = raw_uc

    def classificar_lote(
        self,
        itens: list[LoteSemanticoItem],
        catalogo: CatalogoSSOT,
    ) -> dict[str, DecisaoSemanticaBruta]:
        decisoes: dict[str, DecisaoSemanticaBruta] = {}
        for item in itens:
            chave = self._chave_por_caso_id.get(item.caso_id, "")
            if self.bloco == "cnpc" and chave in self._cnpc_por_chave:
                decisoes[item.caso_id] = self._converter_cnpc(
                    item, self._cnpc_por_chave[chave], catalogo
                )
            elif self.bloco == "uc" and chave in self._uc_por_chave:
                decisoes[item.caso_id] = self._converter_uc(
                    item, self._uc_por_chave[chave], catalogo
                )
        return decisoes

    def _converter_cnpc(
        self,
        item: LoteSemanticoItem,
        raw: RawCasoCNPC,
        catalogo: CatalogoSSOT,
    ) -> DecisaoSemanticaBruta:
        id_mestre = resolver_codigo_ssot(
            "CNPC", raw.id_entrega_padronizada, raw.entrega_padronizada, catalogo
        )
        if id_mestre:
            ent = catalogo.entregas_por_id[id_mestre]
            fam = ent["id_familia"]
            coef = raw.coef_certeza_entrega
            classe = (
                ClasseDiagnostico.CORRESPONDENCIA_DIRETA
                if (coef is None or coef >= 0.80)
                else ClasseDiagnostico.CORRESPONDENCIA_APROXIMADA
            )
            diag = DiagnosticoDetalhado.NENHUM
        else:
            fam = None
            classe = ClasseDiagnostico.SEM_CORRESPONDENCIA
            diag = DiagnosticoDetalhado.ENTREGA_AGREGADORA

        alternativas: list[str] = []
        if raw.id_alternativa:
            alt_id = resolver_codigo_ssot("CNPC", raw.id_alternativa, raw.entrega_alternativa, catalogo)
            if alt_id:
                alternativas.append(alt_id)

        just = _sanitizar_texto_lgpd(raw.justificativa_alocacao)
        if len(just) < 5:
            just = f"Alocação importada da linha de base CNPC v4 ({raw.metodo_alocacao or 'revisão'})."

        sub = _subescores_a_partir_de_coeficiente(
            raw.coef_certeza_entrega, tem_entrega=bool(id_mestre), classe=classe
        )
        return DecisaoSemanticaBruta(
            caso_id=item.caso_id,
            familia_alocada=fam,
            id_entrega_principal=id_mestre,
            ids_entregas_adicionais=[],
            classe_diagnostico=classe,
            diagnostico_detalhado=diag,
            subescores=sub,
            alternativas_plausiveis=alternativas,
            evidencias_textuais=_sanitizar_texto_lgpd(raw.descricao_entrega)[:240],
            justificativa=just,
            modelo_ia="baseline_legado_cnpc_v4",
            versao_prompt=VERSAO_PROMPT_PADRAO,
        )

    def _converter_uc(
        self,
        item: LoteSemanticoItem,
        raw: RawAlocacaoUC,
        catalogo: CatalogoSSOT,
    ) -> DecisaoSemanticaBruta:
        classe, diag = _mapear_classe_uc(raw.status_correspondencia)
        id_mestre = resolver_codigo_ssot(
            "UC", raw.id_entrega_padronizada, raw.entrega_padronizada, catalogo
        )

        adicionais: list[str] = []
        if raw.ids_entregas_adicionais:
            partes = re.split(r"[;,+/\n]+", raw.ids_entregas_adicionais)
            for p in partes:
                cod_add = resolver_codigo_ssot("UC", p.strip(), "", catalogo)
                if cod_add and cod_add != id_mestre and cod_add not in adicionais:
                    adicionais.append(cod_add)

        if id_mestre is None:
            classe = ClasseDiagnostico.SEM_CORRESPONDENCIA
            adicionais = []
            fam = None
        else:
            fam = catalogo.entregas_por_id[id_mestre]["id_familia"]
            if classe == ClasseDiagnostico.SEM_CORRESPONDENCIA:
                classe = ClasseDiagnostico.CORRESPONDENCIA_APROXIMADA
            if classe == ClasseDiagnostico.ENTREGA_COMPOSTA and not adicionais:
                classe = ClasseDiagnostico.CORRESPONDENCIA_APROXIMADA

        just = _sanitizar_texto_lgpd(raw.justificativa_revisao or raw.diagnostico_revisao)
        if len(just) < 5:
            just = f"Alocação importada da linha de base UC v5 ({raw.origem_decisao or 'consolidado'})."

        sub = _subescores_a_partir_de_coeficiente(
            None, tem_entrega=bool(id_mestre), classe=classe
        )
        return DecisaoSemanticaBruta(
            caso_id=item.caso_id,
            familia_alocada=fam,
            id_entrega_principal=id_mestre,
            ids_entregas_adicionais=adicionais,
            classe_diagnostico=classe,
            diagnostico_detalhado=diag,
            subescores=sub,
            alternativas_plausiveis=[],
            evidencias_textuais=_sanitizar_texto_lgpd(raw.descricao_entrega)[:240],
            justificativa=just,
            modelo_ia="baseline_legado_uc_v5",
            versao_prompt=VERSAO_PROMPT_PADRAO,
        )

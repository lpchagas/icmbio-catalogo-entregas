"""Importador de diff de planilhas Excel revisadas (fluxo ida-e-volta ADR-005 / RF-09)."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO, Literal

import openpyxl

from catalogo_icmbio.normalize import contem_padrao_lgpd
from catalogo_icmbio.overrides.store import registrar_overrides_em_lote
from catalogo_icmbio.schemas import AlocacaoSemantica, ClasseDiagnostico, RevisaoHumana
from catalogo_icmbio.semantic.batch import CatalogoSSOT

PapelRevisor = Literal["analista_cgov", "coordenador_cgov", "gestor_unidade"]

_MARCADORES_SEM_CORRESP = frozenset(
    {
        "SEM_CORRESPONDENCIA",
        "SEM_CORRESPONDENCIA_SIGNIFICATIVA",
        "NENHUMA",
        "NENHUM",
        "-",
    }
)

_CODIGOS_CURTOS_CAMPO = {
    "familia_alocada": "FAM",
    "id_entrega_principal": "ENT",
    "ids_entregas_adicionais": "ADD",
    "classe_diagnostico": "CLS",
}

_CLASSES_VALIDAS = {c.value for c in ClasseDiagnostico}


@dataclass(frozen=True)
class ItemDiffExcel:
    """Resumo legível de um campo alterado detectado na planilha revisada."""

    caso_id: str
    campo: str
    valor_anterior: str | None
    valor_novo: str | None
    justificativa: str
    origem_deteccao: Literal["coluna_revisao", "edicao_direta"]
    linhas_excel: tuple[int, ...]


@dataclass(frozen=True)
class ConflitoCasoExcel:
    """Conflito quando múltiplas linhas do mesmo caso_id trazem revisões divergentes."""

    caso_id: str
    linhas_excel: tuple[int, ...]
    propostas_divergentes: tuple[str, ...]


@dataclass
class ResultadoImportacaoDiff:
    """Resultado completo do dry-run ou aplicação de diff Excel."""

    bloco: str
    aba_lida: str
    linhas_lidas: int
    casos_revisados: int
    itens_diff: list[ItemDiffExcel] = field(default_factory=list)
    revisoes_prontas: list[RevisaoHumana] = field(default_factory=list)
    conflitos: list[ConflitoCasoExcel] = field(default_factory=list)
    erros_validacao: list[str] = field(default_factory=list)
    erros_lgpd: list[str] = field(default_factory=list)
    aplicado: bool = False
    inseridos: int = 0
    ignorados_duplicados: int = 0

    @property
    def bloqueado_por_lgpd(self) -> bool:
        return len(self.erros_lgpd) > 0


def _limpar_celula(valor: Any) -> str:
    if valor is None:
        return ""
    return str(valor).strip()


def _parse_lista_codigos(texto: str) -> list[str]:
    if not texto:
        return []
    partes = [p.strip().upper() for p in texto.replace(",", ";").split(";")]
    vistos: set[str] = set()
    saida: list[str] = []
    for p in partes:
        if p and p not in vistos:
            vistos.add(p)
            saida.append(p)
    return saida


def _serializar_lista(codigos: list[str]) -> str:
    return "; ".join(codigos)


def _gerar_override_id(
    bloco: str,
    caso_id: str,
    campo: str,
    valor_novo: str | None,
    justificativa: str,
) -> str:
    chave = f"{bloco.lower()}|{caso_id}|{campo}|{valor_novo or ''}|{justificativa.strip()}"
    digest = hashlib.sha256(chave.encode("utf-8")).hexdigest()[:8].upper()
    curto = _CODIGOS_CURTOS_CAMPO.get(campo, campo[:3].upper())
    return f"XLSX-{bloco.upper()}-{caso_id}-{curto}-{digest}"


@dataclass(frozen=True)
class _PropostaLinha:
    linha_excel: int
    origem_deteccao: Literal["coluna_revisao", "edicao_direta"]
    familia_alocada: str | None
    id_entrega_principal: str | None
    ids_entregas_adicionais: tuple[str, ...]
    classe_diagnostico: str
    justificativa: str

    def assinatura_alvo(self) -> tuple[str | None, str | None, tuple[str, ...], str]:
        return (
            self.familia_alocada,
            self.id_entrega_principal,
            self.ids_entregas_adicionais,
            self.classe_diagnostico,
        )

    def descricao_curta(self) -> str:
        ent = self.id_entrega_principal or "SEM_CORRESPONDENCIA"
        if self.ids_entregas_adicionais:
            ent = f"{ent} + [{'; '.join(self.ids_entregas_adicionais)}]"
        return f"{ent} ({self.classe_diagnostico})"


def extrair_diff_planilha_cgov(
    fonte_xlsx: Path | BinaryIO,
    *,
    bloco: str,
    alocacoes_base: list[AlocacaoSemantica],
    catalogo: CatalogoSSOT,
    papel_revisor: PapelRevisor = "analista_cgov",
    aba: str | None = None,
) -> ResultadoImportacaoDiff:
    """Lê planilha padrão CGOV revisada e extrai RevisaoHumana em modo somente leitura (dry-run)."""
    wb = openpyxl.load_workbook(fonte_xlsx, read_only=True, data_only=True)
    try:
        aba_escolhida = aba
        if aba_escolhida is None:
            if "Alocacao" in wb.sheetnames:
                aba_escolhida = "Alocacao"
            elif "Casos_unicos" in wb.sheetnames:
                aba_escolhida = "Casos_unicos"
            else:
                raise ValueError(
                    f"Planilha não contém aba 'Alocacao' nem 'Casos_unicos'. Abas encontradas: {wb.sheetnames}"
                )
        elif aba_escolhida not in wb.sheetnames:
            raise ValueError(
                f"Aba '{aba_escolhida}' não encontrada. Abas disponíveis: {wb.sheetnames}"
            )

        ws = wb[aba_escolhida]
        iter_rows = ws.iter_rows(values_only=True)
        try:
            raw_headers = next(iter_rows)
        except StopIteration as exc:
            raise ValueError(f"Aba '{aba_escolhida}' está vazia.") from exc

        col_idx = {
            _limpar_celula(h).lower(): idx
            for idx, h in enumerate(raw_headers)
            if _limpar_celula(h)
        }
        if "caso_id" not in col_idx:
            raise ValueError(f"Coluna obrigatória 'caso_id' ausente na aba '{aba_escolhida}'.")

        def _get(row: tuple[Any, ...], nome_col: str) -> str:
            idx = col_idx.get(nome_col)
            if idx is None or idx >= len(row):
                return ""
            return _limpar_celula(row[idx])

        aloc_por_caso = {a.caso_id: a for a in alocacoes_base}
        propostas_por_caso: dict[str, list[_PropostaLinha]] = defaultdict(list)
        erros_validacao: list[str] = []
        erros_lgpd: list[str] = []
        linhas_lidas = 0

        for num_linha, row in enumerate(iter_rows, start=2):
            caso_id = _get(row, "caso_id")
            if not caso_id:
                continue
            linhas_lidas += 1

            rev_id_raw = _get(row, "revisao_humana_id")
            rev_just = _get(row, "revisao_humana_justificativa")

            if caso_id not in aloc_por_caso:
                if rev_id_raw or rev_just:
                    erros_validacao.append(
                        f"Linha {num_linha}: caso_id '{caso_id}' não existe na base de alocações do bloco '{bloco}'."
                    )
                continue

            base = aloc_por_caso[caso_id]
            base_princ = base.id_entrega_principal
            base_add = tuple(base.ids_entregas_adicionais)
            base_classe = base.classe_diagnostico.value
            base_fam = base.familia_alocada

            row_princ_str = _get(row, "id_entrega_principal").upper()
            row_princ = row_princ_str or None
            row_add = tuple(_parse_lista_codigos(_get(row, "ids_entregas_adicionais")))
            row_classe = _get(row, "classe_diagnostico").lower() or base_classe

            edicao_direta = (
                ("id_entrega_principal" in col_idx and row_princ != base_princ)
                or ("ids_entregas_adicionais" in col_idx and row_add != base_add)
                or ("classe_diagnostico" in col_idx and row_classe != base_classe)
            )

            if not rev_id_raw and not edicao_direta:
                continue

            # Guarda LGPD antes de qualquer outra etapa
            achados_lgpd_just = contem_padrao_lgpd(rev_just)
            achados_lgpd_id = contem_padrao_lgpd(rev_id_raw)
            if achados_lgpd_just or achados_lgpd_id:
                achados = sorted(set(achados_lgpd_just + achados_lgpd_id))
                erros_lgpd.append(
                    f"Linha {num_linha} ({caso_id}): violação LGPD detectada ({', '.join(achados)})."
                )
                continue

            # Bloqueio estrito para revisões sem justificativa válida
            if len(rev_just) < 5:
                erros_validacao.append(
                    f"Linha {num_linha} ({caso_id}): revisão bloqueada — justificativa obrigatória "
                    f"(mínimo 5 caracteres em 'revisao_humana_justificativa')."
                )
                continue

            if rev_id_raw:
                origem: Literal["coluna_revisao", "edicao_direta"] = "coluna_revisao"
                upper_rev = rev_id_raw.upper()
                if upper_rev in _MARCADORES_SEM_CORRESP:
                    alvo_fam = None
                    alvo_princ = None
                    alvo_add: tuple[str, ...] = ()
                    alvo_classe = ClasseDiagnostico.SEM_CORRESPONDENCIA.value
                else:
                    codigos = _parse_lista_codigos(rev_id_raw)
                    inexistentes = [c for c in codigos if c not in catalogo.entregas_por_id]
                    if inexistentes:
                        erros_validacao.append(
                            f"Linha {num_linha} ({caso_id}): código(s) inexistente(s) no SSOT: {', '.join(inexistentes)}."
                        )
                        continue
                    alvo_princ = codigos[0]
                    alvo_add = tuple(codigos[1:])
                    alvo_fam = catalogo.entregas_por_id[alvo_princ]["id_familia"]
                    if alvo_add:
                        alvo_classe = ClasseDiagnostico.ENTREGA_COMPOSTA.value
                    elif row_classe in _CLASSES_VALIDAS and row_classe not in {
                        ClasseDiagnostico.SEM_CORRESPONDENCIA.value,
                        ClasseDiagnostico.ENTREGA_COMPOSTA.value,
                    }:
                        alvo_classe = row_classe
                    else:
                        alvo_classe = ClasseDiagnostico.CORRESPONDENCIA_DIRETA.value
            else:
                origem = "edicao_direta"
                if row_classe not in _CLASSES_VALIDAS:
                    erros_validacao.append(
                        f"Linha {num_linha} ({caso_id}): classe_diagnostico inválida '{row_classe}'."
                    )
                    continue
                if row_classe == ClasseDiagnostico.SEM_CORRESPONDENCIA.value:
                    alvo_princ = None
                    alvo_add = ()
                    alvo_fam = None
                    alvo_classe = row_classe
                else:
                    codigos_check = ([row_princ] if row_princ else []) + list(row_add)
                    inexistentes = [c for c in codigos_check if c not in catalogo.entregas_por_id]
                    if inexistentes:
                        erros_validacao.append(
                            f"Linha {num_linha} ({caso_id}): código(s) inexistente(s) no SSOT: {', '.join(inexistentes)}."
                        )
                        continue
                    alvo_princ = row_princ
                    alvo_add = row_add
                    if alvo_princ is None:
                        alvo_fam = None
                        alvo_classe = ClasseDiagnostico.SEM_CORRESPONDENCIA.value
                    else:
                        alvo_fam = catalogo.entregas_por_id[alvo_princ]["id_familia"]
                        if alvo_add:
                            alvo_classe = ClasseDiagnostico.ENTREGA_COMPOSTA.value
                        elif row_classe == ClasseDiagnostico.ENTREGA_COMPOSTA.value:
                            erros_validacao.append(
                                f"Linha {num_linha} ({caso_id}): entrega_composta exige ao menos um código em 'ids_entregas_adicionais'."
                            )
                            continue
                        else:
                            alvo_classe = row_classe

            # Verificar se realmente há mudança em relação à base
            if (alvo_fam, alvo_princ, alvo_add, alvo_classe) == (
                base_fam,
                base_princ,
                base_add,
                base_classe,
            ):
                continue

            propostas_por_caso[caso_id].append(
                _PropostaLinha(
                    linha_excel=num_linha,
                    origem_deteccao=origem,
                    familia_alocada=alvo_fam,
                    id_entrega_principal=alvo_princ,
                    ids_entregas_adicionais=alvo_add,
                    classe_diagnostico=alvo_classe,
                    justificativa=rev_just,
                )
            )
    finally:
        wb.close()

    itens_diff: list[ItemDiffExcel] = []
    revisoes_prontas: list[RevisaoHumana] = []
    conflitos: list[ConflitoCasoExcel] = []

    for caso_id in sorted(propostas_por_caso):
        propostas = propostas_por_caso[caso_id]
        assinaturas = {p.assinatura_alvo() for p in propostas}
        linhas_excel = tuple(p.linha_excel for p in propostas)
        if len(assinaturas) > 1:
            descricoes = tuple(sorted({p.descricao_curta() for p in propostas}))
            conflitos.append(
                ConflitoCasoExcel(
                    caso_id=caso_id,
                    linhas_excel=linhas_excel,
                    propostas_divergentes=descricoes,
                )
            )
            continue

        escolhida = propostas[0]
        base = aloc_por_caso[caso_id]
        justificativas_unicas = list(dict.fromkeys(p.justificativa for p in propostas))
        justificativa_final = " | ".join(justificativas_unicas)

        mudancas: list[tuple[str, str | None, str | None]] = []
        if escolhida.familia_alocada != base.familia_alocada:
            mudancas.append(("familia_alocada", base.familia_alocada, escolhida.familia_alocada))
        if escolhida.id_entrega_principal != base.id_entrega_principal:
            mudancas.append(
                ("id_entrega_principal", base.id_entrega_principal, escolhida.id_entrega_principal)
            )
        base_add_str = _serializar_lista(base.ids_entregas_adicionais)
        novo_add_str = _serializar_lista(list(escolhida.ids_entregas_adicionais))
        if novo_add_str != base_add_str:
            mudancas.append(("ids_entregas_adicionais", base_add_str, novo_add_str))
        if escolhida.classe_diagnostico != base.classe_diagnostico.value:
            mudancas.append(
                ("classe_diagnostico", base.classe_diagnostico.value, escolhida.classe_diagnostico)
            )

        for campo, anterior, novo in mudancas:
            itens_diff.append(
                ItemDiffExcel(
                    caso_id=caso_id,
                    campo=campo,
                    valor_anterior=anterior,
                    valor_novo=novo,
                    justificativa=justificativa_final,
                    origem_deteccao=escolhida.origem_deteccao,
                    linhas_excel=linhas_excel,
                )
            )
            revisoes_prontas.append(
                RevisaoHumana(
                    override_id=_gerar_override_id(
                        bloco=bloco,
                        caso_id=caso_id,
                        campo=campo,
                        valor_novo=novo,
                        justificativa=justificativa_final,
                    ),
                    caso_id=caso_id,
                    campo_alterado=campo,
                    valor_anterior=anterior,
                    valor_novo=novo,
                    justificativa=justificativa_final,
                    papel_revisor=papel_revisor,
                )
            )

    casos_revisados = len({item.caso_id for item in itens_diff})
    return ResultadoImportacaoDiff(
        bloco=bloco.lower(),
        aba_lida=aba_escolhida,
        linhas_lidas=linhas_lidas,
        casos_revisados=casos_revisados,
        itens_diff=itens_diff,
        revisoes_prontas=revisoes_prontas,
        conflitos=conflitos,
        erros_validacao=erros_validacao,
        erros_lgpd=erros_lgpd,
    )


def importar_diff_planilha_cgov(
    fonte_xlsx: Path | BinaryIO,
    *,
    bloco: str,
    alocacoes_base: list[AlocacaoSemantica],
    catalogo: CatalogoSSOT,
    caminho_overrides: Path,
    papel_revisor: PapelRevisor = "analista_cgov",
    aba: str | None = None,
    aplicar: bool = False,
) -> ResultadoImportacaoDiff:
    """Extrai o diff e, se aplicar=True e sem violações LGPD, persiste em append-only."""
    resultado = extrair_diff_planilha_cgov(
        fonte_xlsx,
        bloco=bloco,
        alocacoes_base=alocacoes_base,
        catalogo=catalogo,
        papel_revisor=papel_revisor,
        aba=aba,
    )
    if aplicar and not resultado.bloqueado_por_lgpd and resultado.revisoes_prontas:
        inseridos, ignorados = registrar_overrides_em_lote(
            caminho_overrides, resultado.revisoes_prontas
        )
        resultado.aplicado = True
        resultado.inseridos = inseridos
        resultado.ignorados_duplicados = ignorados
    return resultado

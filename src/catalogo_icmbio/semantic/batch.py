"""Exportação/importação de lotes JSONL e preparação de casos consolidados exatos."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from catalogo_icmbio import __version__
from catalogo_icmbio.audit import detectar_confusoes_recorrentes
from catalogo_icmbio.ingest.models_raw import PacoteIngestaoFase1
from catalogo_icmbio.normalize import (
    consolidar_casos_exatos,
    contem_padrao_lgpd,
    normalizar_texto_auxiliar,
)
from catalogo_icmbio.schemas import CasoConsolidado, TipologiaUORG
from catalogo_icmbio.scoring import VERSAO_RUBRICA
from catalogo_icmbio.semantic.cache import CacheSemantico, calcular_hash_caso_consolidado
from catalogo_icmbio.semantic.contracts import (
    VERSAO_PROMPT_PADRAO,
    DecisaoSemanticaBruta,
    LoteSemanticoItem,
)


@dataclass(frozen=True)
class CatalogoSSOT:
    """Visão somente leitura do SSOT em data/catalog/ para validação semântica."""

    versao: str
    entregas_por_id: dict[str, dict[str, str]]
    familias_por_id: dict[str, dict[str, str]]
    de_para_por_bloco_codigo: dict[tuple[str, str], str]
    de_para_por_codigo: dict[str, str]
    de_para_por_bloco_nome: dict[tuple[str, str], str]
    aplicabilidades_por_entrega: dict[str, set[str]]


def carregar_catalogo_ssot(data_catalog_dir: Path) -> CatalogoSSOT:
    """Lê os CSVs canônicos do SSOT em data/catalog/."""
    entregas_por_id: dict[str, dict[str, str]] = {}
    versao = __version__
    with (data_catalog_dir / "entregas.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            entregas_por_id[row["id_entrega"].strip()] = row
            if row.get("versao"):
                versao = row["versao"].strip()

    familias_por_id: dict[str, dict[str, str]] = {}
    with (data_catalog_dir / "familias.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            familias_por_id[row["id_familia"].strip()] = row

    de_para_por_bloco_codigo: dict[tuple[str, str], str] = {}
    de_para_por_codigo: dict[str, str] = {}
    de_para_por_bloco_nome: dict[tuple[str, str], str] = {}
    with (data_catalog_dir / "de_para_legado.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            bloco = row["bloco"].strip().upper()
            cod = row["codigo_legado"].strip().upper()
            nome_norm = normalizar_texto_auxiliar(row.get("nome_legado", ""))
            id_mestre = row["id_entrega_mestre"].strip()
            if cod and id_mestre:
                de_para_por_bloco_codigo[(bloco, cod)] = id_mestre
                de_para_por_codigo.setdefault(cod, id_mestre)
            if nome_norm and id_mestre:
                de_para_por_bloco_nome[(bloco, nome_norm)] = id_mestre

    aplicabilidades_por_entrega: dict[str, set[str]] = {}
    with (data_catalog_dir / "aplicabilidade_uorg.csv").open(
        "r", encoding="utf-8-sig", newline=""
    ) as fh:
        for row in csv.DictReader(fh):
            id_ent = row["id_entrega"].strip()
            tip = row["tipologia_uorg"].strip()
            aplicabilidades_por_entrega.setdefault(id_ent, set()).add(tip)

    return CatalogoSSOT(
        versao=versao,
        entregas_por_id=entregas_por_id,
        familias_por_id=familias_por_id,
        de_para_por_bloco_codigo=de_para_por_bloco_codigo,
        de_para_por_codigo=de_para_por_codigo,
        de_para_por_bloco_nome=de_para_por_bloco_nome,
        aplicabilidades_por_entrega=aplicabilidades_por_entrega,
    )


def preparar_casos_cnpc(
    pacote: PacoteIngestaoFase1,
) -> tuple[int, list[CasoConsolidado]]:
    """Prepara os 389 casos consolidados do CNPC preservando reconciliação 1:1 com 569 registros.

    Como a aba CNPC já chega agrupada por cluster com coluna `quantidade`, cada ocorrência
    é expandida com linha sintética determinística apenas para preservar a contagem 1:1 em
    `consolidar_casos_exatos` (soma das ocorrências = 569 registros).
    """
    registros_expandidos: list[dict[str, Any]] = []
    seq_linha = 0
    for caso in pacote.casos_cnpc:
        qtd = max(1, int(caso.quantidade))
        for _ in range(qtd):
            seq_linha += 1
            registros_expandidos.append(
                {
                    "linha_origem": seq_linha,
                    "nome_entrega": caso.nome_entrega_realizada,
                    "descricao_entrega": caso.descricao_entrega,
                    "unidade_sigla": caso.unidade_sigla,
                }
            )
    casos = consolidar_casos_exatos(registros_expandidos, prefixo_id="CNPC")
    return len(registros_expandidos), casos


def preparar_casos_uc(
    pacote: PacoteIngestaoFase1,
) -> tuple[int, list[CasoConsolidado]]:
    """Consolida os 7.450 registros da UC v5 pela chave exata nome + descrição."""
    registros: list[dict[str, Any]] = []
    for idx, aloc in enumerate(pacote.alocacoes_uc, start=1):
        registros.append(
            {
                "linha_origem": aloc.linha_origem or idx,
                "nome_entrega": aloc.nome_entrega_registrada,
                "descricao_entrega": aloc.descricao_entrega,
                "unidade_sigla": "UC/NGI",
            }
        )
    casos = consolidar_casos_exatos(registros, prefixo_id="UC")
    return len(registros), casos


def exportar_lote_pendente_jsonl(
    casos: list[CasoConsolidado],
    *,
    bloco: Literal["cnpc", "uc", "gr", "sede", "petrvs"],
    tipologia: TipologiaUORG,
    versao_catalogo: str,
    caminho_saida: Path,
    cache: CacheSemantico | None = None,
    versao_rubrica: str = VERSAO_RUBRICA,
    versao_prompt: str = VERSAO_PROMPT_PADRAO,
) -> tuple[int, int]:
    """Exporta em JSONL apenas os casos sem hit no cache (RNF-10).

    Retorna (qtd_exportados, qtd_cache_hits).
    """
    itens: list[LoteSemanticoItem] = []
    hits = 0

    for caso in casos:
        h = calcular_hash_caso_consolidado(caso, tipologia)
        if cache and cache.buscar(h, versao_catalogo, versao_rubrica, versao_prompt) is not None:
            hits += 1
            continue
        alertas = detectar_confusoes_recorrentes(
            f"{caso.nome_original} {caso.descricao_original}"
        )
        itens.append(
            LoteSemanticoItem(
                caso_id=caso.caso_id,
                hash_caso_consolidado=h,
                bloco=bloco,
                tipologia_esperada=tipologia,
                nome_original=caso.nome_original,
                descricao_original=caso.descricao_original,
                qtd_ocorrencias=caso.qtd_ocorrencias,
                unidades_origem=caso.unidades_origem,
                alertas_confusao_detectados=alertas,
                versao_catalogo=versao_catalogo,
                versao_rubrica=versao_rubrica,
                versao_prompt=versao_prompt,
            )
        )

    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    with caminho_saida.open("w", encoding="utf-8") as fh:
        for item in itens:
            fh.write(item.model_dump_json() + "\n")

    return len(itens), hits


def validar_decisao_contra_catalogo(
    decisao: DecisaoSemanticaBruta,
    catalogo: CatalogoSSOT,
) -> None:
    """Valida existência de códigos no SSOT e ausência de vazamento LGPD."""
    for campo, texto in (
        ("evidencias_textuais", decisao.evidencias_textuais),
        ("justificativa", decisao.justificativa),
    ):
        achados = contem_padrao_lgpd(texto)
        if achados:
            raise ValueError(
                f"Violação LGPD na decisão do caso {decisao.caso_id} ({campo}): {', '.join(achados)}"
            )

    if decisao.id_entrega_principal is not None:
        if decisao.id_entrega_principal not in catalogo.entregas_por_id:
            raise ValueError(
                f"Código principal inexistente no SSOT ({decisao.caso_id}): {decisao.id_entrega_principal}"
            )
    for cod_add in decisao.ids_entregas_adicionais:
        if cod_add not in catalogo.entregas_por_id:
            raise ValueError(
                f"Código adicional inexistente no SSOT ({decisao.caso_id}): {cod_add}"
            )
    if decisao.familia_alocada is not None:
        if decisao.familia_alocada not in catalogo.familias_por_id:
            raise ValueError(
                f"Família inexistente no SSOT ({decisao.caso_id}): {decisao.familia_alocada}"
            )


def importar_respostas_jsonl(
    caminho_jsonl: Path,
    catalogo: CatalogoSSOT,
) -> dict[str, DecisaoSemanticaBruta]:
    """Lê e valida um arquivo JSONL de respostas semânticas contra Pydantic, SSOT e LGPD."""
    decisoes: dict[str, DecisaoSemanticaBruta] = {}
    for num, linha in enumerate(caminho_jsonl.read_text(encoding="utf-8").splitlines(), start=1):
        linha = linha.strip()
        if not linha:
            continue
        decisao = DecisaoSemanticaBruta.model_validate_json(linha)
        validar_decisao_contra_catalogo(decisao, catalogo)
        if decisao.caso_id in decisoes:
            raise ValueError(f"Linha {num}: caso_id duplicado no lote de respostas: {decisao.caso_id}")
        decisoes[decisao.caso_id] = decisao
    return decisoes

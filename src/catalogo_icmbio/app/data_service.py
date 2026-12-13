"""Serviço de leitura, indexação e filtragem rápida (< 2s) para o app local CGOV."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import openpyxl

from catalogo_icmbio import __version__
from catalogo_icmbio.audit import detectar_confusoes_recorrentes
from catalogo_icmbio.export.cgov_xlsx import carregar_alocacoes_jsonl
from catalogo_icmbio.normalize import normalizar_texto_auxiliar
from catalogo_icmbio.overrides import aplicar_overrides, carregar_overrides
from catalogo_icmbio.schemas import AlocacaoSemantica, RevisaoHumana, TipologiaUORG


@dataclass(frozen=True)
class BaseCatalogoApp:
    """Índice em memória do SSOT (data/catalog/) para consulta sub-segundo."""

    versao: str
    entregas: list[dict[str, str]]
    entregas_por_id: dict[str, dict[str, str]]
    familias_por_id: dict[str, dict[str, str]]
    aplicabilidades_por_entrega: dict[str, list[str]]
    vinculos_ri_por_entrega: dict[str, list[dict[str, str]]]
    de_para_por_entrega: dict[str, list[dict[str, str]]]
    processos_cv_disponiveis: list[str]
    texto_busca_por_id: dict[str, str]


@dataclass(frozen=True)
class ItemCuradoriaAlocacao:
    """Visão consolidada de um caso de alocação para inspeção e curadoria HITL."""

    caso_id: str
    bloco: str
    qtd_ocorrencias: int
    unidades_origem: str
    nome_original: str
    descricao_original: str
    alocacao: AlocacaoSemantica
    alertas_confusao: tuple[str, ...]
    historico_overrides: tuple[RevisaoHumana, ...]


def carregar_base_catalogo(data_catalog_dir: Path) -> BaseCatalogoApp:
    """Carrega e indexa os 5 CSVs do SSOT em memória."""
    familias_por_id: dict[str, dict[str, str]] = {}
    with (data_catalog_dir / "familias.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            familias_por_id[row["id_familia"].strip()] = {k: (v or "").strip() for k, v in row.items()}

    entregas: list[dict[str, str]] = []
    entregas_por_id: dict[str, dict[str, str]] = {}
    versao = __version__
    processos_cv: set[str] = set()
    with (data_catalog_dir / "entregas.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            limpo = {k: (v or "").strip() for k, v in row.items()}
            eid = limpo["id_entrega"]
            entregas.append(limpo)
            entregas_por_id[eid] = limpo
            if limpo.get("versao"):
                versao = limpo["versao"]
            if limpo.get("proc_id_cv"):
                processos_cv.add(limpo["proc_id_cv"])

    aplic_map: dict[str, list[str]] = defaultdict(list)
    with (data_catalog_dir / "aplicabilidade_uorg.csv").open(
        "r", encoding="utf-8-sig", newline=""
    ) as fh:
        for row in csv.DictReader(fh):
            eid = row["id_entrega"].strip()
            tip = row["tipologia_uorg"].strip()
            if tip and tip not in aplic_map[eid]:
                aplic_map[eid].append(tip)

    ri_map: dict[str, list[dict[str, str]]] = defaultdict(list)
    with (data_catalog_dir / "vinculos_ri.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            limpo = {k: (v or "").strip() for k, v in row.items()}
            ri_map[limpo["id_entrega"]].append(limpo)

    de_para_map: dict[str, list[dict[str, str]]] = defaultdict(list)
    with (data_catalog_dir / "de_para_legado.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            limpo = {k: (v or "").strip() for k, v in row.items()}
            de_para_map[limpo["id_entrega_mestre"]].append(limpo)

    texto_busca_por_id: dict[str, str] = {}
    for ent in entregas:
        eid = ent["id_entrega"]
        fam_nome = familias_por_id.get(ent.get("id_familia", ""), {}).get("nome", "")
        ri_txt = " ".join(v.get("dispositivo_ri", "") for v in ri_map.get(eid, []))
        leg_txt = " ".join(
            f"{d.get('codigo_legado', '')} {d.get('nome_legado', '')}"
            for d in de_para_map.get(eid, [])
        )
        composto = " ".join(
            [
                eid,
                ent.get("id_familia", ""),
                fam_nome,
                ent.get("nome_padronizado", ""),
                ent.get("descricao", ""),
                ent.get("proc_id_cv", ""),
                ent.get("codigos_legados", ""),
                ri_txt,
                leg_txt,
            ]
        )
        texto_busca_por_id[eid] = normalizar_texto_auxiliar(composto)

    return BaseCatalogoApp(
        versao=versao,
        entregas=entregas,
        entregas_por_id=entregas_por_id,
        familias_por_id=familias_por_id,
        aplicabilidades_por_entrega=dict(aplic_map),
        vinculos_ri_por_entrega=dict(ri_map),
        de_para_por_entrega=dict(de_para_map),
        processos_cv_disponiveis=sorted(processos_cv),
        texto_busca_por_id=texto_busca_por_id,
    )


def filtrar_entregas(
    base: BaseCatalogoApp,
    *,
    tipologia: str | None = None,
    familia: str | None = None,
    proc_id_cv: str | None = None,
    status_carta: str | None = None,
    somente_candidatos_carta: bool = False,
    busca: str = "",
) -> list[dict[str, str]]:
    """Filtra o Catálogo Mestre combinando critérios estruturais e busca textual normalizada."""
    termos = [t for t in normalizar_texto_auxiliar(busca).split() if t]
    resultado: list[dict[str, str]] = []

    for ent in base.entregas:
        eid = ent["id_entrega"]
        if tipologia and tipologia not in base.aplicabilidades_por_entrega.get(eid, []):
            continue
        if familia and ent.get("id_familia") != familia:
            continue
        if proc_id_cv:
            if proc_id_cv == "__SEM_CV__":
                if ent.get("proc_id_cv"):
                    continue
            elif ent.get("proc_id_cv") != proc_id_cv:
                continue
        if status_carta and ent.get("status_carta") != status_carta:
            continue
        if somente_candidatos_carta and ent.get("candidato_carta_servicos", "").lower() != "true":
            continue
        if termos:
            haystack = base.texto_busca_por_id.get(eid, "")
            if not all(t in haystack for t in termos):
                continue
        resultado.append(ent)

    return resultado


def _ler_metadados_casos_xlsx(caminho_xlsx: Path) -> dict[str, dict[str, Any]]:
    """Lê nome/descrição/unidades/qtd da aba Casos_unicos do Excel CGOV (rápido e sem dados pessoais)."""
    if not caminho_xlsx.exists():
        return {}
    wb = openpyxl.load_workbook(caminho_xlsx, read_only=True, data_only=True)
    try:
        if "Casos_unicos" not in wb.sheetnames:
            return {}
        ws = wb["Casos_unicos"]
        rows = ws.iter_rows(values_only=True)
        headers = next(rows, None)
        if not headers:
            return {}
        idx = {str(h or "").strip().lower(): i for i, h in enumerate(headers)}
        saida: dict[str, dict[str, Any]] = {}
        for row in rows:
            cid = str(row[idx["caso_id"]] or "").strip() if "caso_id" in idx else ""
            if not cid:
                continue
            qtd_raw = row[idx["qtd_ocorrencias"]] if "qtd_ocorrencias" in idx else 1
            try:
                qtd = int(qtd_raw or 1)
            except (TypeError, ValueError):
                qtd = 1
            saida[cid] = {
                "qtd_ocorrencias": qtd,
                "unidades_origem": str(row[idx["unidades_origem"]] or "").strip()
                if "unidades_origem" in idx
                else "",
                "nome_original": str(row[idx["nome_original"]] or "").strip()
                if "nome_original" in idx
                else "",
                "descricao_original": str(row[idx["descricao_original"]] or "").strip()
                if "descricao_original" in idx
                else "",
            }
        return saida
    finally:
        wb.close()


def carregar_itens_curadoria(
    *,
    bloco: str,
    data_out_dir: Path,
    caminho_overrides: Path,
) -> list[ItemCuradoriaAlocacao]:
    """Carrega alocações do bloco, aplica overrides mais recentes e anexa texto original dos casos."""
    arq_jsonl = data_out_dir / "auditoria" / f"alocacoes_{bloco}.jsonl"
    if not arq_jsonl.exists():
        return []

    alocacoes_base = carregar_alocacoes_jsonl(arq_jsonl)
    revisoes = carregar_overrides(caminho_overrides)
    alocacoes_atuais, _ = aplicar_overrides(alocacoes_base, revisoes)

    revisoes_por_caso: dict[str, list[RevisaoHumana]] = defaultdict(list)
    for rev in sorted(revisoes, key=lambda r: (r.data_revisao, r.override_id)):
        revisoes_por_caso[rev.caso_id].append(rev)

    meta_casos = _ler_metadados_casos_xlsx(
        data_out_dir / "export" / "cgov" / f"alocacao_{bloco}_padrao_cgov.xlsx"
    )

    itens: list[ItemCuradoriaAlocacao] = []
    for aloc in alocacoes_atuais:
        meta = meta_casos.get(aloc.caso_id, {})
        nome = meta.get("nome_original", "")
        desc = meta.get("descricao_original", "")
        alertas = tuple(detectar_confusoes_recorrentes(f"{nome} {desc}")) if (nome or desc) else ()
        itens.append(
            ItemCuradoriaAlocacao(
                caso_id=aloc.caso_id,
                bloco=bloco,
                qtd_ocorrencias=int(meta.get("qtd_ocorrencias", 1)),
                unidades_origem=str(meta.get("unidades_origem", "")),
                nome_original=nome,
                descricao_original=desc,
                alocacao=aloc,
                alertas_confusao=alertas,
                historico_overrides=tuple(revisoes_por_caso.get(aloc.caso_id, [])),
            )
        )
    return itens


def filtrar_itens_curadoria(
    itens: list[ItemCuradoriaAlocacao],
    *,
    faixa_certeza: str | None = None,
    classe_diagnostico: str | None = None,
    origem_decisao: str | None = None,
    somente_com_alertas: bool = False,
    busca: str = "",
) -> list[ItemCuradoriaAlocacao]:
    """Filtra casos de alocação para priorizar curadoria humana."""
    termos = [t for t in normalizar_texto_auxiliar(busca).split() if t]
    saida: list[ItemCuradoriaAlocacao] = []

    for item in itens:
        aloc = item.alocacao
        if faixa_certeza and aloc.faixa_certeza.value != faixa_certeza:
            continue
        if classe_diagnostico and aloc.classe_diagnostico.value != classe_diagnostico:
            continue
        if origem_decisao and aloc.origem_decisao != origem_decisao:
            continue
        if somente_com_alertas and not item.alertas_confusao:
            continue
        if termos:
            texto = normalizar_texto_auxiliar(
                " ".join(
                    [
                        item.caso_id,
                        item.unidades_origem,
                        item.nome_original,
                        item.descricao_original,
                        aloc.id_entrega_principal or "",
                        aloc.familia_alocada or "",
                        aloc.justificativa,
                    ]
                )
            )
            if not all(t in texto for t in termos):
                continue
        saida.append(item)

    return saida


def calcular_resumo_governanca(
    base: BaseCatalogoApp,
    caminho_overrides: Path,
) -> dict[str, Any]:
    """Calcula indicadores consolidados de cobertura RI (8 tipologias), CV/DFT, Carta e overrides."""
    por_tipologia: dict[str, int] = {t.value: 0 for t in TipologiaUORG}
    for eid, tips in base.aplicabilidades_por_entrega.items():
        if eid not in base.entregas_por_id:
            continue
        for t in tips:
            if t in por_tipologia:
                por_tipologia[t] += 1

    por_status_carta = Counter(ent.get("status_carta", "nao_aplicavel") for ent in base.entregas)
    com_cv = sum(1 for ent in base.entregas if ent.get("proc_id_cv"))
    com_dft = sum(1 for ent in base.entregas if ent.get("entrega_dft_associada"))
    candidatos_carta = sum(
        1 for ent in base.entregas if ent.get("candidato_carta_servicos", "").lower() == "true"
    )
    revisoes = carregar_overrides(caminho_overrides)

    return {
        "versao": base.versao,
        "total_familias": len(base.familias_por_id),
        "total_entregas": len(base.entregas),
        "total_aplicabilidades": sum(len(v) for v in base.aplicabilidades_por_entrega.values()),
        "total_vinculos_ri": sum(len(v) for v in base.vinculos_ri_por_entrega.values()),
        "tipologias_cobertas": sum(1 for v in por_tipologia.values() if v > 0),
        "por_tipologia": por_tipologia,
        "com_proc_id_cv": com_cv,
        "com_dft": com_dft,
        "candidatos_carta": candidatos_carta,
        "por_status_carta": dict(por_status_carta),
        "total_overrides": len(revisoes),
        "casos_com_override": len({r.caso_id for r in revisoes}),
        "revisoes_recentes": list(
            reversed(sorted(revisoes, key=lambda r: (r.data_revisao, r.override_id))[-25:])
        ),
    }

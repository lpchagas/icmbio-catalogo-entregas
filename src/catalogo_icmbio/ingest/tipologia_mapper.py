"""Mapeamento determinístico para as 8 tipologias organizacionais da Portaria ICMBio nº 5.592/2025."""

from __future__ import annotations

import re

from catalogo_icmbio.normalize import normalizar_texto_auxiliar
from catalogo_icmbio.schemas import TipologiaUORG

_RE_ARTIGO = re.compile(r"\bart\.?\s*(\d+)", re.IGNORECASE)

_SIGLAS_SECCIONAIS = {
    "PRESID",
    "GABIN",
    "CGA",
    "DPL",
    "DAI",
    "PFE",
    "CORREG",
    "AUDIT",
    "OUV",
    "CGGE",
    "CGOV",
    "DPAE",
    "DINFI",
    "CGCOM",
    "CE",
    "ETICA",
    "ASSESSORIA",
}


def extrair_numeros_artigos(referencia_ri: str | None) -> list[int]:
    """Extrai números de artigos da Portaria nº 5.592/2025 citados em uma referência."""
    if not referencia_ri:
        return []
    return sorted({int(m.group(1)) for m in _RE_ARTIGO.finditer(referencia_ri)})


def extrair_dispositivos_individuais(referencia_ri: str | None) -> list[str]:
    """Separa referências compostas por ';' em dispositivos individuais limpos."""
    if not referencia_ri:
        return []
    partes = [p.strip() for p in re.split(r"[;\n]+", referencia_ri) if p.strip()]
    return partes


def mapear_tipologias_por_artigos(artigos: list[int]) -> list[TipologiaUORG]:
    """Deriva tipologias do RI estritamente a partir das faixas de artigos da Portaria nº 5.592/2025."""
    encontradas: list[TipologiaUORG] = []

    def _add(t: TipologiaUORG) -> None:
        if t not in encontradas:
            encontradas.append(t)

    for art in artigos:
        if 2 <= art <= 7:
            _add(TipologiaUORG.SEDE_DIRETORIAS)
        elif art in (8, 9):
            _add(TipologiaUORG.CNPC_BASES)
        elif art in (10, 11, 12):
            _add(TipologiaUORG.GR_DAS_SAT)
        elif art in (13, 14, 15):
            _add(TipologiaUORG.COAGR_DILOC_SEFIN)
        elif art in (16, 17):
            _add(TipologiaUORG.CT_SAP_CT)
        elif art in (18, 19, 20):
            _add(TipologiaUORG.UC_NGI_BASES)
        elif 21 <= art <= 41:
            _add(TipologiaUORG.SEDE_PRESIDENCIA_SECCIONAIS)
        elif (62 <= art <= 66) or art == 190:
            _add(TipologiaUORG.ACADEBIO)
        elif art >= 42:
            _add(TipologiaUORG.SEDE_DIRETORIAS)
    return encontradas


def mapear_tipologias_gr(uorg: str, referencia_ri: str = "") -> list[TipologiaUORG]:
    """Mapeia coluna UORG da planilha de GRs/Equalizador para as tipologias regionais do RI."""
    norm = normalizar_texto_auxiliar(uorg)
    res: list[TipologiaUORG] = []

    def _add(t: TipologiaUORG) -> None:
        if t not in res:
            res.append(t)

    if "coagr" in norm or "diloc" in norm or "sefin" in norm:
        _add(TipologiaUORG.COAGR_DILOC_SEFIN)
    if "ct" in norm.split() or "sap" in norm:
        _add(TipologiaUORG.CT_SAP_CT)
    if any(tok in norm.split() for tok in ("gr", "das", "sat")):
        _add(TipologiaUORG.GR_DAS_SAT)

    for t in mapear_tipologias_por_artigos(extrair_numeros_artigos(referencia_ri)):
        if t in (
            TipologiaUORG.GR_DAS_SAT,
            TipologiaUORG.COAGR_DILOC_SEFIN,
            TipologiaUORG.CT_SAP_CT,
        ):
            _add(t)

    return res or [TipologiaUORG.GR_DAS_SAT]


def mapear_tipologias_cnpc(unidades_previstas: str, referencia_ri: str = "") -> list[TipologiaUORG]:
    """Distingue ACADEBio, CNPC/Bases e Diretorias/Sede dentro do bloco CNPC v4."""
    norm = normalizar_texto_auxiliar(unidades_previstas)
    res: list[TipologiaUORG] = []

    def _add(t: TipologiaUORG) -> None:
        if t not in res:
            res.append(t)

    if "acadebio" in norm:
        _add(TipologiaUORG.ACADEBIO)
    if any(
        k in norm
        for k in (
            "cnpc",
            "bav",
            "base avancada",
            "cbc",
            "cecav",
            "cemave",
            "cenap",
            "cepam",
            "cepene",
            "cepnor",
            "cepsul",
            "cepta",
            "cma",
            "cnpt",
            "cpb",
            "ran",
            "tamar",
        )
    ):
        _add(TipologiaUORG.CNPC_BASES)
    if "div " in norm or "divisao" in norm or "cotat" in norm:
        # Só adiciona SEDE_DIRETORIAS se houver menção a divisões fora da ACADEBio
        sem_acadebio = norm.replace("acadebio div", "")
        if "div " in sem_acadebio or "cotat" in sem_acadebio:
            _add(TipologiaUORG.SEDE_DIRETORIAS)

    for t in mapear_tipologias_por_artigos(extrair_numeros_artigos(referencia_ri)):
        _add(t)

    return res or [TipologiaUORG.CNPC_BASES]


def mapear_tipologias_uc(aplicabilidade: str = "", referencia_ri: str = "") -> list[TipologiaUORG]:
    """Mapeia entregas do bloco UC/NGI v5 para UC_NGI_BASES (e eventuais artigos correlatos)."""
    res = [TipologiaUORG.UC_NGI_BASES]
    for t in mapear_tipologias_por_artigos(extrair_numeros_artigos(referencia_ri)):
        if t not in res and t == TipologiaUORG.UC_NGI_BASES:
            res.append(t)
    return res


def mapear_tipologias_sede(
    uorgs_aplicaveis: str,
    uorg_nome_ri: str = "",
    referencia_ri: str = "",
) -> list[TipologiaUORG]:
    """Distingue SEDE_PRESIDENCIA_SECCIONAIS, SEDE_DIRETORIAS e ACADEBIO no bloco Sede v4."""
    res: list[TipologiaUORG] = []

    def _add(t: TipologiaUORG) -> None:
        if t not in res:
            res.append(t)

    for t in mapear_tipologias_por_artigos(extrair_numeros_artigos(referencia_ri)):
        if t in (
            TipologiaUORG.SEDE_PRESIDENCIA_SECCIONAIS,
            TipologiaUORG.SEDE_DIRETORIAS,
            TipologiaUORG.ACADEBIO,
        ):
            _add(t)

    siglas = {s.strip().upper() for s in re.split(r"[;,\s/]+", uorgs_aplicaveis) if s.strip()}
    norm_uorg = normalizar_texto_auxiliar(f"{uorgs_aplicaveis} {uorg_nome_ri}")

    if "acadebio" in norm_uorg:
        _add(TipologiaUORG.ACADEBIO)
    if siglas & _SIGLAS_SECCIONAIS or any(
        k in norm_uorg
        for k in (
            "gabinete",
            "procuradoria",
            "corregedoria",
            "auditoria",
            "ouvidoria",
            "etica",
            "comunicacao",
            "governanca",
        )
    ):
        _add(TipologiaUORG.SEDE_PRESIDENCIA_SECCIONAIS)
    if any(
        s.startswith(("DI", "CG", "CO")) and s not in _SIGLAS_SECCIONAIS
        for s in siglas
    ):
        _add(TipologiaUORG.SEDE_DIRETORIAS)

    return res or [TipologiaUORG.SEDE_DIRETORIAS]

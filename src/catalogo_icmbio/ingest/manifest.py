"""Verificação de integridade SHA-256 dos insumos em data/raw/ (RF-01)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class VerificacaoArquivo:
    caminho: Path
    existe: bool
    sha256_esperado: str | None
    sha256_atual: str | None
    integro: bool
    observacao: str = ""


def calcular_sha256(path: Path) -> str:
    """Calcula hash SHA-256 em streaming sem modificar o arquivo."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def carregar_mapa_manifesto(manifesto_path: Path) -> dict[Path, str]:
    """Lê MANIFESTO_SHA256.json e retorna mapa {destino_resolvido: sha256}."""
    if not manifesto_path.exists():
        return {}
    dados = json.loads(manifesto_path.read_text(encoding="utf-8"))
    mapa: dict[Path, str] = {}
    for item in dados.get("arquivos", []):
        destino = item.get("destino")
        sha = item.get("sha256")
        if destino and sha:
            mapa[Path(destino).resolve()] = str(sha).lower()
    return mapa


def verificar_arquivos_manifesto(
    arquivos: list[Path],
    manifesto_path: Path,
) -> list[VerificacaoArquivo]:
    """Verifica existência e integridade SHA-256 de uma lista de insumos."""
    mapa = carregar_mapa_manifesto(manifesto_path)
    resultados: list[VerificacaoArquivo] = []

    for arq in arquivos:
        resolvido = arq.resolve()
        if not arq.exists():
            resultados.append(
                VerificacaoArquivo(
                    caminho=arq,
                    existe=False,
                    sha256_esperado=mapa.get(resolvido),
                    sha256_atual=None,
                    integro=False,
                    observacao="Arquivo ausente em data/raw/",
                )
            )
            continue

        sha_atual = calcular_sha256(arq)
        sha_esperado = mapa.get(resolvido)
        if sha_esperado is None:
            resultados.append(
                VerificacaoArquivo(
                    caminho=arq,
                    existe=True,
                    sha256_esperado=None,
                    sha256_atual=sha_atual,
                    integro=True,
                    observacao="Arquivo novo ainda não registrado no MANIFESTO_SHA256.json",
                )
            )
        else:
            ok = sha_atual.lower() == sha_esperado.lower()
            resultados.append(
                VerificacaoArquivo(
                    caminho=arq,
                    existe=True,
                    sha256_esperado=sha_esperado,
                    sha256_atual=sha_atual,
                    integro=ok,
                    observacao="OK" if ok else "Hash SHA-256 divergente do manifesto",
                )
            )
    return resultados

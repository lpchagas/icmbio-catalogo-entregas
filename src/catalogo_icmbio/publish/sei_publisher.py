"""Publicador controlado e auditado de produtos finais para pastas de processo SEI (ADR-001)."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal

from catalogo_icmbio import ARQUIVO_DIAGNOSTICO_UNIFICACAO, ARQUIVO_VISAO_PGD_GRS, ROTULO_VERSAO
from catalogo_icmbio.config import ProjectPaths
from catalogo_icmbio.export.xlsx_writer import validar_workbook_xlsx
from catalogo_icmbio.ingest.manifest import calcular_sha256
from catalogo_icmbio.normalize import contem_padrao_lgpd

StatusItemPublicacao = Literal[
    "novo",
    "ja_publicado_identico",
    "conflito_existente",
    "origem_ausente",
]

ProcessoDestinoSEI = Literal["SEI_02070.012071_2026-02", "SEI_02070.009248_2026-85"]


@dataclass(frozen=True)
class ItemPublicacaoSEI:
    """Mapeamento auditável de um artefato validado para sua pasta SEI."""

    processo_sei: ProcessoDestinoSEI
    categoria: str
    origem: Path
    destino: Path
    tamanho_bytes: int
    sha256_origem: str | None
    sha256_destino: str | None
    status: StatusItemPublicacao


@dataclass
class ResultadoPublicacaoSEI:
    """Resultado do planejamento (dry-run) ou execução (--apply) da publicação SEI."""

    versao: str
    gerado_em: str
    itens: list[ItemPublicacaoSEI] = field(default_factory=list)
    violacoes_lgpd: list[str] = field(default_factory=list)
    erros_validacao: list[str] = field(default_factory=list)
    aplicado: bool = False
    copiados: int = 0
    ignorados_identicos: int = 0
    bloqueados_conflito: int = 0
    caminho_manifesto: Path | None = None

    @property
    def ausentes(self) -> list[ItemPublicacaoSEI]:
        return [it for it in self.itens if it.status == "origem_ausente"]

    @property
    def conflitos(self) -> list[ItemPublicacaoSEI]:
        return [it for it in self.itens if it.status == "conflito_existente"]

    @property
    def bloqueado_por_lgpd(self) -> bool:
        return len(self.violacoes_lgpd) > 0

    @property
    def pronto_para_aplicar(self) -> bool:
        return not self.bloqueado_por_lgpd and not self.erros_validacao and not self.ausentes


def _mapa_artefatos_sei(
    paths: ProjectPaths, versao: str
) -> list[tuple[ProcessoDestinoSEI, str, Path, Path]]:
    """Define a lista canônica de produtos validados e seus destinos SEI (ADR-001)."""
    dest_catalogo = paths.sei_catalogo_dir / "produtos" / versao
    dest_carta = paths.sei_carta_dir / "trabalho" / f"d8_{versao}"

    return [
        # Processo principal: 02070.012071/2026-02 (Catálogo de Produtos e Serviços)
        (
            "SEI_02070.012071_2026-02",
            "planilha_cgov",
            paths.data_out / "export" / "cgov" / "alocacao_cnpc_padrao_cgov.xlsx",
            dest_catalogo / "alocacao_cnpc_padrao_cgov.xlsx",
        ),
        (
            "SEI_02070.012071_2026-02",
            "planilha_cgov",
            paths.data_out / "export" / "cgov" / "alocacao_uc_padrao_cgov.xlsx",
            dest_catalogo / "alocacao_uc_padrao_cgov.xlsx",
        ),
        (
            "SEI_02070.012071_2026-02",
            "visao_pgd_gr",
            paths.data_out / "export" / "pgd_gr" / ARQUIVO_VISAO_PGD_GRS,
            dest_catalogo / ARQUIVO_VISAO_PGD_GRS,
        ),
        (
            "SEI_02070.012071_2026-02",
            "visao_pgd_gr",
            paths.data_out / "export" / "pgd_gr" / "resumo_visao_pgd_grs.md",
            dest_catalogo / "resumo_visao_pgd_grs.md",
        ),
        (
            "SEI_02070.012071_2026-02",
            "cadeia_valor_dft",
            paths.data_out / "export" / "cv_dft" / "extrato_cadeia_valor_dft.xlsx",
            dest_catalogo / "extrato_cadeia_valor_dft.xlsx",
        ),
        (
            "SEI_02070.012071_2026-02",
            "cadeia_valor_dft",
            paths.data_out / "export" / "cv_dft" / "extrato_cadeia_valor_dft.csv",
            dest_catalogo / "extrato_cadeia_valor_dft.csv",
        ),
        (
            "SEI_02070.012071_2026-02",
            "cadeia_valor_dft",
            paths.data_out / "export" / "cv_dft" / "resumo_cadeia_valor_dft.md",
            dest_catalogo / "resumo_cadeia_valor_dft.md",
        ),
        (
            "SEI_02070.012071_2026-02",
            "cadernos_decisao",
            paths.data_out / "decisoes" / ARQUIVO_DIAGNOSTICO_UNIFICACAO,
            dest_catalogo / "decisoes" / ARQUIVO_DIAGNOSTICO_UNIFICACAO,
        ),
        (
            "SEI_02070.012071_2026-02",
            "cadernos_decisao",
            paths.data_out / "decisoes" / "D1_caderno_decisao_CNPC_36_casos.md",
            dest_catalogo / "decisoes" / "D1_caderno_decisao_CNPC_36_casos.md",
        ),
        (
            "SEI_02070.012071_2026-02",
            "cadernos_decisao",
            paths.data_out / "decisoes" / "D2_caderno_decisao_UC_v5_propostas.md",
            dest_catalogo / "decisoes" / "D2_caderno_decisao_UC_v5_propostas.md",
        ),
        (
            "SEI_02070.012071_2026-02",
            "cadernos_decisao",
            paths.data_out / "decisoes" / "D3_caderno_decisao_Sede_fechamento.md",
            dest_catalogo / "decisoes" / "D3_caderno_decisao_Sede_fechamento.md",
        ),
        (
            "SEI_02070.012071_2026-02",
            "cadernos_decisao",
            paths.data_out / "decisoes" / "D4_caderno_decisao_Equalizador_184_itens.md",
            dest_catalogo / "decisoes" / "D4_caderno_decisao_Equalizador_184_itens.md",
        ),
        (
            "SEI_02070.012071_2026-02",
            "auditoria",
            paths.data_out / "auditoria" / "auditoria_reconciliacao_cnpc.md",
            dest_catalogo / "auditoria" / "auditoria_reconciliacao_cnpc.md",
        ),
        (
            "SEI_02070.012071_2026-02",
            "auditoria",
            paths.data_out / "auditoria" / "auditoria_reconciliacao_uc.md",
            dest_catalogo / "auditoria" / "auditoria_reconciliacao_uc.md",
        ),
        # Processo correlato: 02070.009248/2026-85 (Carta de Serviços — D8)
        (
            "SEI_02070.009248_2026-85",
            "carta_servicos_d8",
            paths.data_out / "export" / "carta_servicos" / "ponte_carta_servicos_d8.xlsx",
            dest_carta / "ponte_carta_servicos_d8.xlsx",
        ),
        (
            "SEI_02070.009248_2026-85",
            "carta_servicos_d8",
            paths.data_out / "export" / "carta_servicos" / "candidatos_carta.csv",
            dest_carta / "candidatos_carta.csv",
        ),
        (
            "SEI_02070.009248_2026-85",
            "carta_servicos_d8",
            paths.data_out / "export" / "carta_servicos" / "fichas_minimas_carta.csv",
            dest_carta / "fichas_minimas_carta.csv",
        ),
        (
            "SEI_02070.009248_2026-85",
            "carta_servicos_d8",
            paths.data_out / "export" / "carta_servicos" / "caderno_d8_carta_servicos_sei.md",
            dest_carta / "caderno_d8_carta_servicos_sei.md",
        ),
    ]


def _validar_artefato_antes_publicar(origem: Path) -> tuple[list[str], list[str]]:
    """Valida LGPD e fórmulas (para .xlsx) antes de autorizar publicação SEI."""
    violacoes_lgpd: list[str] = []
    erros_validacao: list[str] = []
    sufixo = origem.suffix.lower()

    if sufixo == ".xlsx":
        val = validar_workbook_xlsx(origem)
        if val.violacoes_lgpd:
            violacoes_lgpd.extend(f"{origem.name}: {v}" for v in val.violacoes_lgpd)
        if val.erros:
            erros_validacao.extend(f"{origem.name}: {e}" for e in val.erros)
    elif sufixo in {".md", ".csv", ".txt", ".json"}:
        texto = origem.read_text(encoding="utf-8", errors="replace")
        achados = contem_padrao_lgpd(texto)
        if achados:
            violacoes_lgpd.append(f"{origem.name}: padrões LGPD detectados ({', '.join(achados)})")

    return violacoes_lgpd, erros_validacao


def planejar_publicacao_sei(
    paths: ProjectPaths,
    *,
    versao: str = ROTULO_VERSAO,
    validar_conteudo: bool = True,
) -> ResultadoPublicacaoSEI:
    """Constrói o plano de publicação (dry-run) com SHA-256, status e guarda LGPD."""
    resultado = ResultadoPublicacaoSEI(
        versao=versao,
        gerado_em=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )

    for processo_sei, categoria, origem, destino in _mapa_artefatos_sei(paths, versao):
        if not origem.exists():
            resultado.itens.append(
                ItemPublicacaoSEI(
                    processo_sei=processo_sei,
                    categoria=categoria,
                    origem=origem,
                    destino=destino,
                    tamanho_bytes=0,
                    sha256_origem=None,
                    sha256_destino=calcular_sha256(destino) if destino.exists() else None,
                    status="origem_ausente",
                )
            )
            continue

        sha_orig = calcular_sha256(origem)
        tam = origem.stat().st_size
        if destino.exists():
            sha_dest = calcular_sha256(destino)
            status: StatusItemPublicacao = (
                "ja_publicado_identico" if sha_dest == sha_orig else "conflito_existente"
            )
        else:
            sha_dest = None
            status = "novo"

        if validar_conteudo:
            v_lgpd, e_val = _validar_artefato_antes_publicar(origem)
            resultado.violacoes_lgpd.extend(v_lgpd)
            resultado.erros_validacao.extend(e_val)

        resultado.itens.append(
            ItemPublicacaoSEI(
                processo_sei=processo_sei,
                categoria=categoria,
                origem=origem,
                destino=destino,
                tamanho_bytes=tam,
                sha256_origem=sha_orig,
                sha256_destino=sha_dest,
                status=status,
            )
        )

    return resultado


def executar_publicacao_sei(
    paths: ProjectPaths,
    *,
    versao: str = ROTULO_VERSAO,
    aplicar: bool = False,
    sobrescrever: bool = False,
    validar_conteudo: bool = True,
) -> ResultadoPublicacaoSEI:
    """Executa dry-run (padrão) ou cópia controlada com verificação SHA-256 pós-cópia e manifesto."""
    resultado = planejar_publicacao_sei(
        paths, versao=versao, validar_conteudo=validar_conteudo
    )
    if not aplicar:
        return resultado

    if resultado.bloqueado_por_lgpd:
        raise ValueError(
            f"Publicação SEI bloqueada por violação LGPD: {resultado.violacoes_lgpd[:3]}"
        )
    if resultado.erros_validacao:
        raise ValueError(
            f"Publicação SEI bloqueada por erro de validação: {resultado.erros_validacao[:3]}"
        )
    if resultado.ausentes:
        nomes = [it.origem.name for it in resultado.ausentes]
        raise FileNotFoundError(
            f"Artefatos ausentes em data/out/ (execute 'catalogo export all' antes): {nomes}"
        )

    copiados = 0
    ignorados = 0
    bloqueados = 0
    registros_manifesto: list[dict[str, object]] = []

    for it in resultado.itens:
        if it.status == "ja_publicado_identico":
            ignorados += 1
            acao = "ignorado_identico"
        elif it.status == "conflito_existente" and not sobrescrever:
            bloqueados += 1
            acao = "bloqueado_conflito"
        else:
            it.destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(it.origem, it.destino)
            sha_pos = calcular_sha256(it.destino)
            if sha_pos != it.sha256_origem:
                raise RuntimeError(
                    f"Falha de integridade SHA-256 pós-cópia para {it.destino.name}: "
                    f"esperado {it.sha256_origem}, obtido {sha_pos}"
                )
            copiados += 1
            acao = "sobrescrito" if it.status == "conflito_existente" else "copiado"

        registros_manifesto.append(
            {
                "processo_sei": it.processo_sei,
                "categoria": it.categoria,
                "arquivo": it.origem.name,
                "origem": str(it.origem),
                "destino": str(it.destino),
                "tamanho_bytes": it.tamanho_bytes,
                "sha256": it.sha256_origem,
                "acao": acao,
            }
        )

    manifesto_dir = paths.data_out / "publish"
    manifesto_dir.mkdir(parents=True, exist_ok=True)
    caminho_manifesto = manifesto_dir / f"MANIFESTO_PUBLICACAO_SEI_{versao}.json"
    payload = {
        "versao": versao,
        "publicado_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_itens": len(resultado.itens),
        "copiados": copiados,
        "ignorados_identicos": ignorados,
        "bloqueados_conflito": bloqueados,
        "itens": registros_manifesto,
    }
    caminho_manifesto.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    resultado.aplicado = True
    resultado.copiados = copiados
    resultado.ignorados_identicos = ignorados
    resultado.bloqueados_conflito = bloqueados
    resultado.caminho_manifesto = caminho_manifesto
    return resultado

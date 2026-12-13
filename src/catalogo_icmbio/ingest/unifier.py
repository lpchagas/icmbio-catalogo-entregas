"""Consolidador da Fase 1: gera SSOT em data/catalog/ e cadernos de decisão D1–D4."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from catalogo_icmbio import ARQUIVO_DIAGNOSTICO_UNIFICACAO, ROTULO_VERSAO, __version__
from catalogo_icmbio.audit import verificar_lgpd_em_textos
from catalogo_icmbio.ingest.models_raw import PacoteIngestaoFase1
from catalogo_icmbio.ingest.tipologia_mapper import (
    extrair_dispositivos_individuais,
    extrair_numeros_artigos,
    mapear_tipologias_cnpc,
    mapear_tipologias_gr,
    mapear_tipologias_sede,
    mapear_tipologias_uc,
)
from catalogo_icmbio.normalize import normalizar_texto_auxiliar
from catalogo_icmbio.schemas import (
    DestinatarioTipo,
    EntregaMestre,
    Familia,
    StatusCarta,
    StatusHomologacao,
    TipologiaUORG,
)

# 12 Famílias Canônicas Unificadas do Catálogo Mestre
FAMILIAS_CANONICAS: list[Familia] = [
    Familia(
        id_familia="FAM-ADM",
        nome="Administração, logística, infraestrutura e apoio institucional",
        escopo="Gestão administrativa, documental, logística, patrimonial, de contratos, infraestrutura, obras e apoio operacional às unidades.",
        exemplos=["Contrato administrativo gerido", "Gestão logística realizada"],
        exclusoes=["Fiscalização ambiental", "Licenciamento ambiental"],
    ),
    Familia(
        id_familia="FAM-FIN",
        nome="Orçamento, finanças, arrecadação e recursos externos",
        escopo="Planejamento e execução orçamentária e financeira, arrecadação, compensação ambiental e gestão de projetos com recursos externos.",
        exemplos=["Monitoramento da execução orçamentária realizado"],
        exclusoes=["Gestão de contratos de logística sem foco financeiro"],
    ),
    Familia(
        id_familia="FAM-GOV",
        nome="Governança, estratégia, controle, integridade e relações institucionais",
        escopo="Governança institucional, planejamento estratégico, gestão de riscos, integridade, auditoria, correição, ouvidoria, assessoria jurídica, parlamentar e internacional.",
        exemplos=["Demanda parlamentar instruída ou respondida"],
        exclusoes=["Operação de campo em UCs"],
    ),
    Familia(
        id_familia="FAM-PES",
        nome="Gestão de pessoas e educação corporativa (ACADEBio)",
        escopo="Desenvolvimento de pessoas, carreiras, cadastro funcional, capacitação, trilhas formativas, eventos pedagógicos e EaD.",
        exemplos=["Ação de capacitação executada", "Curso EaD ofertado"],
        exclusoes=["Educação ambiental para público externo"],
    ),
    Familia(
        id_familia="FAM-TIC",
        nome="Tecnologia da informação, dados e comunicação institucional",
        escopo="Sistemas de informação, infraestrutura de TI, gestão da informação institucional, dados abertos e comunicação social.",
        exemplos=["Sistema institucional mantido", "Matéria institucional publicada"],
        exclusoes=["Publicação técnico-científica de pesquisa"],
    ),
    Familia(
        id_familia="FAM-PLG",
        nome="Planejamento, criação e consolidação territorial de UCs",
        escopo="Criação de UCs, planos de manejo, planos operacionais, planejamento integrado de NGIs e regularização fundiária.",
        exemplos=["Plano operacional da UC/NGI elaborado", "Regularização fundiária instruída"],
        exclusoes=["Plano de Manejo Integrado do Fogo (FAM-MIF)"],
    ),
    Familia(
        id_familia="FAM-CON",
        nome="Conservação, manejo e recuperação da biodiversidade",
        escopo="Planos de Ação Nacional (PAN), avaliação do risco de extinção, manejo de espécies, restauração ecológica e conservação de habitats.",
        exemplos=["Ação de conservação de espécie executada"],
        exclusoes=["Monitoramento territorial de ilícitos"],
    ),
    Familia(
        id_familia="FAM-PCI",
        nome="Pesquisa, monitoramento da biodiversidade e informação técnico-científica",
        escopo="Pesquisa científica, Programa Monitora, coleções biológicas, bases de dados científicos, autorizações SISBIO e difusão científica.",
        exemplos=["Monitoramento da biodiversidade executado"],
        exclusoes=["Comunicação social corporativa"],
    ),
    Familia(
        id_familia="FAM-PRO",
        nome="Proteção, fiscalização ambiental e emergências ambientais",
        escopo="Fiscalização ambiental, inteligência, prevenção e controle de ilícitos, julgamento de autos de infração e resposta a emergências/vigilância em saúde.",
        exemplos=["Ação de fiscalização ambiental executada"],
        exclusoes=["Fiscalização administrativa de contratos"],
    ),
    Familia(
        id_familia="FAM-MIF",
        nome="Manejo integrado do fogo",
        escopo="Elaboração e execução de PMIF, prevenção, queima prescrita, contratação/gestão de brigadas e combate a incêndios florestais.",
        exemplos=["Ação de prevenção e combate a incêndios executada"],
        exclusoes=["Plano de Manejo geral da UC"],
    ),
    Familia(
        id_familia="FAM-IMP",
        nome="Avaliação de impactos, licenciamento, autorizações e ordenamento",
        escopo="Subsídio técnico ao licenciamento ambiental, avaliação de impactos, autorizações diretas, compensação e ordenamento territorial.",
        exemplos=["Subsídio técnico ao licenciamento ambiental prestado"],
        exclusoes=["Autorizações estritamente internas de RH/logística"],
    ),
    Familia(
        id_familia="FAM-SOC",
        nome="Uso público, sociobiodiversidade, gestão participativa e negócios",
        escopo="Visitação, turismo, concessões, negócios florestais, bioeconomia, povos e comunidades tradicionais, conselhos gestores, voluntariado e educação ambiental.",
        exemplos=["Termo de Compromisso formalizado", "Conselho gestor apoiado"],
        exclusoes=["Capacitação interna de servidores"],
    ),
]


def mapear_familia_canonica(
    familia_legada: str,
    nome_entrega: str = "",
    macro_ou_processo: str = "",
    cg: str = "",
) -> str:
    """Mapeia família/macroentrega legada de qualquer bloco para um dos 12 IDs FAM-*."""
    texto = normalizar_texto_auxiliar(f"{familia_legada} {macro_ou_processo} {nome_entrega} {cg}")
    fam_norm = normalizar_texto_auxiliar(familia_legada)

    # 1. Regras diretas por família legada explícita
    if "fogo" in fam_norm or "mif" in fam_norm or "incendio" in texto:
        return "FAM-MIF"
    if any(k in fam_norm for k in ("protecao", "fiscalizacao", "emergencia", "vigilancia")):
        return "FAM-PRO"
    if any(k in fam_norm for k in ("impacto", "licenciamento", "autorizac")):
        return "FAM-IMP"
    if any(
        k in fam_norm
        for k in (
            "uso publico",
            "visitacao",
            "bioeconomia",
            "sociobiodiversidade",
            "socioambiental",
            "participacao",
            "gestao participativa",
            "povos",
        )
    ):
        return "FAM-SOC"
    if any(k in fam_norm for k in ("pesquisa", "monitoramento da biodiversidade", "tecnico cientifica")):
        return "FAM-PCI"
    if any(k in fam_norm for k in ("conservacao", "especies", "recuperacao da biodiversidade")):
        return "FAM-CON"
    if any(k in fam_norm for k in ("planejamento", "criacao", "consolidacao territorial", "fundiaria")):
        if "recursos externos" in fam_norm:
            return "FAM-FIN"
        if "projetos" in fam_norm and "parcerias" in fam_norm:
            return "FAM-GOV"
        return "FAM-PLG"
    if any(k in fam_norm for k in ("financas", "arrecadacao", "orcament", "recursos externos")):
        return "FAM-FIN"
    if any(k in fam_norm for k in ("pessoas", "carreira", "educacao corporativa", "capacitacao")):
        return "FAM-PES"
    if any(k in fam_norm for k in ("tecnologia da informacao", "comunicacao", "informacao institucional")):
        return "FAM-TIC"
    if any(
        k in fam_norm
        for k in (
            "governanca",
            "controle",
            "relacoes institucionais",
            "desenvolvimento institucional",
            "assessoramento tecnico",
        )
    ):
        return "FAM-GOV"
    if any(k in fam_norm for k in ("administracao", "administrativa", "logistica")):
        return "FAM-ADM"

    # 2. Fallback por texto da entrega / macroentrega / CG (especialmente GRs e UC sem família)
    if any(k in texto for k in ("fogo", "incendio", "brigada", "pmif")):
        return "FAM-MIF"
    if any(k in texto for k in ("orcament", "financeir", "arrecadacao", "cgfin", "compensacao ambiental")):
        return "FAM-FIN"
    if any(k in texto for k in ("pessoas", "pessoal", "capacitacao", "acadebio", "cggp", "cgcap")):
        return "FAM-PES"
    if any(k in texto for k in ("tecnologia da informacao", "sistema", "comunicacao", "cgti", "cgcom")):
        return "FAM-TIC"
    if any(
        k in texto
        for k in (
            "fiscalizacao ambiental",
            "ilicito",
            "auto de infracao",
            "emergencia ambiental",
            "cgpro",
            "protecao",
        )
    ):
        return "FAM-PRO"
    if any(k in texto for k in ("licenciamento", "impacto ambiental", "sisbio", "autorizacao")):
        return "FAM-IMP"
    if any(
        k in texto
        for k in (
            "visitacao",
            "uso publico",
            "concessao",
            "conselho",
            "voluntariado",
            "socioambiental",
            "comunidade",
            "termo de compromisso",
            "negocios",
            "sociobiodiversidade",
        )
    ):
        return "FAM-SOC"
    if any(k in texto for k in ("pesquisa", "monitora", "cientific", "coleta de dados biologicos")):
        return "FAM-PCI"
    if any(k in texto for k in ("especie", "pan ", "restauracao", "conservacao da biodiversidade")):
        return "FAM-CON"
    if any(k in texto for k in ("plano de manejo", "fundiaria", "territorial", "criacao de uc", "ngi")):
        return "FAM-PLG"
    if any(
        k in texto
        for k in (
            "auditoria",
            "corregedoria",
            "ouvidoria",
            "governanca",
            "planejamento estrategico",
            "pgd",
            "risco",
            "integridade",
            "juridic",
            "parlamentar",
        )
    ):
        return "FAM-GOV"
    return "FAM-ADM"


def _inferir_natureza(tipo: str, natureza: str, tipo_item: str = "") -> str:
    txt = normalizar_texto_auxiliar(f"{tipo} {natureza} {tipo_item}")
    if "servico" in txt:
        return "servico"
    if "resultado" in txt:
        return "resultado"
    if "estado" in txt:
        return "estado_verificavel"
    return "produto"


def _inferir_destinatario_e_carta(
    destinatario_raw: str,
    nome: str,
    descricao: str,
    id_familia: str,
) -> tuple[DestinatarioTipo, bool, StatusCarta]:
    txt = normalizar_texto_auxiliar(f"{destinatario_raw} {nome} {descricao}")
    if any(
        k in txt
        for k in (
            "cidadao",
            "visitante",
            "usuario",
            "publico externo",
            "sociedade",
            "pesquisador",
            "empreendedor",
            "licenciamento",
            "sisbio",
            "ouvidoria",
            "sic",
            "acesso a informacao",
            "visitacao",
            "autorizacao",
            "voluntariado",
        )
    ):
        return DestinatarioTipo.EXTERNO_CIDADAO, True, StatusCarta.CANDIDATO
    if any(k in txt for k in ("orgao", "parlamentar", "ministerio", "mpf", "tcu", "cgu", "ibama")):
        return DestinatarioTipo.EXTERNO_ORGAO, False, StatusCarta.NAO_APLICAVEL
    if id_familia in ("FAM-IMP", "FAM-SOC") and any(
        k in txt for k in ("termo de compromisso", "concessao", "permissao", "servicos ambientais")
    ):
        return DestinatarioTipo.MISTO, True, StatusCarta.CANDIDATO
    return DestinatarioTipo.INTERNO, False, StatusCarta.NAO_APLICAVEL


@dataclass
class ResultadoUnificacaoFase1:
    total_familias: int
    total_entregas_mestre: int
    total_linhas_legadas_mapeadas: int
    total_deduplicacoes_entre_blocos: int
    total_aplicabilidades: int
    total_vinculos_ri: int
    tipologias_cobertas: list[str]
    arquivos_gerados: list[Path]


def _escrever_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def construir_ssot_e_cadernos(
    pacote: PacoteIngestaoFase1,
    data_catalog_dir: Path,
    data_out_dir: Path,
) -> ResultadoUnificacaoFase1:
    """Constrói o SSOT em data/catalog/ e cadernos D1–D4 em data/out/decisoes/."""
    # Índice da Cadeia de Valor por proc_id_norm e por nome normalizado do processo
    cv_por_id_norm = {p.proc_id_norm: p for p in pacote.cadeia_valor if p.proc_id_norm}
    cv_por_nome = {normalizar_texto_auxiliar(p.processo): p for p in pacote.cadeia_valor}

    # Acumulador de entregas unificadas por chave exata de nome normalizado
    # (NUNCA fuzzy: apenas igualdade exata após normalização auxiliar)
    acumulador: dict[str, dict[str, Any]] = {}
    registros_legados: list[dict[str, Any]] = []
    aplicabilidades_raw: list[dict[str, Any]] = []
    vinculos_ri_raw: list[dict[str, Any]] = []

    def _registrar_item(
        *,
        bloco: str,
        codigo_legado: str,
        familia_legada: str,
        nome_padronizado: str,
        descricao: str,
        unidade_medida: str,
        natureza: str,
        proc_id_cv: str | None,
        entrega_dft: str | None,
        tipologias: list[TipologiaUORG],
        detalhe_uorg: str,
        referencia_ri: str,
        destinatario_raw: str = "",
        macro_ou_processo: str = "",
        cg: str = "",
        observacao_legado: str = "",
    ) -> None:
        chave = normalizar_texto_auxiliar(nome_padronizado)
        id_fam = mapear_familia_canonica(familia_legada, nome_padronizado, macro_ou_processo, cg)
        dest_tipo, cand_carta, status_carta = _inferir_destinatario_e_carta(
            destinatario_raw, nome_padronizado, descricao, id_fam
        )

        if chave not in acumulador:
            acumulador[chave] = {
                "id_familia": id_fam,
                "nome_padronizado": nome_padronizado.strip(),
                "descricao": (descricao.strip() if len(descricao.strip()) >= 10 else f"Entrega padronizada: {nome_padronizado.strip()}."),
                "unidade_medida": unidade_medida.strip() if len(unidade_medida.strip()) >= 2 else "unidade",
                "natureza": natureza,
                "proc_id_cv": proc_id_cv,
                "entrega_dft_associada": entrega_dft or None,
                "tipologias": list(tipologias),
                "destinatario_tipo": dest_tipo,
                "candidato_carta_servicos": cand_carta,
                "status_carta": status_carta,
                "codigos_legados": [f"{bloco}:{codigo_legado}"],
                "blocos": [bloco],
            }
        else:
            item = acumulador[chave]
            if len(descricao.strip()) > len(item["descricao"]):
                item["descricao"] = descricao.strip()
            if not item["proc_id_cv"] and proc_id_cv:
                item["proc_id_cv"] = proc_id_cv
            if not item["entrega_dft_associada"] and entrega_dft:
                item["entrega_dft_associada"] = entrega_dft
            for t in tipologias:
                if t not in item["tipologias"]:
                    item["tipologias"].append(t)
            if cand_carta and not item["candidato_carta_servicos"]:
                item["destinatario_tipo"] = dest_tipo
                item["candidato_carta_servicos"] = True
                item["status_carta"] = StatusCarta.CANDIDATO
            tag_cod = f"{bloco}:{codigo_legado}"
            if tag_cod not in item["codigos_legados"]:
                item["codigos_legados"].append(tag_cod)
            if bloco not in item["blocos"]:
                item["blocos"].append(bloco)

        registros_legados.append(
            {
                "chave": chave,
                "bloco": bloco,
                "codigo_legado": codigo_legado,
                "familia_legada": familia_legada,
                "nome_legado": nome_padronizado.strip(),
                "observacao": observacao_legado,
            }
        )
        for t in tipologias:
            aplicabilidades_raw.append(
                {
                    "chave": chave,
                    "tipologia_uorg": t.value,
                    "bloco_origem": bloco,
                    "detalhe_uorg": detalhe_uorg,
                }
            )
        for disp in extrair_dispositivos_individuais(referencia_ri):
            arts = extrair_numeros_artigos(disp)
            for t in tipologias:
                vinculos_ri_raw.append(
                    {
                        "chave": chave,
                        "dispositivo_ri": disp,
                        "artigos": ";".join(str(a) for a in arts),
                        "tipologia_aplicavel": t.value,
                        "bloco_origem": bloco,
                    }
                )

    # 1. Sede v4 (166 entregas)
    for e in pacote.entregas_sede:
        cv_match = cv_por_id_norm.get(e.proc_id_norm) or cv_por_nome.get(
            normalizar_texto_auxiliar(e.processo_cv)
        )
        proc_id_final = cv_match.proc_id if cv_match else (e.proc_id or None)
        tips = mapear_tipologias_sede(e.uorgs_aplicaveis, e.uorg_nome_ri, e.referencia_ri)
        desc = (
            f"Entrega de Sede vinculada ao processo '{e.processo_cv}' ({e.origem_fundamentacao})."
            if e.processo_cv
            else f"Entrega padronizada da Sede: {e.entrega_padronizada}."
        )
        _registrar_item(
            bloco="SEDE_V4",
            codigo_legado=e.id_entrega,
            familia_legada=e.familia,
            nome_padronizado=e.entrega_padronizada,
            descricao=desc,
            unidade_medida=e.unidade_medida or "unidade",
            natureza=_inferir_natureza("", ""),
            proc_id_cv=proc_id_final,
            entrega_dft=e.entrega_dft_associada or None,
            tipologias=tips,
            detalhe_uorg=e.uorgs_aplicaveis or e.uorg_nome_ri,
            referencia_ri=e.referencia_ri,
            macro_ou_processo=e.processo_cv,
            observacao_legado=e.origem_fundamentacao,
        )

    # 2. CNPC v4 (101 entregas — inclui ACADEBio e CNPC/Bases)
    for e in pacote.entregas_cnpc:
        tips = mapear_tipologias_cnpc(e.unidades_previstas, e.referencia_ri)
        desc = e.descricao or e.texto_ri_consolidado or f"Entrega padronizada CNPC/ACADEBio: {e.entrega_padronizada}."
        _registrar_item(
            bloco="CNPC_V4",
            codigo_legado=e.id_entrega,
            familia_legada=e.familia,
            nome_padronizado=e.entrega_padronizada,
            descricao=desc,
            unidade_medida="unidade",
            natureza=_inferir_natureza("", ""),
            proc_id_cv=None,
            entrega_dft=None,
            tipologias=tips,
            detalhe_uorg=e.unidades_previstas[:180],
            referencia_ri=e.referencia_ri,
            observacao_legado=f"qtd_alocacoes={e.qtd_alocacoes}",
        )

    # Complemento formal dos 4 itens da UC v5 sem ID original (Recomendação nº 6 / promoção v1.0.0)
    # Referências verificadas contra Portaria ICMBio nº 5.592/2025 (Arts. 18 e 19)
    complemento_rec06_uc_v5: dict[str, dict[str, str]] = {
        "UC-V5-SEMID-016": {
            "natureza": "produto",
            "referencia_ri": "Art. 18, § 1º, V; Art. 18, § 1º, VIII; Art. 19, § 1º, V; Art. 19, § 1º, VIII",
            "descricao": (
                "Compreende a execução de reuniões participativas comunitárias, protocolos de consulta "
                "e construção conjunta de acordos de compatibilização de usos em Unidades de Conservação e NGIs."
            ),
        },
        "UC-V5-SEMID-040": {
            "natureza": "resultado",
            "referencia_ri": "Art. 18, § 1º, X; Art. 19, § 1º, X",
            "descricao": (
                "Execução das atividades de gestão administrativa no âmbito da Unidade de Conservação "
                "ou do Núcleo de Gestão Integrada."
            ),
        },
        "UC-V5-SEMID-041": {
            "natureza": "resultado",
            "referencia_ri": "Art. 18, § 1º, X; Art. 19, § 1º, X",
            "descricao": (
                "Execução das atividades de planejamento e gestão orçamentária no âmbito da Unidade de "
                "Conservação ou do Núcleo de Gestão Integrada."
            ),
        },
        "UC-V5-SEMID-042": {
            "natureza": "resultado",
            "referencia_ri": "Art. 18, § 1º, X; Art. 19, § 1º, X",
            "descricao": (
                "Execução das atividades de gestão logística de bens, frota, infraestrutura e serviços "
                "de apoio no âmbito da Unidade de Conservação ou do Núcleo de Gestão Integrada."
            ),
        },
    }

    # 3. UC v5 (49 entregas — 45 com ID + 4 complementadas na promoção v1.0.0 / Recomendação nº 6)
    for e in pacote.entregas_uc:
        cv_match = cv_por_nome.get(normalizar_texto_auxiliar(e.processo))
        proc_id_final = cv_match.proc_id if cv_match else None
        comp = complemento_rec06_uc_v5.get(e.id_entrega)
        ref_ri_final = comp["referencia_ri"] if comp else e.referencia_ri
        tips = mapear_tipologias_uc(e.aplicabilidade, ref_ri_final)
        obs = (
            "Complementado na promoção v1.0.0 (Recomendação nº 6)"
            if comp
            else ("Sem id_entrega na UC v5 (código provisório gerado)" if e.id_original_vazio else e.tipo_item)
        )
        _registrar_item(
            bloco=f"UC_{pacote.versao_uc_utilizada.upper()}",
            codigo_legado=e.id_entrega,
            familia_legada=e.familia,
            nome_padronizado=e.entrega_padronizada,
            descricao=comp["descricao"]
            if comp
            else (e.descricao or e.observacao_aplicacao or f"Entrega de UC/NGI: {e.entrega_padronizada}."),
            unidade_medida=e.unidade_medida or "unidade",
            natureza=comp["natureza"] if comp else _inferir_natureza(e.tipo, e.natureza, e.tipo_item),
            proc_id_cv=proc_id_final,
            entrega_dft=None,
            tipologias=tips,
            detalhe_uorg=e.aplicabilidade or "UCs e NGIs",
            referencia_ri=ref_ri_final,
            macro_ou_processo=e.processo,
            observacao_legado=obs,
        )

    # 4. GRs v4 (184 entregas)
    for e in pacote.entregas_gr:
        tips = mapear_tipologias_gr(e.uorg, e.referencia_ri)
        _registrar_item(
            bloco="GR_V4",
            codigo_legado=e.codigo_legado,
            familia_legada="",
            nome_padronizado=e.entrega_padronizada,
            descricao=e.descricao or f"Entrega regional ({e.uorg}): {e.entrega_padronizada}.",
            unidade_medida="unidade",
            natureza=_inferir_natureza(e.tipo, ""),
            proc_id_cv=None,
            entrega_dft=None,
            tipologias=tips,
            detalhe_uorg=e.uorg,
            referencia_ri=e.referencia_ri,
            destinatario_raw=e.destinatario,
            macro_ou_processo=f"{e.macroentrega} {e.macroentrega_sede_ref}",
            cg=e.cg_responsavel,
            observacao_legado=f"uorg={e.uorg}; cobertura={e.cobertura}; petrvs={e.qtd_petrvs}",
        )

    # 5. Equalizador (184 itens — registrados no De-Para e unificados quando chave exata coincide)
    for e in pacote.equalizador:
        tips = mapear_tipologias_gr(e.uorg)
        _registrar_item(
            bloco="EQUALIZADOR",
            codigo_legado=e.codigo_legado,
            familia_legada="",
            nome_padronizado=e.entrega_gr,
            descricao=f"Entrega do Equalizador DFT-PETRVS ({e.uorg}): {e.entrega_gr}.",
            unidade_medida="unidade",
            natureza="produto",
            proc_id_cv=None,
            entrega_dft=None,
            tipologias=tips,
            detalhe_uorg=e.uorg,
            referencia_ri="",
            macro_ou_processo=f"{e.macroentrega_gr} {e.macroentrega_sede_ref}",
            cg=e.cg,
            observacao_legado=f"uorg={e.uorg}; cg={e.cg}",
        )

    # Atribuir códigos agnósticos ENT-<FAM>-<SEQ> ordenados de forma determinística
    seq_por_familia: Counter[str] = Counter()
    chave_para_id: dict[str, str] = {}
    entregas_validadas: list[EntregaMestre] = []

    chaves_ordenadas = sorted(
        acumulador.keys(),
        key=lambda k: (acumulador[k]["id_familia"], k),
    )

    for chave in chaves_ordenadas:
        item = acumulador[chave]
        id_fam = item["id_familia"]
        sigla_fam = id_fam.split("-", 1)[1]
        seq_por_familia[id_fam] += 1
        id_entrega = f"ENT-{sigla_fam}-{seq_por_familia[id_fam]:03d}"
        chave_para_id[chave] = id_entrega

        tipologias_item = list(item["tipologias"])
        # Deliberação D1 (29/11/2026): estender aplicabilidade de Voluntariado (ENT-SOC-004) a CNPC_BASES
        if id_entrega == "ENT-SOC-004" and TipologiaUORG.CNPC_BASES not in tipologias_item:
            tipologias_item.append(TipologiaUORG.CNPC_BASES)
            tipologias_item.sort(key=lambda t: t.value)

        modelo = EntregaMestre(
            id_entrega=id_entrega,
            id_familia=id_fam,
            nome_padronizado=item["nome_padronizado"],
            descricao=item["descricao"],
            unidade_medida=item["unidade_medida"],
            natureza=item["natureza"],
            proc_id_cv=item["proc_id_cv"],
            entrega_dft_associada=item["entrega_dft_associada"],
            tipologias_aplicaveis=tipologias_item,
            destinatario_tipo=item["destinatario_tipo"],
            candidato_carta_servicos=item["candidato_carta_servicos"],
            status_carta=item["status_carta"],
            status_homologacao=StatusHomologacao.CONSOLIDADA_CGOV,
            codigos_legados=item["codigos_legados"],
            versao=__version__,
        )
        entregas_validadas.append(modelo)

    # Deduplicar tabelas auxiliares M:N
    aplicabilidades_unicas: list[dict[str, str]] = []
    vistos_apl: set[tuple[str, str, str]] = set()
    for a in aplicabilidades_raw:
        id_ent = chave_para_id[a["chave"]]
        k = (id_ent, a["tipologia_uorg"], a["bloco_origem"])
        if k not in vistos_apl:
            vistos_apl.add(k)
            aplicabilidades_unicas.append(
                {
                    "id_entrega": id_ent,
                    "tipologia_uorg": a["tipologia_uorg"],
                    "bloco_origem": a["bloco_origem"],
                    "detalhe_uorg": a["detalhe_uorg"],
                }
            )
    # Deliberação D1 (29/11/2026): registrar aplicabilidade M:N de ENT-SOC-004 para CNPC_BASES
    if any(e.id_entrega == "ENT-SOC-004" for e in entregas_validadas):
        k_d1 = ("ENT-SOC-004", TipologiaUORG.CNPC_BASES.value, "DELIBERACAO_D1")
        if k_d1 not in vistos_apl:
            vistos_apl.add(k_d1)
            aplicabilidades_unicas.append(
                {
                    "id_entrega": "ENT-SOC-004",
                    "tipologia_uorg": TipologiaUORG.CNPC_BASES.value,
                    "bloco_origem": "DELIBERACAO_D1",
                    "detalhe_uorg": "CNPC / Bases Avançadas (Deliberação D1 — 29/11/2026)",
                }
            )
    aplicabilidades_unicas.sort(key=lambda x: (x["id_entrega"], x["tipologia_uorg"], x["bloco_origem"]))

    vinculos_unicos: list[dict[str, str]] = []
    vistos_ri: set[tuple[str, str, str]] = set()
    for v in vinculos_ri_raw:
        id_ent = chave_para_id[v["chave"]]
        k = (id_ent, v["dispositivo_ri"], v["tipologia_aplicavel"])
        if k not in vistos_ri:
            vistos_ri.add(k)
            vinculos_unicos.append(
                {
                    "id_entrega": id_ent,
                    "dispositivo_ri": v["dispositivo_ri"],
                    "artigos": v["artigos"],
                    "tipologia_aplicavel": v["tipologia_aplicavel"],
                    "bloco_origem": v["bloco_origem"],
                }
            )
    vinculos_unicos.sort(key=lambda x: (x["id_entrega"], x["dispositivo_ri"], x["tipologia_aplicavel"]))

    de_para_rows = [
        {
            "bloco": r["bloco"],
            "codigo_legado": r["codigo_legado"],
            "familia_legada": r["familia_legada"],
            "nome_legado": r["nome_legado"],
            "id_entrega_mestre": chave_para_id[r["chave"]],
            "observacao": r["observacao"],
        }
        for r in registros_legados
    ]

    # Verificação LGPD antes de gravar qualquer arquivo
    textos_auditoria = [e.nome_padronizado for e in entregas_validadas] + [
        e.descricao for e in entregas_validadas
    ]
    violacoes_lgpd = verificar_lgpd_em_textos(textos_auditoria)
    if violacoes_lgpd:
        raise ValueError(f"Violação LGPD detectada antes de gravar SSOT: {violacoes_lgpd[:5]}")

    # Gravar os 5 CSVs do SSOT em data/catalog/
    f_familias = data_catalog_dir / "familias.csv"
    f_entregas = data_catalog_dir / "entregas.csv"
    f_aplic = data_catalog_dir / "aplicabilidade_uorg.csv"
    f_vinculos = data_catalog_dir / "vinculos_ri.csv"
    f_de_para = data_catalog_dir / "de_para_legado.csv"

    _escrever_csv(
        f_familias,
        ["id_familia", "nome", "escopo", "exemplos", "exclusoes"],
        [
            {
                "id_familia": fam.id_familia,
                "nome": fam.nome,
                "escopo": fam.escopo,
                "exemplos": "; ".join(fam.exemplos),
                "exclusoes": "; ".join(fam.exclusoes),
            }
            for fam in FAMILIAS_CANONICAS
        ],
    )

    _escrever_csv(
        f_entregas,
        [
            "id_entrega",
            "id_familia",
            "nome_padronizado",
            "descricao",
            "unidade_medida",
            "natureza",
            "proc_id_cv",
            "entrega_dft_associada",
            "tipologias_aplicaveis",
            "destinatario_tipo",
            "candidato_carta_servicos",
            "status_carta",
            "status_homologacao",
            "codigos_legados",
            "versao",
        ],
        [
            {
                "id_entrega": e.id_entrega,
                "id_familia": e.id_familia,
                "nome_padronizado": e.nome_padronizado,
                "descricao": e.descricao,
                "unidade_medida": e.unidade_medida,
                "natureza": e.natureza,
                "proc_id_cv": e.proc_id_cv or "",
                "entrega_dft_associada": e.entrega_dft_associada or "",
                "tipologias_aplicaveis": ";".join(t.value for t in e.tipologias_aplicaveis),
                "destinatario_tipo": e.destinatario_tipo.value,
                "candidato_carta_servicos": str(e.candidato_carta_servicos),
                "status_carta": e.status_carta.value,
                "status_homologacao": e.status_homologacao.value,
                "codigos_legados": ";".join(e.codigos_legados),
                "versao": e.versao,
            }
            for e in entregas_validadas
        ],
    )

    _escrever_csv(
        f_aplic,
        ["id_entrega", "tipologia_uorg", "bloco_origem", "detalhe_uorg"],
        aplicabilidades_unicas,
    )
    _escrever_csv(
        f_vinculos,
        ["id_entrega", "dispositivo_ri", "artigos", "tipologia_aplicavel", "bloco_origem"],
        vinculos_unicos,
    )
    _escrever_csv(
        f_de_para,
        ["bloco", "codigo_legado", "familia_legada", "nome_legado", "id_entrega_mestre", "observacao"],
        de_para_rows,
    )

    # Gerar diagnóstico e cadernos D1–D4 em data/out/decisoes/
    decisoes_dir = data_out_dir / "decisoes"
    decisoes_dir.mkdir(parents=True, exist_ok=True)

    dedup_count = len(registros_legados) - len(entregas_validadas)
    tipologias_cobertas = sorted({a["tipologia_uorg"] for a in aplicabilidades_unicas})

    f_diag = decisoes_dir / ARQUIVO_DIAGNOSTICO_UNIFICACAO
    f_d1 = decisoes_dir / "D1_caderno_decisao_CNPC_36_casos.md"
    f_d2 = decisoes_dir / "D2_caderno_decisao_UC_v5_propostas.md"
    f_d3 = decisoes_dir / "D3_caderno_decisao_Sede_fechamento.md"
    f_d4 = decisoes_dir / "D4_caderno_decisao_Equalizador_184_itens.md"

    _gerar_diagnostico_md(
        f_diag,
        pacote,
        entregas_validadas,
        aplicabilidades_unicas,
        vinculos_unicos,
        de_para_rows,
        dedup_count,
    )
    _gerar_caderno_d1(f_d1, pacote)
    _gerar_caderno_d2(f_d2, pacote)
    _gerar_caderno_d3(f_d3, pacote, cv_por_id_norm, cv_por_nome)
    _gerar_caderno_d4(f_d4, pacote)

    return ResultadoUnificacaoFase1(
        total_familias=len(FAMILIAS_CANONICAS),
        total_entregas_mestre=len(entregas_validadas),
        total_linhas_legadas_mapeadas=len(de_para_rows),
        total_deduplicacoes_entre_blocos=dedup_count,
        total_aplicabilidades=len(aplicabilidades_unicas),
        total_vinculos_ri=len(vinculos_unicos),
        tipologias_cobertas=tipologias_cobertas,
        arquivos_gerados=[f_familias, f_entregas, f_aplic, f_vinculos, f_de_para, f_diag, f_d1, f_d2, f_d3, f_d4],
    )


def _gerar_diagnostico_md(
    path: Path,
    pacote: PacoteIngestaoFase1,
    entregas: list[EntregaMestre],
    aplicabilidades: list[dict[str, str]],
    vinculos_ri: list[dict[str, str]],
    de_para: list[dict[str, str]],
    dedup_count: int,
) -> None:
    por_bloco = Counter(r["bloco"] for r in de_para)
    por_tipologia = Counter(a["tipologia_uorg"] for a in aplicabilidades)
    por_familia = Counter(e.id_familia for e in entregas)
    candidatos_carta = sum(1 for e in entregas if e.candidato_carta_servicos)
    com_cv = sum(1 for e in entregas if e.proc_id_cv)

    linhas = [
        f"# Diagnóstico de Unificação — Catálogo Mestre `{ROTULO_VERSAO}` (Fase 1)",
        "",
        f"- **Versão UC utilizada:** `{pacote.versao_uc_utilizada}`",
        f"- **Famílias canônicas:** `{len(FAMILIAS_CANONICAS)}`",
        f"- **Entregas Mestre únicas (`ENT-<FAM>-<SEQ>`):** `{len(entregas)}`",
        f"- **Linhas legadas mapeadas em `de_para_legado.csv`:** `{len(de_para)}`",
        f"- **Deduplicações exatas entre blocos (sem fuzzy):** `{dedup_count}`",
        f"- **Vínculos M:N de aplicabilidade (`aplicabilidade_uorg.csv`):** `{len(aplicabilidades)}`",
        f"- **Vínculos M:N com o RI (`vinculos_ri.csv`):** `{len(vinculos_ri)}`",
        f"- **Entregas vinculadas à Cadeia de Valor (`proc_id_cv`):** `{com_cv}`",
        f"- **Candidatos preliminares à Carta de Serviços (*candidato ≠ serviço*):** `{candidatos_carta}`",
        "",
        "## 1. Volumetria por Bloco-Fonte",
        "| Bloco | Registros no De-Para |",
        "|---|---:|",
    ]
    for bloco, qtd in sorted(por_bloco.items()):
        linhas.append(f"| `{bloco}` | {qtd} |")

    linhas += [
        "",
        "## 2. Cobertura das 8 Tipologias do Regimento Interno (Portaria ICMBio nº 5.592/2025)",
        "| Tipologia (`TipologiaUORG`) | Vínculos de Aplicabilidade | Status |",
        "|---|---:|---|",
    ]
    for t in TipologiaUORG:
        qtd = por_tipologia.get(t.value, 0)
        status = "✅ Coberta" if qtd > 0 else "⚠️ Sem cobertura"
        linhas.append(f"| `{t.value}` | {qtd} | {status} |")

    linhas += [
        "",
        "## 3. Distribuição por Família Canônica (`FAM-*`)",
        "| ID Família | Nome | Entregas Mestre |",
        "|---|---|---:|",
    ]
    for fam in FAMILIAS_CANONICAS:
        linhas.append(f"| `{fam.id_familia}` | {fam.nome} | {por_familia.get(fam.id_familia, 0)} |")

    path.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def _gerar_caderno_d1(path: Path, pacote: PacoteIngestaoFase1) -> None:
    sem_id = [c for c in pacote.casos_cnpc if not c.id_entrega_padronizada]
    total_reg = sum(c.quantidade for c in sem_id)
    por_motivo = Counter(c.entrega_padronizada or "(vazio)" for c in sem_id)

    linhas = [
        "# Caderno de Decisão D1 — 36 Casos Sem ID Final (Bloco CNPC v4)",
        "",
        "**Decisão pendente (D1):** Definir o destino institucional dos casos de `Correspondências com PETRVS` sem `id_entrega_padronizada`.",
        "",
        f"- **Total de casos sem ID:** `{len(sem_id)}`",
        f"- **Total de registros PETRVS associados:** `{total_reg}`",
        "",
        "## Síntese por Classificação Registrada",
        "| Diagnóstico / Texto em `entrega_padronizada` | Casos |",
        "|---|---:|",
    ]
    for motivo, qtd in por_motivo.most_common():
        linhas.append(f"| {motivo} | {qtd} |")

    linhas += [
        "",
        "## Relação Completa dos Casos para Deliberação",
        "| Cluster | Qtd | Unidade | Nome da Entrega Realizada | Diagnóstico Atual | Alternativa Sugerida | Decisão CGOV |",
        "|---|---:|---|---|---|---|---|",
    ]
    for c in sorted(sem_id, key=lambda x: (-x.quantidade, x.unidade_sigla, x.cluster_id)):
        nome_limpo = c.nome_entrega_realizada.replace("|", "/").replace("\n", " ")[:90]
        diag_limpo = c.entrega_padronizada.replace("|", "/").replace("\n", " ")[:60]
        alt = f"`{c.id_alternativa}`" if c.id_alternativa else "—"
        linhas.append(
            f"| `{c.cluster_id}` | {c.quantidade} | `{c.unidade_sigla}` | {nome_limpo} | {diag_limpo} | {alt} | [ ] Manter sem corresp. / [ ] Alocar / [ ] Nova entrega |"
        )
    path.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def _gerar_caderno_d2(path: Path, pacote: PacoteIngestaoFase1) -> None:
    sem_id_v5 = [e for e in pacote.entregas_uc if e.id_original_vazio]
    por_status = Counter(a.status_correspondencia for a in pacote.alocacoes_uc)
    pendentes = [
        a
        for a in pacote.alocacoes_uc
        if a.status_correspondencia in ("Pendente — orientação do usuário", "Sem correspondência significativa")
    ]
    por_diag = Counter(a.diagnostico_revisao or "(vazio)" for a in pendentes)

    linhas = [
        f"# Caderno de Decisão D2 — Propostas Agregadoras e Fechamento UC ({pacote.versao_uc_utilizada})",
        "",
        "**Decisão pendente (D2):** Homologar as entregas consolidadas na UC `v5`, atribuir código definitivo às 4 entregas novas sem ID e deliberar sobre os casos pendentes/sem correspondência.",
        "",
        f"- **Itens no `Catalogo_atualizado` ({pacote.versao_uc_utilizada}):** `{len(pacote.entregas_uc)}` (45 com `UC-*` + `{len(sem_id_v5)}` sem ID na planilha)",
        f"- **Total de linhas na aba `Alocacao`:** `{len(pacote.alocacoes_uc)}`",
        "",
        "## 1. Entregas Novas/Desdobradas na UC v5 sem `id_entrega`",
        "| Código Provisório Ingestão | Linha Excel | Processo | Entrega Padronizada | Tipo |",
        "|---|---:|---|---|---|",
    ]
    for e in sem_id_v5:
        linhas.append(
            f"| `{e.id_entrega}` | {e.linha_excel} | {e.processo or '⚠️ preencher'} | {e.entrega_padronizada} | {e.tipo or '⚠️ preencher'} |"
        )

    linhas += [
        "",
        "## 2. Distribuição de Status na Base `Alocacao` (7.450 registros)",
        "| Status de Correspondência | Registros |",
        "|---|---:|",
    ]
    for st, qtd in por_status.most_common():
        linhas.append(f"| {st} | {qtd} |")

    linhas += [
        "",
        "## 3. Diagnósticos nos Casos `Pendente` e `Sem correspondência significativa`",
        "| Diagnóstico de Revisão | Registros |",
        "|---|---:|",
    ]
    for dg, qtd in por_diag.most_common():
        linhas.append(f"| {dg} | {qtd} |")

    path.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def _gerar_caderno_d3(
    path: Path,
    pacote: PacoteIngestaoFase1,
    cv_por_id_norm: dict[str, Any],
    cv_por_nome: dict[str, Any],
) -> None:
    total = len(pacote.entregas_sede)
    com_cv_id = sum(1 for e in pacote.entregas_sede if e.proc_id_norm in cv_por_id_norm)
    sem_cv = [
        e
        for e in pacote.entregas_sede
        if e.proc_id_norm not in cv_por_id_norm
        and normalizar_texto_auxiliar(e.processo_cv) not in cv_por_nome
    ]
    com_dft = sum(1 for e in pacote.entregas_sede if e.entrega_dft_associada)
    sem_ri = [e for e in pacote.entregas_sede if not e.referencia_ri]
    por_tipologia: Counter[str] = Counter()
    for e in pacote.entregas_sede:
        for t in mapear_tipologias_sede(e.uorgs_aplicaveis, e.uorg_nome_ri, e.referencia_ri):
            por_tipologia[t.value] += 1

    linhas = [
        "# Caderno de Decisão D3 — Fechamento Formal do Bloco Sede (v4)",
        "",
        "**Decisão pendente (D3):** Validar formalmente o catálogo da Sede (166 entregas) e definir o protocolo de alocação PETRVS da Sede na Fase 2.",
        "",
        f"- **Total de entregas na Sede v4:** `{total}`",
        f"- **Reconciliadas com `proc_id` da Cadeia de Valor (90 processos):** `{com_cv_id}` (`{com_cv_id/total*100:.1f}%`)",
        f"- **Sem correspondência exata na Cadeia de Valor:** `{len(sem_cv)}`",
        f"- **Com `entrega_DFT_associada` preenchida:** `{com_dft}` (`{com_dft/total*100:.1f}%`)",
        f"- **Sem `referencia_ri` preenchida:** `{len(sem_ri)}`",
        "",
        "## Distribuição por Tipologia Organizacional do RI",
        "| Tipologia RI | Entregas Sede Aplicáveis |",
        "|---|---:|",
    ]
    for tip, qtd in por_tipologia.most_common():
        linhas.append(f"| `{tip}` | {qtd} |")

    if sem_cv:
        linhas += [
            "",
            "## Entregas da Sede sem Vínculo Exato com `00_cadeia-valor-icmbio_v2.xlsx`",
            "| ID Sede | `proc_id` Sede | Processo Informado | Entrega Padronizada |",
            "|---|---|---|---|",
        ]
        for e in sem_cv[:30]:
            linhas.append(f"| `{e.id_entrega}` | `{e.proc_id}` | {e.processo_cv} | {e.entrega_padronizada[:80]} |")

    path.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def _gerar_caderno_d4(path: Path, pacote: PacoteIngestaoFase1) -> None:
    gr_pairs = Counter((e.uorg, e.entrega_padronizada) for e in pacote.entregas_gr)
    eq_pairs = Counter((e.uorg, e.entrega_gr) for e in pacote.equalizador)

    duplicados_gr = [(k, v) for k, v in gr_pairs.items() if v > 1]
    so_gr = set(gr_pairs.keys()) - set(eq_pairs.keys())
    so_eq = set(eq_pairs.keys()) - set(gr_pairs.keys())

    por_uorg: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "gaps": 0, "petrvs": 0})
    for e in pacote.entregas_gr:
        por_uorg[e.uorg]["total"] += 1
        por_uorg[e.uorg]["petrvs"] += e.qtd_petrvs
        if e.qtd_petrvs == 0:
            por_uorg[e.uorg]["gaps"] += 1

    linhas = [
        "# Caderno de Decisão D4 — Reconciliação do Equalizador CGOV (184 itens) com o Catálogo Mestre",
        "",
        "**Decisão pendente (D4 / ADR-006):** Homologar a absorção integral dos 184 itens do Equalizador pelo Catálogo Mestre e encerrar a manutenção paralela do arquivo legado.",
        "",
        f"- **Itens em `01_alocacao_entregas_GRs_corrigida_v4.xlsx`:** `{len(pacote.entregas_gr)}`",
        f"- **Itens em `20260519_Equalizador_DFT-Petrvs_Pedro.xlsx`:** `{len(pacote.equalizador)}`",
        f"- **Pares `(UORG, Entrega)` idênticos entre as duas planilhas:** `{len(set(gr_pairs) & set(eq_pairs))}`",
        f"- **Apenas em GR v4:** `{len(so_gr)}` | **Apenas no Equalizador:** `{len(so_eq)}`",
        f"- **Duplicidade interna detectada em ambas as bases:** `{len(duplicados_gr)}` par(es)",
        "",
        "## 1. Duplicidade Interna Detectada",
    ]
    for (uorg, ent), qtd in duplicados_gr:
        linhas.append(f"- `{uorg}` — *{ent}* (aparece **{qtd} vezes** em GR v4 e no Equalizador; deduplicada no SSOT).")

    linhas += [
        "",
        "## 2. Cobertura PETRVS por Recorte Regional (incl. alerta NT nº 03/2026 sobre SAT-GR)",
        "| UORG | Entregas Padronizadas | Gaps (0 PETRVS) | Corresp. PETRVS | Tipologia RI Mapeada |",
        "|---|---:|---:|---:|---|",
    ]
    for uorg, stats in sorted(por_uorg.items()):
        tips = ", ".join(t.value for t in mapear_tipologias_gr(uorg))
        linhas.append(
            f"| `{uorg}` | {stats['total']} | {stats['gaps']} | {stats['petrvs']} | `{tips}` |"
        )

    linhas += [
        "",
        "## 3. Encaminhamento Recomendado",
        "1. **Aprovar** a tabela `de_para_legado.csv` como vínculo oficial entre os 184 códigos `EQ-*`/`GR-*` e os códigos agnósticos `ENT-<FAM>-<SEQ>`.",
        "2. **Eliminar** a duplicata `('CT', 'Informações territoriais consolidadas')` na visão PGD/GR da Fase 3.",
        "3. **Revisar** o portfólio do `SAT-GR` (Serviços de Apoio Temático) junto às GR-1..GR-5 conforme achado 4 da NT nº 03/2026/CGOV.",
    ]
    path.write_text("\n".join(linhas) + "\n", encoding="utf-8")

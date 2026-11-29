# AGENTS.md — Repositório de Engenharia `icmbio-catalogo-entregas`

Regras obrigatórias para qualquer agente de IA ou desenvolvedor atuando neste repositório da Coordenação de Governança (CGOV/CGGE/ICMBio).

## 1. Papel deste repositório (ADR-001)
- Este repositório armazena **código-fonte, schemas, testes, ADRs, prompts versionados e a Fonte Única de Verdade (SSOT) em dados estruturados leves** (`data/catalog/`, `data/overrides/`).
- **Autos e documentos oficiais SEI** ficam exclusivamente em `CGOV\01_processos\SEI_02070.012071_2026-02_catalogo-produtos-servicos\` (e `SEI_02070.009248_2026-85_carta-servicos-icmbio\` para a Carta de Serviços).
- Nunca commitar `.env`, credenciais, bancos `.db` temporários, exportações brutas do PETRVS (`data/raw/`) ou artefatos gerados (`data/out/`).

## 2. Princípios Metodológicos Invioláveis
1. **Entrega = produto, resultado ou estado verificável** (`objeto + ação concluída/estado verificável`), fundamentada no Regimento Interno (Portaria ICMBio nº 5.592/2025) com vínculo M:N (`entrega ↔ dispositivo ↔ aplicabilidade`).
2. **Proibição da metodologia abandonada:** nunca usar `cluster_fuzzy`, distância de edição (Jaro-Winkler/Levenshtein) ou escore `top 1` lexical como critério decisor de alocação. Usar normalização apenas para deduplicação exata (`nome + descrição`) e triagem.
3. **Rubrica auditável (nunca probabilidade):** calcular `coef_certeza_familia`, `coef_certeza_entrega` e `coef_certeza_diagnostico` de forma determinística via `src/catalogo_icmbio/scoring/rubric.py` (pesos: 40% objeto/resultado, 25% evidência na descrição, 15% aplicabilidade, 20% distinção de alternativas; faixas: Alta 85–99%, Média 70–84,9%, Baixa 35–69,9%).
4. **Precedência humana (*Human-in-the-Loop*):** revisões humanas são gravadas em `data/overrides/revisoes_humanas.jsonl` (append-only) e **nunca** podem ser sobrescritas silenciosamente por reexecuções de IA.
5. **Carta de Serviços:** *candidato não é serviço confirmado*; toda exportação para o SEI `02070.009248/2026-85` requer validação da unidade responsável.
6. **LGPD absoluta:** zero nomes, matrículas SIAPE, CPFs ou e-mails de servidores em qualquer tabela, log, override ou exportação.
7. **Sem credenciais de sistemas externos:** nunca conectar diretamente ao PETRVS ou SEI; operar sempre sobre arquivos exportados.

## 3. Cobertura Regimental Obrigatória (8 Tipologias — Portaria nº 5.592/2025)
Todo filtro de aplicabilidade e caso de teste deve respeitar as 8 tipologias enumeradas em `TipologiaUORG`:
1. `SEDE_PRESIDENCIA_SECCIONAIS` (Cap. III, Seções I–IX)
2. `SEDE_DIRETORIAS` (Cap. II, Seção I; Cap. III, Seções X–XIII)
3. `ACADEBIO` (Cap. III, Seção X, Subseção II, Arts. 62–66; Art. 190)
4. `CNPC_BASES` (Cap. II, Seção II, Arts. 8º–9º)
5. `GR_DAS_SAT` (Cap. II, Seção III, Arts. 10–12)
6. `COAGR_DILOC_SEFIN` (Cap. II, Seção III, Arts. 13–15)
7. `CT_SAP_CT` (Cap. II, Seção III, Arts. 16–17)
8. `UC_NGI_BASES` (Cap. II, Seção IV, Arts. 18–20)

## 4. Verificação Obrigatória Antes de Concluir Qualquer Alteração
- Rodar `python -m unittest discover -s tests` (ou `uv run pytest`).
- Garantir reconciliação 100% (linhas fonte = saída = soma dos clusters exatos) e zero violações LGPD.

## 5. Continuidade de Sessões e Otimização de Tokens
- **Ao final de toda resposta**, apresentar uma seção **`### Prompt sugerido para continuar`** com um prompt completo e pronto para uso.
- **Em toda mudança de fase do projeto** (`Fase 0` → `Fase 1` → … → `Fase 5`), avisar explicitamente sobre a troca de fase, recomendar abrir um **novo chat** para otimização de tokens e fornecer um **prompt completo de partida da nova fase** (ver `.agents/rules/continuidade-e-otimizacao-tokens.md`).


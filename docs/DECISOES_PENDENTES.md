# Camada 99 — Decisões institucionais pendentes

Registro único das decisões que travam o fechamento de mais de uma camada,
para não ficarem espalhadas em relatórios diferentes.

| # | Decisão pendente | Camada afetada | Origem | Status |
|---|---|---|---|---|
| D1 | Tratamento dos 36 casos sem ID final (Bloco 1 — CNPC) | 01 | Relatório catálogo 07/08/2026 | **Fechada em 29/11/2026** (Coordenador CGOV) — Manter 34 casos (26 agregadoras + 5 genéricas + 3 não-entrega) como `sem_correspondencia_significativa` (orientando desdobramento/redação no próximo ciclo PGD) e estender a aplicabilidade da entrega de *Voluntariado* do Catálogo Mestre para `CNPC_BASES`, resolvendo os 2 casos restantes (4 registros). |
| D2 | As 19 propostas agregadoras do Bloco 2 — UCs/NGIs (12 de alta prioridade) | 01 | Anexo A, relatório 07/08/2026 | **Fechada em 29/11/2026** (Coordenador CGOV) — Homologar as 49 entregas da `03_alocacao_entregas_UC_corrigida_v5.xlsx` como linha de base `v1.0-rc1` (superando as 19 propostas da v4), formalizar os 4 itens sem ID da v5 no SSOT (completando `Tipo` e `referencia_ri`) e tratar os 101 registros pendentes/sem correspondência (58 + 43) via motor semântico + *overrides* na Fase 2. |
| D3 | Fechamento formal do Bloco 3 — Sede (arquivo já existe, falta decisão/relatório) | 01 | Achado desta sessão (04/09/2026) | **Fechada em 29/11/2026** (Coordenador CGOV) — Fechar formalmente o Bloco Sede (166 entregas; 95,2% reconciliadas com a Cadeia de Valor e 80,1% com DFT) como linha de base `v1.0-rc1`, registrar as 8 entregas sem `proc_id` como insumo de atualização da Cadeia de Valor e executar a alocação PETRVS da Sede na Fase 2. |
| D4 | Reconciliar o Equalizador CGOV (184 entregas-tipo) com o Catálogo Mestre | 01 + 02 | NT nº 03/2026/CGOV, achado 4 | **Fechada em 29/11/2026** (Coordenador CGOV, ADR-006) — Absorver integralmente os 184 itens no Catálogo Mestre via `de_para_legado.csv`, eliminar a duplicata interna `('CT', 'Informações territoriais consolidadas')`, descontinuar a manutenção paralela do Equalizador a partir da `v1.0.0` e priorizar a ampliação do portfólio `SAT-GR` na visão PGD/GR da Fase 3. |
| D5 | Responsáveis não designados em 62 das 131 tarefas da GR-2 (ciclo ago/26–mar/27) | 02 | RELATORIO_Analise_PE_GR2_v2, 10/09/2026 | Aberta |
| D6 | AT-Proteção sem decisão de revisão declarada em nenhuma das 4 fichas | 02 | idem | Aberta |
| D7 | Fusão ou especialização entre a skill `padronizar-entregas-icmbio` e a skill de Bloom | 00 | Achado desta sessão | Aberta |
| D8 | Mapeamento catálogo↔categorias da Carta de Serviços e sua submissão ao SEI 02070.009248/2026-85 | 03 | Achado desta sessão | Aberta |
| D9 | O que fazer com os artefatos institucionais na My Drive | 00, 02, 03 | Achado da centralização de 14/09/2026 | **Fechada em 14/09/2026** — Leandro decidiu mover de fato, ciente do risco de uso compartilhado; arquivos migrados e duplicatas removidas |
| D10 | Reconciliação eventual de duplicatas remanescentes entre pastas (mesma análise aparece em `oficina-planejamento-GR1/Material para entregas de GRs/`, `oficina-planejamento-GR2/insumos-pre-oficina/` e `_My-Drive-oficina-COAGR-19mai2026/`) | 02 | Achado da centralização de 14/09/2026 | Aberta — cosmético, não bloqueia nada |

## Como usar
Cada decisão deve ser fechada com data, decisor e efeito registrado — no
mesmo espírito das Notas Técnicas já em uso (referências cruzadas
explícitas, sem reabrir o que já foi decidido).

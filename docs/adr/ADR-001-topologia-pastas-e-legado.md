# ADR-001 — Separação de Responsabilidades entre Repositório de Código, Processo SEI e Legado

- **Status:** Aprovada (29/11/2026)
- **Contexto:** A iniciativa do Catálogo de Entregas envolvia três locais distintos: `C:\Projetos\icmbio-catalogo-entregas`, `My Drive\_projetos\01_ativos\cgov-catalogo-entregas-icmbio` e `CGOV\01_processos\SEI_02070.012071_2026-02_catalogo-produtos-servicos`.
- **Decisão:**
  1. `C:\Projetos\icmbio-catalogo-entregas` é o repositório Git de engenharia (código, schemas, testes, ADRs, prompts e SSOT leve).
  2. `CGOV\01_processos\SEI_02070.012071_2026-02_catalogo-produtos-servicos\` é a pasta oficial SEI (autos, trabalho de NT, referências congeladas e produtos protocolados). Não criar pasta paralela em `05_projetos/`.
  3. Os arquivos úteis do legado (`cgov-catalogo-entregas-icmbio`) serão migrados de forma controlada (após confirmação de lista em lote) e o diretório legado arquivado em `99_arquivo/` sem exclusão.
- **Consequências:** Zero corrupção de `.git` pelo Google Drive; total aderência ao `AGENTS.md` da CGOV; publicação de entregáveis finais via comando explícito `catalogo publish`.

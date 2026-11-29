# ADR-002 — Single Source of Truth em Dados Estruturados Versionáveis e Código Agnóstico de UORG

- **Status:** Aprovada (29/11/2026)
- **Contexto:** As quatro planilhas v4 existentes possuem esquemas incompatíveis entre si (`Catalogo_sede`, `Catalogo_atualizado`, `Catálogo de Entregas`, `Resumo por Entrega`).
- **Decisão:**
  1. Adotar arquivos tabulares/estruturados canônicos (CSV/JSONL validados por Pydantic v2) + banco SQLite local como *Single Source of Truth* (SSOT). Planilhas `.xlsx` passam a ser entradas ou visões exportadas.
  2. Unificar os blocos num Catálogo Mestre único com código agnóstico de UORG (`ENT-<FAM>-<SEQ>`), controlando onde cada entrega se aplica via tabela M:N de Aplicabilidade sobre as 8 tipologias da Portaria ICMBio nº 5.592/2025 e mantendo tabela De-Para para todos os códigos legados v4 e Equalizador.
- **Consequências:** *Diffs* limpos no Git, integridade referencial automatizada e eliminação de duplicação de entregas entre Sede, GRs, CNPCs e UCs/NGIs.

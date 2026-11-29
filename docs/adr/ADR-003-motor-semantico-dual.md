# ADR-003 — Motor Semântico Dual Plugável e Abandono de `cluster_fuzzy`

- **Status:** Aprovada (29/11/2026)
- **Contexto:** O método antigo em R (`cluster_fuzzy` / Jaro-Winkler sobre nome curto) produzia falsos positivos lexicais e foi abandonado pela CGOV.
- **Decisão:** Adotar pipeline híbrido em 3 estágios:
  1. **Determinístico (Python):** filtro LGPD, normalização auxiliar, deduplicação exata por `nome + descrição` e preparo de lotes JSONL.
  2. **Semântico Dual Plugável (IA):** lotes JSONL processáveis tanto por sessões agênticas no Antigravity/Claude (zero custo de API) quanto por adaptador opcional de API LLM com cache persistente para grandes volumes.
  3. **Determinístico (Python):** cálculo fechado da rubrica 40/25/15/20 (`scoring/rubric.py`), aplicação de *overrides* humanos e reconciliação integral.
- **Consequências:** Auditabilidade plena, zero alucinação aritmética em médias/coeficientes e independência de fornecedor de LLM.

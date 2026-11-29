# ADR-006 — Substituição Progressiva do Equalizador CGOV pelo Catálogo Mestre (Fecha D4)

- **Status:** Aprovada (29/11/2026)
- **Decisão:** Incorporar as 184 entregas-tipo do Equalizador CGOV na tabela De-Para da Fase 1 e gerar a visão PGD das Gerências Regionais (`GR_DAS_SAT`, `COAGR_DILOC_SEFIN`, `CT_SAP_CT`) diretamente como filtro parametrizado do Catálogo Mestre, descontinuando a manutenção paralela do Equalizador na `v1.0.0`.
- **Consequências:** Corrige o subdimensionamento de `SAT-GR` apontado na NT nº 03/2026/CGOV e unifica o rollout GR-1 a GR-5.

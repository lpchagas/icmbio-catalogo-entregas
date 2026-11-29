# ADR-005 — Governança Human-in-the-Loop via Overrides Append-Only e Excel de Ida-e-Volta

- **Status:** Aprovada (29/11/2026)
- **Decisão:** Operar o fluxo primário de curadoria em Excel de ida-e-volta: o CLI exporta planilhas revisáveis e importa automaticamente as correções humanas para `data/overrides/revisoes_humanas.jsonl` (append-only, sem dados pessoais/LGPD). Os *overrides* sempre prevalecem sobre inferências de IA e disparam recálculo automático de métricas e *diff* auditável.
- **Consequências:** Nenhuma revisão humana (como as 52 correções do Bloco 1 CNPC) pode ser perdida em reprocessamentos futuros.

# ADR-007 — Ponte Estruturada Catálogo Mestre ↔ Carta de Serviços (Fecha D8)

- **Status:** Aprovada (29/11/2026)
- **Decisão:** Modelar na entidade `EntregaMestre` os campos `destinatario_tipo`, `candidato_carta_servicos` e `status_carta` (`nao_aplicavel | candidato | em_validacao_unidade | confirmado_servico`). Exportar candidatos e fichas mínimas (Lei nº 13.460/2017; Decreto nº 9.094/2017) com aviso obrigatório de que *candidato não é serviço confirmado* até validação da unidade responsável.
- **Consequências:** Fecha a lacuna central com o processo SEI `02070.009248/2026-85` e a Ouvidoria, substituindo a base CPS de ago/2024.

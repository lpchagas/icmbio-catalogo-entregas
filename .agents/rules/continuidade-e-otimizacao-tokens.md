# Regra de Continuidade e Otimização de Tokens (`icmbio-catalogo-entregas`)

Esta regra aplica-se a **todas as interações de agentes de IA** no escopo do projeto `icmbio-catalogo-entregas`.

## 1. Prompt de Continuidade Obrigatório ao Final de Toda Resposta
Ao final de **cada resposta** entregue ao usuário, o agente deve incluir uma seção destacada intitulada **`### Prompt sugerido para continuar`** contendo um prompt completo, autocontido e pronto para copiar/colar com o próximo passo lógico da tarefa corrente.

## 2. Troca de Fase = Aviso Explícito + Prompt para Novo Chat
Para otimizar o consumo de tokens e manter a janela de contexto enxuta e de alta qualidade:
- O agente deve planejar e dividir as entregas respeitando as **Fases do Roadmap** (`Fase 0` a `Fase 5`, conforme `docs/PLANO_PROJETO.md`).
- **Sempre que uma fase for concluída ou houver transição para uma nova fase**, o agente deve:
  1. **Avisar explicitamente** que houve mudança de fase (ex.: `🔔 Mudança de Fase: Fase X concluída → pronta para iniciar a Fase Y`) e recomendar a abertura de um **novo chat** no projeto.
  2. Apresentar uma seção **`### Prompt completo para iniciar a Fase <N> em um novo chat`**, contendo:
     - O estado consolidado do repositório (último commit/tag, arquivos gerados e decisões fechadas relevantes);
     - Os caminhos exatos dos documentos que o novo chat deve ler primeiro (`AGENTS.md`, `docs/PLANO_PROJETO.md`, `docs/DECISOES_PENDENTES.md` etc.);
     - O escopo objetivo, entregáveis e critérios de aceite (DoD) da nova fase.

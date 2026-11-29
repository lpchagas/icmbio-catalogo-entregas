# Plano Estruturado de Desenvolvimento — Projeto Catálogo de Produtos e Serviços do ICMBio

**Unidade líder:** Coordenação de Governança (CGOV/CGGE/ICMBio)  
**Data de referência:** 29/11/2026  
**Status:** ✅ Em execução (Fases 0 a 4 concluídas; Fase 5 — Formalização em Nota Técnica em andamento)  
**Entrega PGD vinculada:** `CGOV_03` — *Catálogo de Produtos e Serviços do Instituto Chico Mendes revisado*  

### Resumo das Decisões Fechadas no Alinhamento (`/grill-me`)

| Ramo | Decisão Aprovada | ADR / Ref. |
|---|---|---|
| **1. Topologia & Legado** | Separação em 3 papéis (`C:\Projetos\icmbio-catalogo-entregas` = código Git + SSOT; `CGOV\01_processos\SEI_02070.012071_2026-02` = autos e produtos SEI; sem pasta em `05_projetos`) **+** migração controlada dos arquivos úteis do legado para o projeto e arquivamento posterior do legado em `99_arquivo/` mediante confirmação de lista em lote. | ADR-001 |
| **2. Modelo de Códigos** | **Catálogo Mestre único** com código agnóstico de UORG (`ENT-<FAM>-<SEQ>`), unificando entregas semanticamente idênticas entre blocos, com tabela M:N de **Aplicabilidade por Tipologia Organizacional do RI** e tabela **De-Para** para todos os códigos legados v4 e Equalizador. | ADR-002, ADR-006 |
| **3. Motor Semântico IA** | **Arquitetura Dual Plugável:** pipeline Python 100% determinístico (ingestão, LGPD, deduplicação exata, rubrica 40/25/15/20, overrides, auditoria) + etapa semântica via lotes JSONL processáveis tanto por agentes no Antigravity (sem custo de API) quanto por adaptador opcional de API LLM com cache para grandes volumes. | ADR-003 |
| **4. Curadoria Humana** | **Excel de ida-e-volta** como fluxo primário (exporta `.xlsx` revisável → importa *diff* automaticamente na camada append-only de *overrides*) **+** painel local Streamlit na Fase 4 para consulta e curadoria interna da CGOV. | ADR-005, ADR-008 |
| **5. Ordem de Negócio** | **Sequência Integrada:** (1) Catálogo Mestre `v1.0-rc1` unificando blocos + cadernos de decisão D1–D4 → (2) Visão PGD/GRs (substituindo Equalizador) → (3) Ponte Carta de Serviços (D8 / SEI `02070.009248/2026-85`) → (4) Pacote Cadeia de Valor/DFT. | Roadmap F1–F3 |
| **6. Cobertura Regimental** | Garantir **pelo menos 1 Caso de Uso explícito para cada tipologia de estrutura organizacional** prevista na Portaria ICMBio nº 5.592/2025 (incluindo ACADEBio, COAGR/DILOC/SEFIN, Coordenações Territoriais/SAP-CT e Bases Avançadas). | Seção 3.3 |
**Processos SEI correlatos:**
- `02070.012071/2026-02` — Catálogo de Produtos e Serviços (processo principal da iniciativa)
- `02070.009248/2026-85` — Carta de Serviços ao Usuário do ICMBio
- `02070.005259/2024-24` — Projeto de Desenho da Cadeia de Valor do ICMBio

---

## 1. Diagnóstico Situacional e Esclarecimento sobre a Topologia de Pastas

### 1.1 Por que não há pasta em `CGOV\05_projetos`?

Conforme o guia [05_projetos/_LEIA-ME.md](file:///c:/Users/leand/My%20Drive/10_Institucional/CGOV/05_projetos/_LEIA-ME.md) e o [LEIA-ME.md](file:///c:/Users/leand/My%20Drive/10_Institucional/CGOV/LEIA-ME.md) da CGOV, a pasta `05_projetos/` destina-se **exclusivamente a iniciativas sem processo SEI próprio** (oficinas, eventos, parcerias). Iniciativas formalizadas em processo SEI ficam em `01_processos/`.

A auditoria dos três workspaces revelou que a iniciativa já possui **três processos SEI formais** em `01_processos/` (todos vinculados à entrega `CGOV_03`) e **uma oficina** em `05_projetos/`:

| Localização atual | Papel real identificado | Situação atual |
|---|---|---|
| `C:\Projetos\icmbio-catalogo-entregas` | **Repositório de engenharia** (código, scripts, pipelines, schemas, testes, ADRs) | Vazio — pronto para receber o scaffold do projeto |
| `My Drive\_projetos\01_ativos\cgov-catalogo-entregas-icmbio` | **Acervo legado consolidado em 14/09/2026** (161 arquivos, ~625 MB: planilhas v4, NTs 01–03/2026, dados CPS 2024, skill `padronizar-entregas-icmbio`, rascunho Bloom, decisões D1–D10) | Ativo como referência histórica, mas desacoplado do novo Escritório CGOV (reorganização de nov/2026) |
| `My Drive\10_Institucional\CGOV\01_processos\SEI_02070.012071_2026-02_catalogo-produtos-servicos` | **Pasta institucional principal do Catálogo** (ficha `PROCESSO.md` criada em 27/11/2026) | Estrutura criada, mas sem documentos internos e com campos `⚠️` pendentes de revisão |
| `My Drive\10_Institucional\CGOV\01_processos\SEI_02070.009248_2026-85_carta-servicos-icmbio` | **Pasta institucional da Carta de Serviços** (consumidor do Catálogo) | Contém 1 PDF em `documentos-sei/` e campos `⚠️` pendentes |
| `My Drive\10_Institucional\CGOV\01_processos\SEI_02070.005259_2024-24_cadeia-valor` | **Pasta institucional da Cadeia de Valor** (insumo estrutural do Catálogo) | Em andamento (`CGOV_03`), com pendência de resgate histórico para o DFT |
| `My Drive\10_Institucional\CGOV\05_projetos\2026-10_oficina-pgd-gr2-fortaleza` | **Oficina PGD GR-2 (sem SEI)** — contém cópias das planilhas v4 de GR e UC e matriz de alinhamento GR-2 | Em andamento (evolução de out–nov/2026 pós-centralização do legado) |

> [!IMPORTANT]
> **Recomendação de governança documental:** Não criar uma pasta paralela em `05_projetos/` para o Catálogo em si, pois ele já tem processo SEI próprio (`02070.012071/2026-02`). Manter a separação limpa entre **código/engenharia** (`C:\Projetos\icmbio-catalogo-entregas`) e **autos/produtos institucionais SEI** (`01_processos/SEI_02070.012071_2026-02_catalogo-produtos-servicos/`), tratando o legado (`cgov-catalogo-entregas-icmbio`) como fonte congelada de migração controlada (ver **ADR-001**).

### 1.2 Enquadramento Normativo Verificado

Com base no texto verificado em [20251211_Art_37_Portaria_5592-2025_texto_verificado.md](file:///c:/Users/leand/My%20Drive/10_Institucional/CGOV/03_normativos/20251211_Art_37_Portaria_5592-2025_texto_verificado.md):
- **Portaria ICMBio nº 5.592/2025 (Regimento Interno), Art. 37, *caput*, inciso I:** liderança do processo organizacional *Governança de processos organizacionais*.
- **Art. 37, parágrafo único, inciso III:** propor, desenvolver e disseminar métodos, padrões e soluções para consolidar a gestão por processos.
- **Art. 37, parágrafo único, inciso VI:** coordenar as atividades de elaboração, monitoramento e modernização da **Cadeia de Valor e Catálogo de Produtos e Serviços** do ICMBio, em consonância com o **Dimensionamento da Força de Trabalho (DFT)** (Portaria SEDGG/ME nº 7.888/2022).
- **Art. 37, parágrafo único, inciso VII:** planejar, coordenar e monitorar, em conjunto com a CGGP, a operacionalização do **PGD** (IN ICMBio nº 14/2025), com enfoque nos Planos de Entregas e sua relação com o Planejamento Estratégico (Portaria ICMBio nº 1.164/2025) e a Cadeia de Valor.
- **Carta de Serviços ao Usuário (Lei nº 13.460/2017, art. 7º; Decreto nº 9.094/2017, art. 11):** tratada pela CGOV como **desdobramento operacional** do Catálogo de Produtos e Serviços (decisão D53), sem afirmar que o inciso VI do Art. 37 menciona a Carta expressamente.

### 1.3 Inventário Consolidado das Bases Elaboradas pela CGOV (Maio a Setembro de 2026 — Versões `v4`/`v5`)

As planilhas de trabalho em `data/raw/catalogo_v4` (originalmente centralizadas em `01_catalogo-mestre/_catalogo-entregas/`) foram **desenvolvidas pela própria equipe da CGOV a partir de maio de 2026** (iniciando na Oficina COAGR/GRs de 19/05/2026 e evoluindo pelas NTs nº 01–03/2026/CGOV, pelo relatório interno de 07/08/2026 e pelas atualizações de 04/09/2026). O projeto não parte do zero, mas precisava superar os **esquemas heterogêneos entre blocos** e a **ausência de consolidação automatizada**:

| Artefato-fonte | Abas principais | Volumetria observada | Lacuna / Inconsistência estrutural |
|---|---|---|---|
| `00_cadeia-valor-icmbio_v2.xlsx` | `cadeia-valor-icmbio` | 90 processos (14 colunas: `proc_id`, `macro_id`, `lider_sigla`, `colaborador_sigla`) | Precisa ser chave estrangeira normalizada para todos os blocos |
| `01_alocacao_entregas_GRs_corrigida_v4.xlsx` | `Resumo por Entrega` (185), `Detalhamento Correspondências` (1.077), `Painel por UORG` (15) | 184 entregas-tipo ("Equalizador CGOV") | Esquema diferente dos Blocos 1–3; sem `id_entrega` unificado; subdimensiona Serviços de Apoio Temático (**D4**) |
| `02_alocacao_entregas_CNPC_corrigida_v4.xlsx` | `Resumo`, `Correspondências com PETRVS` (389), `Catálogo de Entregas` (101) | 101 entregas, 10 famílias, 308 vínculos RI; 569 reg. (90,7% alocados) | 36 casos (53 reg.) sem ID final (**D1**); coeficientes precisam recálculo pós-revisão humana |
| `03_alocacao_entregas_UC_corrigida_v4.xlsx` | `Resumo`, `Alocacao` (7.450), `Catalogo_atualizado` (50) | 28 entregas base → 50 itens com propostas; 75,7% cobertura | 19 propostas agregadoras pendentes de decisão institucional (**D2**) |
| `04_catalogo_sede_consolidado_v4.xlsx` | `Catalogo_sede` | 166 entregas (13 colunas: vincula `proc_id`, `referencia_ri`, `entrega_DFT_associada`) | Sem relatório formal de fechamento e sem alocação PETRVS documentada (**D3**) |
| `03_carta-de-servicos/Fontes_de_Dados_CPS/` | `20240822_CPS - Dados BI_080221_v3.xlsx` | Base CPS de ago/2024 (desatualizada) | Nenhum mapeamento formal Catálogo Mestre ↔ Carta de Serviços (**D8**) |

---

## 2. Visão do Produto, Escopo e Objetivos

### 2.1 Declaração de Visão

Construir uma **plataforma de engenharia de dados e curadoria assistida por IA** (`icmbio-catalogo-entregas`) que estabeleça o **Catálogo Mestre de Entregas e Serviços do ICMBio** como **Fonte Única de Verdade (*Single Source of Truth*)**, versionada, auditável e fundamentada no Regimento Interno (Portaria nº 5.592/2025), capaz de alimentar de forma consistente e reprodutível:
1. **PGD / PETRVS** (Planos de Entregas padronizados por tipo de UORG, substituindo o Equalizador paralelo);
2. **Cadeia de Valor e DFT / SISDIP** (vínculo entrega ↔ processo/macroprocesso ↔ unidade de medida de volume);
3. **Carta de Serviços ao Usuário** (derivação de candidatos a serviços externos e fichas conforme Lei nº 13.460/2017);
4. **Governança e Auditoria** (rastreabilidade M:N com o RI, coeficientes auditáveis de certeza e histórico de revisão humana).

### 2.2 Fronteiras de Escopo

| Dentro do Escopo | Fora do Escopo |
|---|---|
| Modelo de dados canônico unificando os 4 blocos (Sede, GRs, CNPCs, UCs/NGIs) | Conexão direta ou armazenamento de credenciais do sistema PETRVS (sempre via exportação CSV/XLSX) |
| Pipeline reprodutível em Python para ingestão, limpeza, deduplicação exata e auditoria | Uso da metodologia abandonada (`cluster_fuzzy`, distância de edição ou `top 1` lexical como decisor) |
| Motor semântico assistido por IA com rubrica auditável de certeza (40/25/15/20) e *Human-in-the-Loop* | Aprovação automática de novas entregas ou confirmação de serviços da Carta sem validação humana/da unidade |
| Geradores automáticos de visões: Planilhas padrão CGOV, Pacote Equalizador/PGD, Candidatos Carta de Serviços e insumos para Notas Técnicas | Tratamento de dados pessoais (nomes, CPFs ou matrículas de servidores — proibição absoluta LGPD) |
| Interface local leve para consulta, comparação de versões e curadoria humana | Contratação ou hospedagem em nuvem corporativa nesta fase (arquitetura *local-first*, migrável depois) |

---

## 3. Atores e Casos de Uso

### 3.1 Atores

- **ACT-01 — Analista CGOV (Curador Técnico):** opera o pipeline, executa decomposição RI, revisa alocações de baixa certeza e gera pacotes de saída.
- **ACT-02 — Coordenador CGOV (Aprovador de Governança):** decide sobre propostas agregadoras (D1–D10), homologa versões do Catálogo Mestre e encaminha Notas Técnicas.
- **ACT-03 — Gestor de Unidade (Sede / GR / CNPC / UC-NGI):** valida aplicabilidade de entregas da sua unidade e confirma quais entregas externas constituem serviços da Carta.
- **ACT-04 — Equipe Ouvidoria / Carta de Serviços:** recebe candidatos qualificados e fichas mínimas (Lei nº 13.460/2017) para atualização do gov.br e do processo SEI `02070.009248/2026-85`.
- **ACT-05 — Agente de IA (Motor Semântico / Skills CGOV):** executa decomposição assistida do RI (com Taxonomia de Bloom), pré-classificação semântica estruturada e auditoria de conformidade, sempre sob validação humana.

### 3.2 Especificação dos Casos de Uso

| ID | Caso de Uso | Atores | Resumo do Fluxo Principal e Pós-Condição |
|---|---|---|---|
| **UC-01** | **Ingerir e Normalizar Bases-Fonte** | ACT-01 | Importa planilhas brutas (RI, Cadeia de Valor, PETRVS, blocos v4) sem alterar originais; gera chaves normalizadas auxiliares (sem acento/pontuação/SEI/datas), executa **deduplicação exata** por `nome + descrição` e valida ausência de colunas pessoais (LGPD). **Pós:** tabelas *staging* validadas e relatório de integridade. |
| **UC-02** | **Decompor RI em Entregas Padronizadas** | ACT-01, ACT-05 | Lê o texto integral dos dispositivos do RI; aplica auditoria de verbos pela Taxonomia de Bloom (identificando verbos fracos/sobreposições); propõe entregas no padrão `objeto + ação concluída/estado verificável`, unidade de medida e vínculos M:N (`entrega ↔ dispositivo ↔ aplicabilidade`); registra dispositivos não convertidos com justificativa. **Pós:** rascunho de entregas + tabela `Dispositivos_nao_convertidos`. |
| **UC-03** | **Consolidar e Versionar Catálogo Mestre** | ACT-01, ACT-02 | Unifica os 4 blocos (CNPC, UC/NGI, GR, Sede) num único esquema de códigos estáveis (`CAT-<FAM>-<SEQ>`), mapeando códigos legados para rastreabilidade; reconcilia duplicidades entre blocos e vincula cada entrega à Cadeia de Valor (`proc_id`) e ao DFT. **Pós:** *release* imutável (ex.: `v1.0.0`) do Catálogo Mestre. |
| **UC-04** | **Alocar Registros PETRVS Semanticamente** | ACT-01, ACT-05 | Avalia cada caso consolidado (`nome + descrição + unidade`, peso maior na descrição); classifica em família e entrega principal (+ códigos adicionais se composta); atribui classe diagnóstica (*Correspondência direta*, *Aproximada*, *Composta*, *Sem correspondência*) + diagnóstico detalhado; calcula `coef_certeza_familia`, `coef_certeza_entrega` e `coef_certeza_diagnostico` pela rubrica 40/25/15/20; replica para todas as linhas originais. **Pós:** base alocada reconciliada 1:1 com a fonte. |
| **UC-05** | **Incorporar Revisão Humana (*Human-in-the-Loop*)** | ACT-01, ACT-02 | Registra correções humanas em camada de *overrides* auditável (autor/papel, data, motivo, valor anterior e novo); impede sobrescrita silenciosa em reprocessamentos; recalcula automaticamente faixas, médias ponderadas e resumos executivos. **Pós:** alocação atualizada com *diff* auditável. |
| **UC-06** | **Gerir Propostas Agregadoras e Decisões (D1–D10)** | ACT-01, ACT-02 | Consolida casos `Sem correspondência` recorrentes em propostas de novas entregas (código provisório, justificativa, volume, prioridade); mantém status original até aprovação formal; registra decisões (aceita, rejeitada, fundida) com data e efeito. **Pós:** catálogo promovido ou backlog atualizado. |
| **UC-07** | **Derivar Candidatos e Fichas da Carta de Serviços** | ACT-01, ACT-03, ACT-04 | Filtra entregas com destinatário externo / perfil de serviço público (integrando a lógica de `cgov-carta-servicos`); sinaliza explicitamente que *candidato ≠ serviço confirmado*; gera pacotes de consulta às unidades e fichas no conteúdo mínimo da Lei nº 13.460/2017 e Decreto nº 9.094/2017 (lacunas marcadas `[⚠️ confirmar com a unidade]`). **Pós:** insumo pronto para o SEI `02070.009248/2026-85`. |
| **UC-08** | **Exportar Produtos Institucionais** | ACT-01 | Gera automaticamente: (a) Planilhas `.xlsx` formatadas no padrão da skill `padronizar-entregas-icmbio` (com fórmulas, filtros, congelamento e validação visual); (b) Visão Equalizador/PGD por tipo de UORG; (c) Relatórios Markdown e tabelas prontas para a suíte `cgov-nt-01` a `07`. **Pós:** artefatos prontos para `produtos/` do processo SEI. |
| **UC-09** | **Auditar Qualidade, Reconciliação e LGPD** | ACT-01, ACT-05 | Executa bateria automatizada de testes de dados: soma de linhas fonte = saída = soma dos clusters exatos; existência de todos os códigos; unicidade de IDs; coerência código ↔ família; detecção de confusões recorrentes (ex.: fiscalização contratual vs. ambiental, PM vs. PMIF); varredura de dados pessoais (LGPD). **Pós:** relatório de auditoria (`PASS/FAIL`). |
| **UC-10** | **Consultar e Explorar o Catálogo** | ACT-01, ACT-02, ACT-03 | Permite busca semântica/filtrada por UORG, família, processo da Cadeia de Valor, artigo do RI, natureza e destinatário; exibe indicadores de cobertura, lacunas e histórico de revisões. **Pós:** suporte imediato a oficinas PGD, DFT e consultas de gestores. |

### 3.3 Casos de Uso por Tipologia de Estrutura Organizacional (Portaria ICMBio nº 5.592/2025)

A auditoria integral do [Regimento Interno do ICMBio (Portaria nº 5.592/2025)](file:///c:/Users/leand/My%20Drive/10_Institucional/CGOV/03_normativos/20251211_Portaria%20ICMBio%205.592_Regimento%20Interno.md) identificou **8 tipologias distintas de estruturas organizacionais** (entre Sede, unidades especiais de formação/pesquisa, estrutura regionalizada/territorial e unidades de campo). Cada tipologia possui pelo menos um Caso de Uso específico para garantir que suas entregas, vínculos regimentais e particularidades operacionais sejam cobertos sem distorção pelo Catálogo Mestre:

| ID | Tipologia Organizacional no RI | Dispositivos no RI (Portaria nº 5.592/2025) | Caso de Uso Específico | Particularidades e Critério de Cobertura |
|---|---|---|---|---|
| **UC-ORG-01** | **Sede — Órgãos de Assistência Direta à Presidência e Órgãos Seccionais** (Assessoria, Gabinete, PFE, Corregedoria, AUDIT, Ouvidoria, Ética, CGGE, CGCOM) | Cap. III, Seções I a IX (Arts. 21 a 41) | **Catalogar e Alocar Entregas de Governança, Controle, Assessoramento Superior e Comunicação** | Distingue ritos jurídicos/correcionais/de auditoria (preservando verbos legais estritos no módulo Bloom); separa entregas de governança/controle interno de serviços ao cidadão (ex.: Ouvidoria/SIC na Carta de Serviços). |
| **UC-ORG-02** | **Sede — Diretorias e Unidades Técnicas/Administrativas** (Diretorias DIPLAN/DIMAN/DISAT/DIBIO, Coordenações de Assessoramento, Coordenações-Gerais, Coordenações, Divisões, Serviços e Setores) | Cap. II, Seção I (Arts. 2º a 7º); Cap. III, Seções X a XIII | **Consolidar Catálogo da Sede e Diferenciar Níveis Hierárquicos (Direção × Supervisão × Execução)** | Integra `04_catalogo_sede_consolidado_v4.xlsx` (166 entregas), vinculando `proc_id` da Cadeia de Valor e `entrega_DFT_associada`; evita sobreposição entre competência de Diretoria (Art. 2º) e execução de Coordenação/Divisão/Serviço (Arts. 5º–7º). |
| **UC-ORG-03** | **Centro de Formação em Conservação da Biodiversidade — ACADEBio** (e sua estrutura administrativa/formativa local, ex.: DGADM) | Cap. III, Seção X, Subseção II (Arts. 62 a 66); Cap. IV, Seção II (Art. 190) | **Parametrizar Entregas de Educação Corporativa e Logística Formativa da ACADEBio** | Garante visibilidade própria às entregas de formação, EaD, trilhas e eventos da ACADEBio (evitando diluí-las na CGGP genérica), separando produtos pedagógicos de rotinas administrativas locais (Art. 65). |
| **UC-ORG-04** | **Centros Nacionais de Pesquisa e Conservação — CNPC** (incluindo **Bases Avançadas e Setores dos CNPC**) | Cap. II, Seção II (Arts. 8º e 9º); Cap. III, Seção XIII, Subseção IV | **Fechar Bloco CNPC, Normalizar Casos Sem ID e Cobrir Bases Avançadas de Pesquisa** | Incorpora revisão humana das 101 entregas / 569 registros (`02_alocacao_entregas_CNPC_corrigida_v4.xlsx`), destrava os 36 casos sem ID (**D1**), diferencia *apoio à pesquisa* de *autorização/licenciamento* e contempla aplicabilidade de Bases Avançadas (Art. 9º). |
| **UC-ORG-05** | **Gerências Regionais e Unidades de Assessoria/Apoio Temático** (GR, **DAS-GR** e **SAT-GR**) | Cap. II, Seção III (Arts. 10, 11 e 12) | **Substituir o Equalizador CGOV e Parametrizar o Portfólio PGD das GR-1 a GR-5** | Reconcilia as 184 entregas-tipo do Equalizador (**D4**) com o Catálogo Mestre, corrige o subdimensionamento dos Serviços de Apoio Temático (`SAT-GR`, achado da NT nº 03/2026) e gera pacotes prontos para oficinas regionais. |
| **UC-ORG-06** | **Coordenações de Apoio à Gestão Regional e Subunidades** (**COAGR**, **DILOC-COAGR** e **SEFIN-COAGR**) | Cap. II, Seção III (Arts. 13, 14 e 15) | **Padronizar Entregas de Apoio Administrativo, Logística, Compras e Finanças Regionais** | Garante separação rigorosa entre *fiscalização/gestão de contratos* (DILOC/COAGR) e *fiscalização ambiental* (finalística), além de vincular execução orçamentária/financeira (SEFIN) aos processos de apoio da Cadeia de Valor e DFT. |
| **UC-ORG-07** | **Coordenações Territoriais e Serviços de Apoio Operacional** (**CT** e **SAP-CT**) | Cap. II, Seção III (Arts. 16 e 17) | **Modelar Entregas de Articulação Territorial e Apoio Operacional Descentralizado** | Cobre explicitamente a camada intermediária entre GR e UCs/NGIs (Arts. 16–17), até então sem recorte próprio nas planilhas v4, evitando que entregas de coordenação territorial sejam classificadas incorretamente como entregas de UC ou de GR. |
| **UC-ORG-08** | **Unidades de Conservação, Núcleos de Gestão Integrada e Subunidades** (**UC**, **NGI**, **Serviços, Setores e Bases Avançadas**) | Cap. II, Seção IV (Arts. 18, 19 e 20) | **Consolidar Entregas de Campo (UCs/NGIs), Deliberar Propostas Agregadoras e Derivar Serviços ao Usuário** | Reprocessa a base de 7.450 registros (`03_alocacao_entregas_UC_corrigida_v4.xlsx`), estrutura o caderno de decisão das 19 propostas agregadoras (**D2**), distingue gestão integrada (NGI, Art. 19) de UC individual (Art. 18) e identifica serviços externos (visitação, autorizações, uso público) para a Carta de Serviços. |

> [!NOTE]
> **Rastreabilidade no Modelo de Dados:** A tabela `APLICABILIDADE_UORG` (Seção 6.2) deverá enumerar explicitamente essas **8 tipologias regimentais** (e seus subníveis `DAS-GR`, `SAT-GR`, `DILOC-COAGR`, `SEFIN-COAGR`, `SAP-CT`, `Bases Avançadas`), permitindo filtrar o Catálogo Mestre para qualquer unidade do ICMBio sem duplicar entregas.

---

## 4. Requisitos Funcionais e Não Funcionais

### 4.1 Requisitos Funcionais (RF)

| ID | Requisito Funcional | Prioridade | Critério de Aceite |
|---|---|---|---|
| **RF-01** | **Ingestão multi-formato sem mutação da fonte:** ler `.xlsx` e `.csv` das 4 bases legadas, RI, Cadeia de Valor e exportações PETRVS preservando arquivos originais intactos e registrando hash SHA-256 de cada insumo. | Must | Nenhum arquivo de entrada é modificado; manifesto de ingestão registra caminho, data e hash. |
| **RF-02** | **Normalização auxiliar e deduplicação exata:** gerar colunas normalizadas apenas para comparação e consolidar casos pela chave exata `nome_normalizado + descricao_normalizada`, guardando contagem, unidades e lista de `linha_origem`. | Must | Soma de `qtd_no_cluster` = total de linhas válidas da fonte (reconciliação 100%). |
| **RF-03** | **Gestão de Entregas Mestre e vínculos M:N:** manter cadastro único de entregas padronizadas com relacionamento M:N para dispositivos do RI, tipos de UORG aplicáveis e processos da Cadeia de Valor (`proc_id`). | Must | Uma entrega pode apontar para N artigos do RI e N tipos de UORG sem duplicar o item no catálogo. |
| **RF-04** | **Mapeamento de códigos legados (De-Para):** manter tabela de equivalência entre os códigos antigos (CNPC, UC, Sede, Equalizador 184 itens) e o novo código estável do Catálogo Mestre. | Must | 100% dos IDs das planilhas v4 possuem rastreabilidade ao código unificado ou justificativa de descarte/fusão. |
| **RF-05** | **Registro de dispositivos não convertidos:** armazenar artigos/incisos do RI que não geram entrega com classificação de motivo (comando organizacional, competência genérica, duplicação normativa, ausência de produto verificável, cobertura por outra entrega). | Must | 100% dos dispositivos do RI em escopo estão convertidos em entrega ou justificados. |
| **RF-06** | **Auditoria semântica de verbos (Bloom):** analisar redações do RI e das entregas para sinalizar verbos subjetivos/não mensuráveis (*apoiar, zelar, acompanhar*) e redações no infinitivo em vez de estado verificável. | Should | Relatório sinaliza violações redacionais e sugere reescrita focada em produto/resultado. |
| **RF-07** | **Alocação semântica estruturada (4 classes + diagnósticos):** classificar cada caso consolidado nas 4 classes oficiais (*Direta*, *Aproximada*, *Composta*, *Sem correspondência*), suportar múltiplos códigos em entregas compostas e anexar diagnóstico detalhado, evidências textuais e alternativas plausíveis. | Must | Saída em JSON validado por Pydantic; entregas compostas preservam código principal + lista de adicionais. |
| **RF-08** | **Cálculo determinístico dos coeficientes de certeza:** calcular separadamente `coef_certeza_familia`, `coef_certeza_entrega` e `coef_certeza_diagnostico` com a rubrica explícita (40% objeto/resultado, 25% evidência na descrição, 15% aplicabilidade, 20% distinção de alternativas), penalidades transparentes e faixas (Alta 85–99%, Média 70–84,9%, Baixa 35–69,9%). | Must | Cálculo reproduzível por código Python a partir dos subescores e penalidades; média global ponderada pelo nº de registros. |
| **RF-09** | **Camada de revisão humana (*Overrides*):** permitir importar planilhas revisadas por humanos ou registrar edições em arquivo de *overrides*, preservando a decisão humana acima da IA e recalculando automaticamente todos os indicadores. | Must | Reprocessar o pipeline nunca apaga ou sobrescreve silenciosamente uma revisão humana registrada; gera relatório de *diff*. |
| **RF-10** | **Backlog de propostas agregadoras:** gerenciar sugestões de novas entregas com código provisório, mantendo os registros vinculados sob status `Sem correspondência significativa` até aprovação formal. | Must | Nenhum código provisório entra como aprovado sem evento explícito de homologação. |
| **RF-11** | **Exportador de planilhas no padrão CGOV:** gerar arquivos `.xlsx` com as abas exigidas pela skill (`Resumo`, `Alocacao`, `Casos_unicos`, `Entregas_compostas`, `Sem_correspondencia`, `Sugestoes_catalogo`, `Catalogo_fonte`, `Metodologia`), fórmulas dinâmicas, filtros e formatação limpa. | Must | Zero erros de fórmula (`#REF!`, `#NAME?`, `#VALUE!`, `#N/A`) na verificação automatizada. |
| **RF-12** | **Derivação de visões por consumidor:** exportar (a) Catálogo parametrizado por tipo de UORG para PGD/PETRVS (substituindo o Equalizador), (b) extrato para Cadeia de Valor/DFT e (c) lista de candidatos + fichas da Carta de Serviços (Lei nº 13.460/2017). | Must | Cada visão respeita o schema e as regras do consumidor (ex.: aviso *candidato ≠ serviço* na Carta). |
| **RF-13** | **Guarda de confusões recorrentes e validador de integridade:** aplicar regras de alerta automático para confusões conhecidas (fiscalização contratual vs. ambiental; PM vs. PMIF; Monitora vs. monitoramento territorial; apoio vs. autorização de pesquisa; reuniões/rotinas como entrega). | Should | Casos com padrões ambíguos recebem flag de revisão obrigatória. |
| **RF-14** | **Interface local de consulta e curadoria:** disponibilizar aplicativo web local (Streamlit ou similar) para busca, filtragem, inspeção de evidências, comparação de versões e registro de revisões humanas. | Could | Permite consultar qualquer entrega por UORG/RI/Cadeia de Valor em < 2 segundos e exportar *override*. |

### 4.2 Requisitos Não Funcionais (RNF)

| ID | Categoria | Requisito Não Funcional | Critério de Verificação |
|---|---|---|---|
| **RNF-01** | **LGPD e Privacidade** | Proibição estrita de ingestão, persistência ou exportação de dados pessoais de servidores (nome, CPF, matrícula SIAPE, e-mail). | Filtro automático na ingestão bloqueia/remove colunas pessoais e teste automatizado falha se detectar padrão de CPF ou coluna proibida na saída. |
| **RNF-02** | **Auditabilidade e Explicabilidade** | Toda classificação de IA deve registrar versão do modelo, prompt/rubrica, subescores, evidências textuais literais e justificativa em português. Coeficientes nunca podem ser apresentados como probabilidades estatísticas. | 100% dos registros alocados têm trilha de auditoria completa e metadados de execução. |
| **RNF-03** | **Reprodutibilidade** | Mesmos insumos + mesmos *overrides* humanos + mesmo cache de decisões semânticas devem gerar saídas bit-a-bit equivalentes nas métricas e reconciliações. | Execução repetida gera idênticos totais, contagens e coeficientes globais. |
| **RNF-04** | **Segurança Operacional** | Nenhuma integração com credenciais do PETRVS ou SEI; chaves de API de LLM (se usadas via script) lidas apenas de variáveis de ambiente (`.env` no `.gitignore`), nunca versionadas. | Varredura pré-commit / testes garantem zero segredos no repositório. |
| **RNF-05** | **Portabilidade Local** | Executar integralmente em estação Windows corporativa com Python 3.12+ sem exigir servidor dedicado, Docker obrigatório ou privilégios de administrador. | Instalação via `uv` ou `venv` + `pip` em menos de 3 minutos. |
| **RNF-06** | **Desempenho** | Ingestão, deduplicação, reconciliação, auditoria e exportação `.xlsx` para ~10.000 registros (ex.: 7.450 UCs + 1.077 GRs + 569 CNPCs) em menos de 60 segundos (excluindo latência de chamadas LLM). | Benchmark automatizado com a base real de UCs/NGIs. |
| **RNF-07** | **Versionamento Semântico** | Catálogo Mestre versionado em SemVer (`MAJOR.MINOR.PATCH`): `MAJOR` = novo RI ou reestruturação de famílias; `MINOR` = novas entregas homologadas; `PATCH` = ajustes redacionais/correções de vínculo. | Changelog automático e tag Git a cada *release* homologada. |
| **RNF-08** | **Manutenibilidade e Testes** | Código modular com tipagem estática (`pydantic` + `mypy`/`ruff`) e cobertura mínima de 80% nos módulos de normalização, rubrica de certeza, reconciliação e *overrides*. | `pytest` verde em toda entrega de fase. |
| **RNF-09** | **Conformidade Institucional CGOV** | Todo entregável destinado ao SEI deve respeitar as convenções de nomenclatura e estrutura do [AGENTS.md](file:///c:/Users/leand/My%20Drive/10_Institucional/CGOV/AGENTS.md) e do [LEIA-ME.md](file:///c:/Users/leand/My%20Drive/10_Institucional/CGOV/LEIA-ME.md) da CGOV. | Checklist de conformidade verificado antes de copiar artefatos para `01_processos/`. |
| **RNF-10** | **Resiliência de Custos de IA** | Cache persistente por chave `(hash_caso_consolidado, versao_catalogo, versao_rubrica)` para evitar reprocessar via LLM casos já classificados e inalterados. | Reexecução após alteração pontual reclassifica apenas casos afetados (economia > 90% de tokens). |

---

## 5. Architecture Decision Records (ADRs)

### ADR-001 — Separação de Responsabilidades entre Repositório de Código, Processo SEI e Acervo Legado
- **Status:** Proposta
- **Contexto:** Hoje existem três pastas relacionadas: `C:\Projetos\icmbio-catalogo-entregas` (vazia), `My Drive\_projetos\01_ativos\cgov-catalogo-entregas-icmbio` (legado de 625 MB) e `CGOV\01_processos\SEI_02070.012071_2026-02_catalogo-produtos-servicos` (processo SEI oficial). Misturar código Git no Google Drive causa conflitos de sincronização (`.git`, `.venv`, caches), enquanto misturar autos SEI no repositório de código viola o `AGENTS.md` da CGOV.
- **Decisão:**
  1. `C:\Projetos\icmbio-catalogo-entregas` será o **repositório Git de engenharia** (código Python, schemas, testes, ADRs, scripts de geração, configs e base canônica estruturada em JSON/CSV/SQLite leve).
  2. `CGOV\01_processos\SEI_02070.012071_2026-02_catalogo-produtos-servicos\` será a **pasta institucional oficial** dos documentos do SEI (`documentos-sei/`), trabalho de NT (`trabalho/`), insumos congelados (`referencias/`) e entregáveis protocolados (`produtos/`).
  3. `My Drive\_projetos\01_ativos\cgov-catalogo-entregas-icmbio` permanecerá como **acervo histórico congelado (somente leitura)** durante a migração controlada, sem exclusão (regra `99_arquivo/`).
- **Consequências:** Zero corrupção de repositório Git pelo Google Drive; total aderência ao Escritório CGOV; exige um comando explícito de publicação (`catalogo publish --sei`) para copiar apenas os produtos finais validados para `01_processos/.../produtos/`.

### ADR-002 — *Single Source of Truth* em Dados Estruturados Versionáveis (não em `.xlsx`)
- **Status:** Proposta
- **Contexto:** As quatro planilhas v4 atuais possuem nomes de abas e colunas incompatíveis entre si (`Catalogo_sede`, `Catalogo_atualizado`, `Catálogo de Entregas`, `Resumo por Entrega`), dificultando *diff*, integridade referencial e consolidação.
- **Decisão:** Adotar **arquivos tabulares/estruturados canônicos (CSV/JSONL/YAML validados por Pydantic) + banco local SQLite** como *Single Source of Truth* do Catálogo Mestre. As planilhas `.xlsx` passam a ser **artefatos de entrada (ingestão)** ou **visões geradas automaticamente (exportação)**, nunca o banco primário.
- **Consequências:** *Diffs* legíveis no Git, validação automática de chaves estrangeiras e eliminação de divergências entre blocos; exige disciplina da equipe para importar revisões feitas em Excel de volta pela camada de *overrides*.

### ADR-003 — Pipeline Semântico Híbrido Assistido por IA (Abandono Definitivo de `cluster_fuzzy`)
- **Status:** Proposta (alinhada à skill `padronizar-entregas-icmbio`)
- **Contexto:** O script legado `limpeza_bases.R` utilizava distância Jaro-Winkler (`cluster_fuzzy` com limite 0,20) sobre o nome curto, o que gera falsos positivos lexicais (ex.: "fiscalização de contrato" agrupado com "fiscalização ambiental") e foi expressamente abandonado pela CGOV.
- **Decisão:** Implementar um pipeline em 3 estágios:
  1. **Determinístico (Python):** limpeza auxiliar + deduplicação **exata** por `nome + descrição` + detecção de padrões de confusão recorrente.
  2. **Semântico (IA Estruturada):** leitura conjunta de `nome + descrição + unidade` (maior peso à descrição), retornando JSON estruturado com família, entrega principal, códigos adicionais, classe diagnóstica, evidências literais e subescores da rubrica 40/25/15/20. Pode operar tanto via **sessão agêntica (Antigravity/Claude/Codex)** em lotes controlados quanto via **API LLM** com cache.
  3. **Determinístico (Python):** cálculo fechado dos coeficientes de certeza, aplicação de penalidades e faixas, incorporação de *overrides* humanos e reconciliação integral.
- **Consequências:** Máxima auditabilidade e aderência metodológica; elimina alucinação numérica em médias e pontuações; garante reprodutibilidade com cache de lotes.

### ADR-004 — Unificação Metodológica entre `padronizar-entregas-icmbio` e Auditor Semântico de Bloom (Fecha D7)
- **Status:** Proposta
- **Contexto:** A decisão pendente **D7** questiona se `padronizar-entregas-icmbio` e a proposta de Auditor Semântico de Bloom (`_taxonomia-entregas/proposta-inicial.md`) devem se fundir ou permanecer separadas.
- **Decisão:** Manter **`padronizar-entregas-icmbio` como método-núcleo** (construção do catálogo, alocação PETRVS e rubrica de certeza) e incorporar o **Auditor de Bloom como módulo complementar opcional de qualidade redacional** acionado especificamente na etapa *Decompor o RI* (UC-02), preservando ritos legais (verbos jurídicos estritos como *homologar*, *julgar*, *autorizar*).
- **Consequências:** Elimina conflito terminológico, aproveita o diagnóstico de verbos fracos/sobreposições hierárquicas sem atrasar a operacionalização do Catálogo.

### ADR-005 — Governança *Human-in-the-Loop* por Camada de *Overrides* Imutáveis
- **Status:** Proposta
- **Contexto:** No Bloco 1 (CNPC), a revisão humana alterou 52 de 389 casos (75 registros), exigindo que a decisão humana prevaleça sempre sobre a alocação automática.
- **Decisão:** Toda revisão humana (via planilha devolvida com coluna `correção` ou via interface local) é convertida em um registro append-only em `data/overrides/revisoes_humanas.jsonl` contendo `caso_id`, `campo`, `valor_anterior`, `valor_novo`, `justificativa`, `papel_revisor` (sem dado pessoal/LGPD) e `data`. O motor aplica os *overrides* **após** a inferência de IA e **antes** do recálculo de métricas.
- **Consequências:** Nenhuma revisão humana se perde em novos ciclos; histórico completo de governança pronto para auditoria interna/TCU/CGU.

### ADR-006 — Substituição Progressiva do Equalizador CGOV pelo Catálogo Mestre (Fecha D4)
- **Status:** Proposta
- **Contexto:** As NTs 01–03/2026/CGOV usaram o "Equalizador CGOV" (184 entregas-tipo) para as Gerências Regionais, mas a NT nº 03 apontou subdimensionamento dos Serviços de Apoio Temático e risco de evolução paralela ao Catálogo Mestre.
- **Decisão:** Tratar o Equalizador como uma **visão filtrada/parametrizada do Catálogo Mestre** (`aplicabilidade = GR`), incorporando suas 184 entregas na reconciliação inicial da Fase 1 e descontinuando a manutenção paralela do arquivo antigo a partir da `v1.0.0`.
- **Consequências:** Um único catálogo abastece oficinas das GR-1 a GR-5, CNPCs, UCs/NGIs e Sede.

### ADR-007 — Ponte Estruturada Catálogo Mestre ↔ Carta de Serviços (Fecha D8)
- **Status:** Proposta
- **Contexto:** A base CPS da Carta de Serviços está parada em ago/2024 e não há vínculo formal entre o Catálogo Mestre e o processo SEI `02070.009248/2026-85`.
- **Decisão:** Adicionar à entidade `EntregaMestre` os atributos `destinatario_tipo` (`interno | externo_cidadao | externo_orgao | misto`), `candidato_carta_servicos` (`bool`) e `status_carta` (`nao_aplicavel | candidato | em_validacao_unidade | confirmado_servico`). Exportar automaticamente os candidatos no formato compatível com a skill `cgov-carta-servicos` (MODO 2 — Ficha Lei nº 13.460/2017).
- **Consequências:** Fecha a lacuna central do projeto sem violar a regra de que *candidato não é serviço* até validação da unidade responsável.

### ADR-008 — Stack Tecnológica *Local-First* e Fluxo Assistido por IA
- **Status:** Proposta
- **Contexto:** O projeto será operado em Windows pela equipe da CGOV com apoio intensivo de agentes de IA (Antigravity Desktop / Claude / Codex).
- **Decisão:**
  - **Linguagem:** Python 3.12+ gerenciado com `uv` (`pyproject.toml`).
  - **Validação & Schema:** `pydantic` v2 (contratos de dados e saídas estruturadas de IA).
  - **Processamento & Persistência:** `sqlite3` (embutido) + `pandas` ou `polars` + `openpyxl` (geração/formatação `.xlsx`).
  - **CLI:** `typer` + `rich` (comandos `ingest`, `normalize`, `classify`, `apply-overrides`, `audit`, `export`, `publish`).
  - **Qualidade:** `pytest`, `ruff`, `mypy`.
  - **Interface (Fase 4):** `streamlit` (app local sem servidor externo).
  - **Camada de IA no repositório:** `AGENTS.md` próprio do repo de código + referência às skills canônicas + templates de prompt versionados em `prompts/`.
- **Consequências:** Baixa barreira de manutenção, zero custo de infraestrutura fixa, excelente ergonomia para agentes de IA escreverem e testarem código.

---

## 6. Arquitetura Técnica e Modelo de Dados

### 6.1 Arquitetura do Pipeline de Dados e IA

```mermaid
flowchart LR
    subgraph Fontes["1. Fontes Imutáveis (Somente Leitura)"]
        RI["Regimento Interno\n(Portaria 5.592/2025)"]
        CV["Cadeia de Valor\n(v2 - 90 processos)"]
        V4["Planilhas Legadas v4\n(GR, CNPC, UC, Sede)"]
        PET["Exportações PETRVS\n(CSV/XLSX sem LGPD)"]
        CPS["Base CPS / Carta\n(2024)"]
    end

    subgraph Core["2. Núcleo icmbio-catalogo-entregas (Python + SQLite)"]
        ING["Ingestor & Filtro LGPD\n(Hash SHA-256)"]
        DED["Normalizador &\nDeduplicação Exata"]
        SSOT[("Catálogo Mestre\nSSOT + SQLite/JSONL")]
        LLM["Motor Semântico IA\n(JSON Estruturado + Cache)"]
        OVR["Camada de Overrides\nHuman-in-the-Loop"]
        RUB["Motor Determinístico\nRubrica 40/25/15/20"]
        AUD["Auditor Automático\n(Reconciliação + LGPD)"]
    end

    subgraph Saidas["3. Visões e Entregáveis Institucionais"]
        XLS["Planilhas CGOV (.xlsx)\n8 abas + fórmulas"]
        PGD["Visão PGD / PETRVS\n(Substitui Equalizador)"]
        CAR["Candidatos & Fichas\nCarta de Serviços"]
        NTM["Insumos de NT (.md)\nSuíte cgov-nt-01..07"]
        APP["Painel Local\nConsulta & Curadoria"]
    end

    RI --> ING
    CV --> ING
    V4 --> ING
    PET --> ING
    CPS --> ING

    ING --> DED --> LLM --> OVR --> RUB --> AUD
    ING --> SSOT
    SSOT --> LLM
    OVR --> SSOT

    AUD --> XLS
    AUD --> PGD
    AUD --> CAR
    AUD --> NTM
    SSOT --> APP
    AUD --> APP
```

### 6.2 Modelo de Dados Conceitual (Entidade-Relacionamento)

```mermaid
erDiagram
    FAMILIA ||--o{ ENTREGA_MESTRE : agrupa
    ENTREGA_MESTRE ||--o{ VINCULO_ENTREGA_RI : fundamenta_se
    DISPOSITIVO_RI ||--o{ VINCULO_ENTREGA_RI : origina
    ENTREGA_MESTRE ||--o{ APLICABILIDADE_UORG : aplica_se_a
    PROCESSO_CV ||--o{ ENTREGA_MESTRE : produz
    ENTREGA_MESTRE ||--o{ DE_PARA_LEGADO : substitui
    ENTREGA_MESTRE ||--o| SERVICO_CARTA : desdobra_em

    REGISTRO_PETRVS }o--|| CASO_CONSOLIDADO : agrupa_exato
    CASO_CONSOLIDADO ||--o{ ALOCACAO_SEMANTICA : recebe
    ENTREGA_MESTRE ||--o{ ALOCACAO_SEMANTICA : destino_principal
    ALOCACAO_SEMANTICA ||--o{ REVISAO_HUMANA : sobrescrita_por
    CASO_CONSOLIDADO }o--o| PROPOSTA_AGREGADORA : sugere

    FAMILIA {
        string id_familia PK
        string nome
        string escopo
        string exclusoes
    }
    ENTREGA_MESTRE {
        string id_entrega PK
        string id_familia FK
        string proc_id_cv FK
        string nome_padronizado
        string descricao
        string unidade_medida
        string natureza
        string destinatario_tipo
        string status_homologacao
        string versao
    }
    DISPOSITIVO_RI {
        string id_dispositivo PK
        string artigo_inciso
        string texto_integral
        string tipo_uorg_ri
        string status_conversao
        string motivo_nao_conversao
    }
    CASO_CONSOLIDADO {
        string caso_id PK
        string chave_normalizada
        string nome_original
        string descricao_original
        int qtd_ocorrencias
    }
    ALOCACAO_SEMANTICA {
        string alocacao_id PK
        string caso_id FK
        string id_entrega_principal FK
        string ids_adicionais_json
        string classe_diagnostico
        string diagnostico_detalhado
        float coef_familia
        float coef_entrega
        float coef_diagnostico
        string faixa_certeza
        string evidencias_justificativa
    }
    REVISAO_HUMANA {
        string override_id PK
        string alocacao_id FK
        string campo_alterado
        string valor_anterior
        string valor_novo
        string justificativa
        string data_revisao
    }
```

---

## 7. Estrutura Proposta para `C:\Projetos\icmbio-catalogo-entregas`

```text
C:\Projetos\icmbio-catalogo-entregas\
├── AGENTS.md                        # Regras de engenharia e governança para agentes de IA no repo
├── README.md                        # Guia rápido, arquitetura e comandos CLI
├── pyproject.toml                   # Dependências (uv/pip), pytest, ruff, mypy
├── .gitignore                       # Ignora .env, __pycache__, data/raw/, data/out/, *.db
├── docs/
│   ├── PLANO_PROJETO.md             # Versão viva deste plano
│   ├── MODELO_DADOS.md              # Dicionário de dados detalhado
│   └── adr/                         # ADR-001 a ADR-008 em arquivos individuais
├── prompts/
│   ├── decomposicao_ri_bloom.md     # Prompt versionado UC-02 (RI + Bloom)
│   └── alocacao_semantica_v1.md     # Prompt versionado UC-04 (rubrica 40/25/15/20)
├── src/catalogo_icmbio/
│   ├── __init__.py
│   ├── cli.py                       # Interface CLI (typer): ingest, audit, export, publish
│   ├── config.py                    # Caminhos configuráveis (legado, SEI, saída)
│   ├── schemas/                     # Modelos Pydantic (Entrega, RI, Alocacao, Override, Carta)
│   ├── ingest/                      # Leitores específicos (CV, GR v4, CNPC v4, UC v4, Sede v4, PETRVS)
│   ├── normalize/                   # Limpeza auxiliar, filtro LGPD, deduplicação exata
│   ├── semantic/                    # Motor semântico + cache + guarda de confusões recorrentes
│   ├── scoring/                     # Rubrica determinística 40/25/15/20 + penalidades + faixas
│   ├── overrides/                   # Camada append-only de revisão humana + diff
│   ├── audit/                       # Reconciliação 1:1, integridade de códigos, checks LGPD
│   ├── export/                      # Geradores: XLSX CGOV, Visão PGD/GR, Carta de Serviços, MD/NT
│   └── app/                         # (Fase 4) App local Streamlit de consulta e curadoria
├── data/
│   ├── catalog/                     # SSOT versionado no Git (familias.csv, entregas.csv, vinculos_ri.csv, de_para.csv)
│   ├── overrides/                   # revisoes_humanas.jsonl (versionado no Git)
│   ├── raw/                         # (gitignored) Cópias locais ou ponteiros para fontes imutáveis
│   └── out/                         # (gitignored) Artefatos gerados (.xlsx, .md, relatórios)
└── tests/
    ├── test_lgpd_filter.py
    ├── test_dedup_reconciliation.py
    ├── test_scoring_rubric.py
    ├── test_overrides.py
    └── test_export_xlsx.py
```

---

## 8. Roadmap de Execução em Fases (WBS)

```mermaid
flowchart TD
    F0["Fase 0: Governança & Setup\n(D1–D10, SEI 012071, Scaffold Git)"] --> F1["Fase 1: Unificação do Catálogo Mestre v1.0\n(Ingestão v4 + De-Para + Reconciliação 4 Blocos)"]
    F1 --> F2["Fase 2: Motor Semântico IA + Overrides + Auditor\n(Rubrica 40/25/15/20 + Cache + Testes)"]
    F2 --> F3["Fase 3: Visões Consumidoras\n(PGD/GRs + Carta de Serviços + Cadeia de Valor/DFT)"]
    F3 --> F4["Fase 4: Curadoria Visual & Formalização SEI\n(App Local + NT Oficial via cgov-nt-01..07)"]
    F4 --> F5["Fase 5: Ciclo Contínuo\n(Governança de Mudanças RI / Novos Ciclos PGD)"]
```

| Fase | Entregáveis Principais | Critério de Pronto (DoD) | Decisões Fechadas |
|---|---|---|---|
| **Fase 0 — Governança e Fundação** | 1. Revisão da ficha `PROCESSO.md` do `SEI_02070.012071_2026-02` e `SEI_02070.009248_2026-85`.<br>2. Scaffold do repositório `C:\Projetos\icmbio-catalogo-entregas` com `AGENTS.md`, `pyproject.toml`, ADRs e testes-base.<br>3. Matriz de decisão para D1–D10. | Repositório inicializado com `pytest` rodando; ADRs aprovados; papéis das 3 pastas formalizados. | ADR-001, ADR-008, D7 |
| **Fase 1 — Catálogo Mestre Unificado (`v1.0-rc1`)** | 1. Ingestores das 5 planilhas v4 (`00_CV` a `04_Sede`).<br>2. Esquema canônico unificado (código estável + famílias consolidadas + vínculos RI M:N + `proc_id` CV).<br>3. Tabela De-Para de códigos legados (incluindo Equalizador 184 itens).<br>4. Pacotes objetivos de deliberação para os 36 casos CNPC (D1), 19 propostas UC (D2) e fechamento Sede (D3). | 100% das entregas dos 4 blocos carregadas no SSOT sem duplicidades ocultas; relatório de auditoria estrutural `PASS`. | D1, D2, D3, D4 |
| **Fase 2 — Motor Semântico IA & *Human-in-the-Loop*** | 1. Pipeline de deduplicação exata + filtro LGPD.<br>2. Motor semântico estruturado com cache + guarda de confusões recorrentes.<br>3. Módulo determinístico da rubrica 40/25/15/20.<br>4. Camada de *overrides* humanos + recálculo automático.<br>5. Reprocessamento validado das bases CNPC (569) e UC (7.450). | Reconciliação 100% das linhas; 52 revisões humanas do CNPC preservadas em `overrides/`; cobertura de testes ≥ 80%. | ADR-003, ADR-005 |
| **Fase 3 — Integração com Consumidores** | 1. Exportador `.xlsx` padrão CGOV (8 abas + fórmulas verificadas).<br>2. Visão PGD por tipo de UORG (substituindo Equalizador para GR-1 a GR-5).<br>3. Exportador de candidatos + fichas da Carta de Serviços (Lei nº 13.460/2017) com diagnóstico contra a base CPS 2024.<br>4. Extrato Cadeia de Valor ↔ Catálogo ↔ DFT. | Planilhas geradas com zero erros de fórmula; pacote Carta de Serviços pronto para consulta às unidades e juntada ao SEI `02070.009248/2026-85`. | D8, ADR-006, ADR-007 |
| **Fase 4 — Interface Local e Formalização Institucional** | 1. App local Streamlit para busca, filtro e registro de revisões humanas.<br>2. Nota Técnica oficial do Catálogo Mestre (via `cgov-nt-01-triagem` a `cgov-nt-07-conclusao`, respeitando rigorosamente o fluxo CGOV).<br>3. Publicação em `01_processos/SEI_02070.012071_2026-02.../produtos/` e atualização de índices (`gerar_indices.py`). | NT pronta para assinatura no SEI; release `v1.0.0` taggeada no Git; `PROCESSO.md` atualizado. | Fechamento `CGOV_03` |
| **Fase 5 — Operação Contínua** | 1. Rotina de atualização a cada alteração do RI ou novo ciclo PGD.<br>2. Reavaliação periódica de entregas não utilizadas (ex.: 42 itens CNPC sem uso no período). | Manual operacional de ciclo anual publicado no repositório. | Manutenção contínua |

---

## 9. Matriz de Riscos e Mitigações

| ID | Risco | Prob. | Impacto | Mitigação Concreta |
|---|---|---|---|---|
| **R-01** | **Divergência entre versões espalhadas** (planilhas v4 no legado vs. cópias em `2026-10_oficina-pgd-gr2-fortaleza`) | Alta | Alto | Na Fase 1, rodar comparador automático de hashes/conteúdo entre o legado e `05_projetos/2026-10_oficina-pgd-gr2-fortaleza` antes de congelar a linha de base. |
| **R-02** | **Vazamento de dados pessoais (LGPD)** oriundos de exportações brutas do PETRVS | Média | Crítico | Filtro de bloqueio na entrada (RNF-01) + teste automatizado obrigatório antes de qualquer commit ou exportação. |
| **R-03** | **Falsa sensação de precisão nos coeficientes de certeza** (confundir rubrica com probabilidade estatística) | Média | Médio | Rótulo explícito na aba `Metodologia` e nos relatórios; exibição dos 4 subescores e penalidades junto à nota final. |
| **R-04** | **Trava de decisões institucionais (D1, D2, D3)** atrasando o fechamento da `v1.0` | Alta | Alto | Desacoplar engenharia da deliberação: construir o SSOT com status `pendente_homologacao` e gerar cadernos de decisão enxutos (1 página por bloco) para destravar a aprovação do Coordenador. |
| **R-05** | **Sobrescrita silenciosa de revisões humanas** em reexecuções do pipeline IA | Média | Alto | Arquitetura de *overrides* append-only (ADR-005) com testes unitários garantindo precedência absoluta da decisão humana. |
| **R-06** | **Confusão entre entrega interna e serviço ao cidadão** na ponte com a Carta de Serviços | Média | Alto | Regra inviolável da skill `cgov-carta-servicos`: toda saída do motor sai rotulada como *candidato*, exigindo validação da unidade responsável antes de ir para o gov.br. |

---

## 10. Checklist de Disparo Imediato da Fase 0 (Pós-`/grill-me`)

Todas as decisões estruturantes (ADR-001 a ADR-008) e a cobertura integral das **8 tipologias organizacionais da Portaria ICMBio nº 5.592/2025** (`UC-ORG-01` a `UC-ORG-08`) estão incorporadas neste plano.

Ao confirmar o início da **Fase 0**, executaremos imediatamente:
1. **Scaffold completo em `C:\Projetos\icmbio-catalogo-entregas`:** `AGENTS.md`, `README.md`, `pyproject.toml`, `.gitignore`, `docs/PLANO_PROJETO.md`, `docs/adr/ADR-001..008.md`, pacote `src/catalogo_icmbio/` (schemas Pydantic com as 8 tipologias do RI, filtro LGPD, deduplicação exata, rubrica determinística 40/25/15/20, CLI `typer`) e bateria inicial `tests/` (`pytest`).
2. **Inventário e lista de migração do legado (`cgov-catalogo-entregas-icmbio`):** apresentação da lista exata de arquivos a copiar/migrar para o projeto e a arquivar em `99_arquivo/`, **aguardando sua confirmação explícita** antes de qualquer movimentação em lote (regra `AGENTS.md` da CGOV).
3. **Atualização controlada das fichas `PROCESSO.md`:** proposta de preenchimento dos campos `⚠️` em `SEI_02070.012071_2026-02_catalogo-produtos-servicos` e `SEI_02070.009248_2026-85_carta-servicos-icmbio`.

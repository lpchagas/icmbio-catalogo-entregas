# Catálogo de Produtos e Serviços do Instituto Chico Mendes de Conservação da Biodiversidade (ICMBio)

Repositório técnico, metodológico e documental da **Coordenação de Governança (CGOV/CGGE/ICMBio)** para a construção, consolidação, auditoria e atualização contínua do **Catálogo de Produtos e Serviços do ICMBio (versão `v1.0.0`)**, fundamentado no Regimento Interno do Instituto (**Portaria ICMBio nº 5.592, de 11 de dezembro de 2025**, Art. 37, parágrafo único, inciso VI).

Este repositório reúne o código-fonte, a documentação de planejamento do projeto (casos de uso, requisitos, modelos de dados e registros de decisão), o catálogo estruturado e os testes automatizados — aberto para fins de **transparência institucional, rastreabilidade metodológica e contribuições** das equipes do ICMBio.

---

## 1. Para que serve o Catálogo? (Visão para a Área de Negócios)

O Catálogo de Produtos e Serviços oferece uma **lista única, padronizada e fundamentada no Regimento Interno** das entregas (produtos, serviços, resultados ou estados verificáveis) realizadas pelas diferentes unidades do ICMBio — da Sede às Unidades de Conservação em campo.

Ele atende simultaneamente a quatro frentes institucionais:

1. **PGD / PETRVS (IN ICMBio nº 14/2025):** serve de referência única para que gestores de qualquer unidade elaborem seus Planos de Entregas com linguagem clara e comparável, substituindo progressivamente o instrumento regional anterior (*Equalizador CGOV*).
2. **Cadeia de Valor e Dimensionamento da Força de Trabalho — DFT (Portaria SEDGG/ME nº 7.888/2022; SEI `02070.005259/2024-24`):** conecta cada entrega aos 90 processos da Cadeia de Valor do ICMBio e às unidades de medida de volume.
3. **Carta de Serviços ao Usuário (Lei nº 13.460/2017; Decreto nº 9.094/2017; SEI `02070.009248/2026-85`):** identifica entregas voltadas ao público externo como *candidatas* à Carta de Serviços, sempre sujeitas à validação formal da unidade responsável (*candidato não é serviço confirmado*).
4. **Ciclo Contínuo de Atualização via PETRVS:** permite analisar periodicamente (em ciclos mensais) as exportações dos Planos de Entregas do PETRVS, medir aderência, identificar novas demandas recorrentes e evoluir o catálogo sem retrabalho manual.

---

## 2. Histórico do Trabalho da CGOV (Maio a Novembro de 2026)

O Catálogo `v1.0.0` é resultado de um esforço contínuo conduzido pela própria equipe da **CGOV/CGGE** desde maio de 2026:

- **19/05/2026 — Oficina COAGR/GRs e NT nº 01/2026/CGOV:** início das extrações e análises semânticas das entregas registradas no PETRVS pela CGOV, acompanhadas da primeira referência regional (*Equalizador CGOV*, 184 entregas-tipo).
- **Maio a setembro de 2026 — Construção por blocos organizacionais (`v1` a `v4`/`v5`):** a equipe da CGOV decompôs o Regimento Interno (Portaria nº 5.592/2025) e elaborou as planilhas consolidadas por bloco organizacional (Sede, Gerências Regionais, Centros Nacionais de Pesquisa e Conservação e Unidades de Conservação/NGIs), documentadas no relatório interno de **07/08/2026**, nas **NTs nº 02/2026/CGOV** (19/08/2026) e **nº 03/2026/CGOV** (rascunho v2, 10/09/2026 — piloto GR-2) e nas planilhas `v4`/`v5` (04/09/2026).
- **14/09/2026 — Centralização do acervo:** unificação física das frentes de PGD/GRs, Catálogo por blocos e Carta de Serviços para superar a fragmentação entre planilhas paralelas.
- **Novembro de 2026 — Unificação `v1.0-rc1`:** consolidação dos quatro blocos elaborados pela CGOV em um único **Catálogo de Produtos e Serviços do ICMBio (`v1.0-rc1`)**, cobrindo as **8 tipologias organizacionais do Regimento Interno** (497 entregas únicas, 12 famílias, 780 vínculos de aplicabilidade e 2.645 vínculos ao RI).
- **29/11/2026 — Promoção a `v1.0.0`:** complementação dos 4 itens do bloco de UCs/NGIs que estavam sem identificador (tipo e referência ao RI). A versão vigente reúne 497 entregas, 12 famílias, 780 vínculos de aplicabilidade e 2.655 vínculos ao RI.

---

## 3. Como funciona a classificação (em linguagem simples)

Para evitar erros de agrupamento automático por mera semelhança de palavras (por exemplo, confundir *fiscalização de contratos administrativos* com *fiscalização ambiental*), o método adotado pela CGOV funciona em três etapas transparentes:

1. **Limpeza e agrupamento exato (com proteção LGPD):** o sistema verifica a ausência de dados pessoais (nomes, CPFs, matrículas ou e-mails) e agrupa apenas registros com texto idêntico de nome e descrição, garantindo que nenhum registro do PETRVS seja perdido na contagem.
2. **Classificação pelo sentido e avaliação transparente de certeza:** cada entrega é lida em conjunto (`nome + descrição + unidade`, com maior peso para a descrição) e classificada em quatro situações (*Correspondência direta*, *Aproximada*, *Entrega composta* ou *Sem correspondência significativa*). A qualidade do encaixe é pontuada por uma régua transparente de quatro critérios (40% objeto/resultado, 25% evidência na descrição, 15% aplicabilidade à unidade e 20% distinção frente a alternativas) — um indicador auditável de clareza, e não uma probabilidade estatística.
3. **Precedência da revisão humana:** toda correção feita por analistas ou gestores (em planilha Excel devolvida ou no aplicativo local de curadoria) fica registrada em histórico permanente (`data/overrides/revisoes_humanas.jsonl`) e **sempre prevalece** sobre reclassificações automáticas futuras.

---

## 4. Documentação de Planejamento e Arquitetura

Toda a documentação técnica e de governança está organizada neste repositório:

- [docs/PLANO_PROJETO.md](docs/PLANO_PROJETO.md) — visão do produto, escopo, **10 Casos de Uso gerais + 8 Casos de Uso por tipologia do Regimento Interno**, **14 Requisitos Funcionais (RF)**, **10 Requisitos Não Funcionais (RNF)** e modelo de dados.
- [docs/adr/](docs/adr/) — Registros de Decisão Arquitetural (`ADR-001` a `ADR-008`).
- [docs/DECISOES_PENDENTES.md](docs/DECISOES_PENDENTES.md) — registro das decisões institucionais (`D1`–`D4` fechadas; `D8` estruturada para consulta às unidades).
- [prompts/](prompts/) — roteiros versionados utilizados na etapa de análise semântica.
- `data/catalog/` — base estruturada do Catálogo (`entregas.csv`, `familias.csv`, `aplicabilidade_uorg.csv`, `vinculos_ri.csv`, `de_para_legado.csv`).
- `data/overrides/` — trilha *append-only* de revisões humanas (`revisoes_humanas.jsonl`, zero dados pessoais).
- `src/catalogo_icmbio/` — núcleo Python (ingestão, normalização/LGPD, motor semântico, rubrica determinística, importador de *diff* Excel, exportadores institucionais, aplicativo local Streamlit e publicador SEI).
- `tests/` — suíte automatizada (`38` testes validando reconciliação 1:1, fórmulas Excel e conformidade LGPD).

---

## 5. Proteção de Dados (LGPD) e Segurança

- **Zero dados pessoais:** nenhuma tabela, log, revisão ou planilha publicada contém nomes, CPFs, matrículas SIAPE ou e-mails de servidores (validado automaticamente por testes).
- **Zero conexão direta a sistemas internos:** este projeto nunca armazena credenciais nem acessa diretamente o PETRVS ou o SEI; opera exclusivamente sobre arquivos exportados localmente (`data/raw/`, mantido fora do controle de versão).

---

## 6. Uso Rápido (Ambiente Local)

```powershell
# Instalar em modo editável (com interface local Streamlit)
python -m pip install -e ".[app]"

# Executar toda a suíte de testes automatizados
python -m unittest discover -s tests -v

# Consultar informações e comandos da CLI
python -m catalogo_icmbio.cli info

# Abrir o aplicativo local de consulta e curadoria (Streamlit)
python -m catalogo_icmbio.cli app --port 8501
```

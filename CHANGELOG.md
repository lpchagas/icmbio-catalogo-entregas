# Changelog

Mudanças do Catálogo de Produtos e Serviços do ICMBio e do código que o gera.
A versão do catálogo segue SemVer (RNF-07 em [docs/PLANO_PROJETO.md](docs/PLANO_PROJETO.md)).

## Correções sobre a v1.0.0 — 2026-12-13 (tag `sei-2026-12-13`)

A versão do catálogo continua `1.0.0`: entregas, famílias, aplicabilidades e
vínculos ao Regimento Interno não mudaram.

### Versão a partir de uma única fonte (commit `09674ae`)

- Rótulos e nomes de arquivo dos exportadores, do aplicativo local e da publicação
  passam a derivar de `catalogo_icmbio.__version__`. Saídas que ainda saíam como
  `v1.0-rc1` passam a sair como `v1.0.0`.
- Nomes de arquivo alterados: `visao_pgd_grs_v1.0.0.xlsx` e
  `00_diagnostico_unificacao_v1.0.0.md`.
- O pacote Python lê a versão do mesmo lugar (`pyproject.toml`).
- README atualizado para a `v1.0.0`.

### Status das entregas (commit `85c9e7b`)

- O status das 497 entregas passa a `consolidada_cgov`, que indica consolidação
  pela Coordenação de Governança.
- Planilhas geradas a partir do catálogo passam a exibir o novo valor.

### Atenção

A tag `v1.0.0` aponta para os dados anteriores a estas correções. Para o conteúdo
corrigido, use a tag `sei-2026-12-13`.

## v1.0.0 — 2026-11-29

- Catálogo unificado dos quatro blocos (Sede, Gerências Regionais, Centros
  Nacionais de Pesquisa e Conservação e Unidades de Conservação/NGIs): 497
  entregas em 12 famílias, 780 vínculos de aplicabilidade (8 tipologias do
  Regimento Interno) e 2.655 vínculos ao Regimento Interno (Portaria ICMBio
  nº 5.592/2025).
- Complementados os 4 itens do bloco de UCs/NGIs que estavam sem código, tipo ou
  referência ao Regimento Interno.
- Motor de classificação com rubrica auditável, camada de revisão humana,
  exportadores institucionais, aplicativo local de curadoria e publicação
  controlada.

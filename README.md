# Catálogo de Entregas e Serviços do ICMBio (`icmbio-catalogo-entregas`)

Plataforma *local-first* de engenharia de dados e curadoria assistida por IA da **Coordenação de Governança (CGOV/CGGE/ICMBio)** para estabelecer o **Catálogo Mestre de Entregas e Serviços do ICMBio** como Fonte Única de Verdade (*Single Source of Truth*), fundamentado na **Portaria ICMBio nº 5.592/2025** (Regimento Interno).

## Consumidores Institucionais
1. **PGD / PETRVS** (IN ICMBio nº 14/2025) — substitui progressivamente o Equalizador CGOV com visões parametrizadas por tipologia de UORG.
2. **Cadeia de Valor e DFT / SISDIP** (Portaria SEDGG/ME nº 7.888/2022; SEI `02070.005259/2024-24`).
3. **Carta de Serviços ao Usuário** (Lei nº 13.460/2017; Decreto nº 9.094/2017; SEI `02070.009248/2026-85`).
4. **Governança e Formalização SEI** (SEI `02070.012071/2026-02`; Entrega PGD `CGOV_03`).

## Estrutura do Projeto
- `docs/PLANO_PROJETO.md` — plano estruturado aprovado (casos de uso, RF/RNF, arquitetura, roadmap).
- `docs/adr/` — Architecture Decision Records (`ADR-001` a `ADR-008`).
- `prompts/` — prompts versionados para decomposição RI+Bloom e alocação semântica.
- `src/catalogo_icmbio/` — núcleo Python (schemas Pydantic, normalização/LGPD, rubrica 40/25/15/20, overrides humanos, auditoria e CLI).
- `data/catalog/` — SSOT versionado em CSV/JSONL.
- `data/overrides/` — camada append-only de revisões humanas (`revisoes_humanas.jsonl`).
- `tests/` — testes automatizados de LGPD, reconciliação, rubrica e overrides.

## Uso Rápido
```powershell
# Sincronizar ambiente com uv (quando online)
uv sync

# Rodar testes (funciona inclusive com Python 3.12 stdlib + pydantic)
python -m unittest discover -s tests -v

# Verificar CLI
$env:PYTHONPATH="src"; python -m catalogo_icmbio.cli info
```

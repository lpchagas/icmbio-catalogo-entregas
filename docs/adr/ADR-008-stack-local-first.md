# ADR-008 — Stack Tecnológica Local-First (Python 3.12+, uv, Pydantic, SQLite, Streamlit)

- **Status:** Aprovada (29/11/2026)
- **Decisão:** Utilizar Python 3.12+ gerenciado por `uv`, validação de contratos com `pydantic` v2, persistência local em `sqlite3` + CSV/JSONL, geração de planilhas com `openpyxl`, testes automatizados (`pytest`/`unittest`) e painel local de consulta/curadoria em `streamlit` na Fase 4.
- **Consequências:** Portabilidade total em estações Windows sem infraestrutura de servidor; alta ergonomia para desenvolvimento assistido por IA.

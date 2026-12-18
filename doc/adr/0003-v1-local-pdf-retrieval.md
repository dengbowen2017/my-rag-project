# ADR 0003 · Local PDF retrieval

Accepted on December 17, 2026.

V0 can answer a question but cannot locate supporting passages. The owner approved two optional CLI modes. `--search` ranks local PDF passages by distinct keyword overlap. `--rag` sends those passages to the existing Gemini client and resolves numbered references to PDF pages. A positional question alone retains V0 behavior.

Using pypdf avoids manually transcribing excerpts. Parsing on each invocation costs time and may distort columns, formulas and word boundaries. An index or embedding service would add infrastructure beyond V1. Compare top-five results with the [fixed questions](../plans/v1/plan.md#fixed-evaluation-questions), inspect cited pages and test abstention.

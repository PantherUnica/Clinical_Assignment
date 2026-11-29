# Decision records

One file per decision that affects more than one phase. Format: context, options, choice, consequences,
status. Status values: **Proposed** (Claude's recommendation, not yet accepted), **Accepted** (the user
agreed, with date), **Superseded** (replaced by a later record), **Open** (deliberately undecided until
measured).

| ID | Decision | PRD item | Status |
|---|---|---|---|
| [ADR-001](ADR-001-language-and-api.md) | Python 3.12, uv, FastAPI, Pydantic | OQ-8, NFR-010 | Proposed |
| [ADR-002](ADR-002-data-stores.md) | One Postgres 16 server with pgvector; four separated databases | OQ-3, OQ-5, DP-004 | Proposed |
| [ADR-003](ADR-003-retrieval.md) | Hybrid retrieval: full text plus vectors, rank fusion, local re-ranker | FR-008, FR-009, OQ-2 | Proposed |
| [ADR-004](ADR-004-textbook-store.md) | Textbook store as passages linked to concept codes, not a graph engine (**PRD change**) | OQ-4, FR-009 | Proposed, needs PRD sign-off |
| [ADR-005](ADR-005-orchestration.md) | Own small asyncio DAT runtime with rule-based routing | OQ-6, D-1 | Proposed |
| [ADR-006](ADR-006-model-gateway.md) | One model gateway; local by default; outside providers opt-in | OQ-1, NFR-010, AI-001 | Proposed |
| [ADR-007](ADR-007-user-interface.md) | Streamlit for internal testing, a React web app for the product | UX-001..010 | Proposed |
| [ADR-008](ADR-008-model-choice.md) | Which answer, embedding and re-ranker models | OQ-1, OQ-2 | Open until Phase 3 measurements |
| [ADR-009](ADR-009-audit-fail-closed.md) | Audit is append-only, hash chained, and its failure blocks the answer | FR-022, SAF-007, SD-7 | Proposed |

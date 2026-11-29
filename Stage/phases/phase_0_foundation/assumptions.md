# Phase 0 assumptions and decisions

Cross-phase decisions are in [`../../docs/decisions/`](../../docs/decisions/).

## Decisions made in this phase

| ID | Decision | Options considered | Why | Status |
|---|---|---|---|---|
| P0-D1 | Task status lives only in phase `tasks.md` files; `Stage/tasks.md` holds phase status and blockers | One big tracker; status in cards | Two places for one status always drift | Accepted (plan) |
| P0-D2 | `plot.py` uses only the Python standard library | Rich, Typer, Mermaid CLI | Must run before any setup, on Python 3.12 and 3.14 | Accepted (plan) |
| P0-D3 | Package manager `uv`, Python 3.12 | pip + venv; conda; Poetry | Fast, one lock file, installs its own Python without touching 3.14 | Proposed in ADR-001 |
| P0-D4 | Four Postgres databases in one server, with separate roles | One database with schemas; four servers | Real separation (DP-004) at low memory cost on a 15 GB laptop | Proposed in ADR-002 |
| P0-D5 | Audit is append only and hash chained; audit failure blocks the answer | Best-effort logging; external log service | PRD makes audit required (FR-022) and asks for tamper resistance (SD-7) | Proposed (assumption A-7) |
| P0-D6 | Migrations written as plain numbered SQL files with a small runner | Alembic; yoyo | Few tables, raw SQL is easy to review; the runner is tested | Proposed |

## Assumptions

| ID | Assumption | If wrong |
|---|---|---|
| P0-A1 | Docker Desktop runs on this machine and can pull public images | Postgres runs another way (installer or WSL); plan updated |
| P0-A2 | A pinned `pgvector/pgvector` image with Postgres 16 is available | Build an image from the official Postgres image |
| P0-A3 | GitHub is the remote for CI | The CI file is adapted to the real host |

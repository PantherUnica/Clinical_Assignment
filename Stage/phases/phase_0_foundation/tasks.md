# Phase 0 tasks

The only place Phase 0 task status lives. Cards with full detail are in [`phase.md`](phase.md).
Status values and meanings are in [`../../ground.md`](../../ground.md) section 7.
`Depends` lists task IDs separated by commas, or `-`. Keep the column layout unchanged: `plot.py` reads it.

`IN_REVIEW` with reviewer `User` means Claude has finished and tested the task and is waiting for the user's approval.

### P0-T01 Working system

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P0-T01.1 | Repo rules: CLAUDE.md, ground_rules.md | Claude | - | VERIFIED | User | Both files written; user moved on to Phase 1 on 2026-12-09 without wording changes |
| P0-T01.2 | Stage files: CLAUDE, ground, assumptions, notes, tasks, PLAN | Claude | P0-T01.1 | VERIFIED | User | Six files written; resume steps in Stage/CLAUDE.md; used to resume on 2026-12-09 |
| P0-T01.3 | Phase files: README and Phase 0 folder | Claude | P0-T01.2 | VERIFIED | User | phases/README.md plus five Phase 0 files; plot.py --check: every card has one row |
| P0-T01.4 | plot.py and flow diagrams | Claude | P0-T01.3 | VERIFIED | User | 11 tests incl. isolated run with no packages; docs/FLOW.md generated; --check in check.ps1 |

### P0-T02 Decisions and traceability

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P0-T02.1 | Decision records (ADR-001 to ADR-009) | Claude | P0-T01.2 | VERIFIED | User | Nine records plus index; all still Proposed or Open, none accepted without the user; acceptance stays open as ST-4 |
| P0-T02.2 | Open decisions list with owners | Claude | P0-T02.1 | VERIFIED | User | docs/open_decisions.md: every Stage blocker and PRD open item has an owner or UNASSIGNED |
| P0-T02.3 | Requirement traceability CSV and check | Claude | P0-T01.3 | VERIFIED | User | 90 requirements mapped (89 MVP, 1 FUTURE); check_traceability.py in check.ps1; 28 tests pass |
| P0-T02.4 | Risk and licence registers | Claude | P0-T02.2 | VERIFIED | User | risks.md: 32 risks (STG-R16 added after the security re-review), 5 Critical; licences.md: 33 rows, 0 cleared |

### P0-T03 Toolchain

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P0-T03.1 | Python 3.12 environment via uv, outside OneDrive | Claude | - | VERIFIED | User | uv 0.13.10; Python 3.12.16 in %LOCALAPPDATA%\vetai\venv |
| P0-T03.2 | pyproject and lock file | Claude | P0-T03.1 | VERIFIED | User | pyproject.toml and uv.lock; uv sync from lock succeeded; package imports |
| P0-T03.3 | Quality tools: ruff, mypy, pytest markers | Claude | P0-T03.2 | VERIFIED | User | Planted unused import and type error each failed ruff and mypy (exit 1); clean tree passes |
| P0-T03.4 | Repo hygiene: gitignore, env example, secret and file check | Claude | - | VERIFIED | User | 8 tests: planted key, connection password, PDF, .env, large file caught; Stage clean |

### P0-T04 Local services

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P0-T04.1 | Postgres 16 with pgvector in Docker | Claude | P0-T03.4 | VERIFIED | User | pgvector 0.8.1-pg16 pinned by digest; healthy; 127.0.0.1:55432 only; statement text not logged |
| P0-T04.2 | Four separated databases and least-privilege roles | Claude | P0-T04.1 | VERIFIED | User | 15 role tests plus review tests: app cannot reach postgres/template1 or create TEMP tables |
| P0-T04.3 | Versioned migrations | Claude | P0-T04.2 | VERIFIED | User | Up, down, up on scratch copies; migration SQL now tracked by git; missing files fail loudly |
| P0-T04.4 | Backup and restore scripts | Claude | P0-T04.3 | VERIFIED | User | Snapshot dump; unsafe targets refused; tampered dump refused before the target is touched |

### P0-T05 Contracts and configuration

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P0-T05.1 | Typed settings | Claude | P0-T03.2 | VERIFIED | User | 12 tests: bad passwords and hosts refused; API settings hold no admin password; env file outside repo |
| P0-T05.2 | Response contract | Claude | P0-T05.1 | VERIFIED | User | Answer needs citations and matching [n] markers; five response kinds round trip |
| P0-T05.3 | Internal contracts: claim, citation, child return, pharmacology | Claude | P0-T05.2 | VERIFIED | User | 22 safety tests: dose without species, wrong-species dose, dose plus no_data all rejected |
| P0-T05.4 | Model gateway interface with fake provider | Claude | P0-T05.1 | VERIFIED | User | Outside provider cannot be built while disabled (safety test); fake provider records usage |

### P0-T06 Audit and logging

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P0-T06.1 | Append-only, hash-chained audit schema | Claude | P0-T04.3, P0-T05.3 | VERIFIED | User | Triggers stop the owner too; DB refuses forged, forked, out-of-order inserts; limits in ADR-009 |
| P0-T06.2 | Audit writer, fail closed, reconstruction | Claude | P0-T06.1 | VERIFIED | User | Outage or any error returns blocked/503; stuck lock fails in under 5 s; --expect-head anchor |
| P0-T06.3 | Structured logs with redaction | Claude | P0-T05.1 | VERIFIED | User | Values limited to short tokens; uvicorn and psycopg routed through redaction; question text absent |

### P0-T07 Walking skeleton

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P0-T07.1 | FastAPI service: health, ready, query endpoint | Claude | P0-T05.2, P0-T06.2 | VERIFIED | User | Streamed 413 stops early; 422 never echoes input; docs off in production; 127.0.0.1 only |
| P0-T07.2 | Stub query end to end with reconstruction | Claude | P0-T07.1 | VERIFIED | User | Re-run after fixes: live query fe56766c rebuilt; correct head anchor passes, wrong one exits 2 |

### P0-T08 Checks automation

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P0-T08.1 | Single check command | Claude | P0-T03.3, P0-T02.3, P0-T03.4 | VERIFIED | User | scripts/check.ps1 exit 0 on 2026-11-29: hygiene, trackers, traceability, format, lint, mypy, 186 tests |
| P0-T08.2 | CI workflow | Claude | P0-T08.1 | VERIFIED | User | Done-when met: valid YAML mirroring check.ps1. CI has NOT run (branch not pushed as of 2026-12-09); action SHAs wait on ST-5 |

### P0-T09 Phase close

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P0-T09.1 | Integrated review and exit report | Claude | P0-T01.4, P0-T02.4, P0-T04.4, P0-T05.4, P0-T06.3, P0-T07.2, P0-T08.2 | VERIFIED | User | Security review: 12 findings fixed (CI SHA pin waits on ST-5); re-review points fixed; evals/reports/phase_0_exit.md; re-run 2026-12-09: check.ps1 exit 0, 187 passed |
| P0-T09.2 | Handover: trackers, git commands, stop | Claude | P0-T09.1 | VERIFIED | User | User instructed the start of Phase 1 on 2026-12-09 (taken as Phase 0 approval); ST-3 to ST-7 remain open |

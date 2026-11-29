# Phase 0 · Foundation

**Objective.** Build the working system and a safe, auditable skeleton that every later phase plugs into:
rules and trackers, decisions and traceability, a reproducible Python toolchain, separated databases,
typed contracts, an append-only audit log, and a stub query that goes end to end.

**Entry.** Plan approved by the user (2026-11-29).
**Branch.** `phase/0-foundation` (the user creates it; see `notes.md` for commands).
**Size.** Small. **Clinical content.** None. No model, book text or patient data is used in this phase.

**Exit test (all must hold):**
1. One command starts the local stack (database plus service).
2. One command runs every check (format, lint, types, tests, traceability) and it passes.
3. A stub query returns a response that matches the contract, and the full query can be reconstructed
   from the audit log alone.
4. `python plot.py --check` passes and its output matches the trackers.

Status for every card below is in [`tasks.md`](tasks.md). Owner is Claude and reviewer is User unless stated.

---

## P0-T01 · Working system

### P0-T01.1 Repo rules
- **Traces to:** Master PRD §I (governance), §M (change management); Operating Protocol §2.
- **Depends on:** plan approval.
- **Steps:** write root `CLAUDE.md` (read order, folder map) and `ground_rules.md` (safety, honesty,
  ask-first, git, data, protected folders, code, writing).
- **Deliverable:** `../../../CLAUDE.md`, `../../../ground_rules.md`.
- **Tests:** each rule appears in one place only; every link resolves.
- **Done when:** the user approves the wording (approval may come at phase end).
- **Watch out:** keep them short enough to be read every session; no secrets or personal data.

### P0-T01.2 Stage files
- **Traces to:** Operating Protocol §2, §7, §8.
- **Depends on:** P0-T01.1.
- **Steps:** write `Stage/CLAUDE.md`, `ground.md`, `assumptions.md`, `notes.md`, `tasks.md`; copy the
  plan to `docs/PLAN.md`.
- **Deliverable:** the six files.
- **Tests:** a reader with no chat history can answer "where are we and what is next" from the files.
- **Done when:** the check above passes; no status is written in two places.
- **Watch out:** status lives only in `tasks.md` files.

### P0-T01.3 Phase files
- **Traces to:** Backlog epics EP-1..EP-15; Master PRD §C.
- **Depends on:** P0-T01.2.
- **Steps:** write `phases/README.md` (outline of all eight phases, marked provisional after Phase 0);
  write this folder's five files.
- **Deliverable:** `phases/README.md`, `phase_0_foundation/{phase,ground,tasks,assumptions,notes}.md`.
- **Tests:** every card in this file has exactly one row in `tasks.md` (checked by `plot.py --check`).
- **Done when:** the check passes.
- **Watch out:** later phases stay outlines until they are about to start.

### P0-T01.4 `plot.py` and flow diagrams
- **Traces to:** Operating Protocol §2 (`plot.py`); user request for diagrams.
- **Depends on:** P0-T01.3.
- **Steps:** standard-library Python that reads `Stage/tasks.md` and every phase `tasks.md`; prints the
  build flow, phase and task status, open blockers and the next ready task; `--diagram` writes
  `docs/FLOW.md` (Mermaid diagrams for the build flow, the current phase, and the product question
  flow); `--check` validates the trackers.
- **Deliverable:** `plot.py`, `docs/FLOW.md`, tests in `tests/unit/test_plot.py`.
- **Tests:** runs on Python 3.12 and 3.14 with no packages; a malformed row is reported, not skipped;
  an unknown dependency fails `--check`; "next" only offers tasks whose dependencies are verified.
- **Done when:** output matches the trackers by inspection, and tests pass.
- **Watch out:** must keep working before any setup, so no third-party imports.

## P0-T02 · Decisions and traceability

### P0-T02.1 Decision records
- **Traces to:** Master PRD §J; PRD OQ-1..OQ-8; NFR-010.
- **Depends on:** P0-T01.2.
- **Steps:** one record per cross-phase decision: ADR-001 language and API; ADR-002 data stores;
  ADR-003 retrieval; ADR-004 textbook store (passages linked to codes, instead of a graph engine);
  ADR-005 agent orchestration; ADR-006 model gateway; ADR-007 user interface; ADR-008 model choice
  (stays open until measured); ADR-009 audit is append-only and fail closed. Each has context,
  options, choice, consequences, status.
- **Deliverable:** `docs/decisions/ADR-00N-*.md` and an index.
- **Tests:** every record has a status, and every `Accepted` one names who accepted it.
- **Done when:** none is marked accepted without the user; the PRD wording change in ADR-004 is flagged
  as a PRD change needing sign-off.
- **Watch out:** a record is proposed until the user accepts it.

### P0-T02.2 Open decisions
- **Traces to:** Master PRD §J; Validation D-1..D-6; AI/ML VD-1..VD-6; Security SD-1..SD-10;
  Production PD-1..PD-7; UD-1.
- **Depends on:** P0-T02.1.
- **Steps:** list every open decision with owner, the phase that needs it, and current proposal.
- **Deliverable:** `docs/open_decisions.md`.
- **Tests:** every blocker in `Stage/tasks.md` appears; every item has an owner or `UNASSIGNED`.
- **Done when:** the list is complete against the PRD sources.

### P0-T02.3 Requirement traceability
- **Traces to:** PRD §10, §11, §15–§17, §19; AI/ML E-1..E-12 and S-1..S-10.
- **Depends on:** P0-T01.3.
- **Steps:** CSV mapping every requirement ID to phase, task, planned test and status; a check script.
- **Deliverable:** `docs/traceability.csv`, `scripts/check_traceability.py`, its unit test.
- **Tests:** the script fails if any MVP requirement has no phase, or if a mapped task ID does not exist
  in Phase 0 trackers (later-phase IDs are checked once those phases are planned).
- **Done when:** zero unmapped requirements.
- **Watch out:** FUTURE items (FR-019, image interpretation) are listed and marked FUTURE, not dropped.

### P0-T02.4 Risks and licences
- **Traces to:** PRD §20 (R-1..R-10), DP-006, D-11; Security RS-1..RS-12.
- **Depends on:** P0-T02.2.
- **Steps:** risk register (likelihood, impact, mitigation, owner, phase); licence register for every
  source (17 books, SNOMED CT, VeNom, LOINC, PubMed Central, models).
- **Deliverable:** `docs/risks.md`, `docs/licences.md`.
- **Tests:** every book in `PoC/books/library_manifest.json` appears; nothing is marked cleared without proof.
- **Done when:** unlicensed items show `NOT CLEARED`.
- **Watch out:** say plainly which files came from PDFDrive and VetBooks.ir.

## P0-T03 · Toolchain

### P0-T03.1 Python environment
- **Traces to:** finding F8, F10.
- **Depends on:** user approval to install.
- **Steps:** list what will be installed and its size; install `uv`; let it install Python 3.12;
  create the virtual environment **outside OneDrive** (`%LOCALAPPDATA%\vetai\venv`).
- **Deliverable:** working environment; setup steps in `Stage/README.md`.
- **Tests:** `python --version` reports 3.12 inside the environment; imports work.
- **Done when:** a fresh setup from the README works.
- **Watch out:** do not touch the system Python 3.14 or `PoC/`.

### P0-T03.2 Project and lock file
- **Traces to:** NFR-010.
- **Depends on:** P0-T03.1.
- **Steps:** `pyproject.toml` with a `src/vetai` package; minimal runtime and dev dependencies; lock file.
- **Deliverable:** `pyproject.toml`, `uv.lock`, `src/vetai/__init__.py`.
- **Tests:** a clean sync from the lock file succeeds.
- **Done when:** the package imports.
- **Watch out:** machine-learning packages are added only in the phase that uses them.

### P0-T03.3 Quality tools
- **Traces to:** Testing strategy §2, §7.
- **Depends on:** P0-T03.2.
- **Steps:** formatter and linter (ruff), type checker (mypy, strict on `src/`), pytest with markers
  `unit`, `integration`, `safety`; one check command.
- **Deliverable:** settings in `pyproject.toml`; `scripts/check.ps1`.
- **Tests:** a planted lint error and a planted type error each make the check fail.
- **Done when:** the check passes on clean code and fails on planted errors.
- **Watch out:** safety tests run by default and can never be skipped by a default setting.

### P0-T03.4 Repo hygiene
- **Traces to:** Security §2.6 (secrets), DP-006.
- **Depends on:** none.
- **Steps:** `Stage/.gitignore`, `.gitattributes`, `.env.example`; a check that blocks secrets and large
  or forbidden files (PDF, model weights, dumps).
- **Deliverable:** the three files and `scripts/check_repo.py` with its test.
- **Tests:** a dummy key and a dummy PDF are both caught.
- **Done when:** the check is part of the single check command.
- **Watch out:** never open `PoC/.env`.

## P0-T04 · Local services

### P0-T04.1 Postgres with pgvector
- **Traces to:** DP-004; ADR-002.
- **Depends on:** P0-T03.4; Docker running; user approval to pull the image.
- **Steps:** `docker-compose.yml` with a pinned Postgres 16 plus pgvector image, a named Docker volume
  (stored by Docker, not in OneDrive), port bound to `127.0.0.1` only, health check, memory limit.
- **Deliverable:** `docker-compose.yml`.
- **Tests:** start, stop, start again; data still there.
- **Done when:** health check passes after restart.
- **Watch out:** the laptop has 15 GB RAM; keep the database limit modest.

### P0-T04.2 Separated stores and roles
- **Traces to:** DP-003, DP-004, Security §1 (C1, C4, C5).
- **Depends on:** P0-T04.1.
- **Steps:** four databases: `vetai_knowledge`, `vetai_patient`, `vetai_agent_state`, `vetai_audit`.
  Roles with least privilege: the service reads knowledge, reads and writes patient and agent state, and
  can only insert into audit (no update or delete).
- **Deliverable:** init SQL and role scripts.
- **Tests:** each forbidden action (service updating audit, service writing knowledge, cross-database
  access) is refused.
- **Done when:** every refusal is proven by a test.

### P0-T04.3 Migrations
- **Traces to:** NFR-009 (provenance never lost).
- **Depends on:** P0-T04.2.
- **Steps:** versioned migrations per database; first migrations create the audit table and the
  knowledge-source table (with licence and date columns).
- **Deliverable:** migration files and a runner.
- **Tests:** empty to latest, and latest back to empty.
- **Done when:** both directions pass.

### P0-T04.4 Backup and restore
- **Traces to:** Production plan §1 (rollback), Engineering §13.
- **Depends on:** P0-T04.3.
- **Steps:** scripts to dump and restore each database to a folder outside OneDrive.
- **Deliverable:** `scripts/backup.ps1`, `scripts/restore.ps1`.
- **Tests:** restore into an empty database gives identical row counts.
- **Done when:** the round trip is verified.
- **Watch out:** restore refuses to overwrite a non-empty database unless told to.

## P0-T05 · Contracts and configuration

### P0-T05.1 Settings
- **Traces to:** NFR-010.
- **Depends on:** P0-T03.2.
- **Steps:** typed settings loaded from `.env` and environment; refuse to start on missing or invalid
  values; secrets held as secret types.
- **Deliverable:** `src/vetai/config.py`.
- **Tests:** missing value, bad value, secret not shown in `repr` or logs.
- **Done when:** tests pass.

### P0-T05.2 Response contract
- **Traces to:** FR-015, correction C-2, FR-020, FR-021.
- **Depends on:** P0-T05.1.
- **Steps:** response types: `answer` `{answer, citations[], confidence, flags[], soap?}`,
  `needs_clarification` `{options[]}`, `out_of_scope` `{reason}`, `no_evidence`, and a `blocked`
  error (fail closed).
- **Deliverable:** `src/vetai/contracts/response.py`.
- **Tests:** invalid shapes are rejected; an answer with no citations is rejected; confidence outside
  0 to 1 is rejected; JSON round trip works.
- **Done when:** tests pass.

### P0-T05.3 Internal contracts
- **Traces to:** FR-007, FR-010, AI-002, AI-003, SAF-002.
- **Depends on:** P0-T05.2.
- **Steps:** types for a claim (text, exact quote, cited source IDs, and for doses: drug, species,
  amount, unit, route, frequency), a citation (book, edition, page, span, date, licence), a child agent
  return `{evidence[], source_ids[], confidence, metadata}`, and a pharmacology result that is either a
  dose for a confirmed species or an explicit `no_data`.
- **Deliverable:** `src/vetai/contracts/` modules.
- **Tests:** a dose claim without species is rejected; a pharmacology result cannot be both dose and
  `no_data`; an unknown species code is rejected.
- **Done when:** tests pass.

### P0-T05.4 Model gateway interface
- **Traces to:** AI-001, NFR-010; ADR-006.
- **Depends on:** P0-T05.1.
- **Steps:** interfaces for generate, embed, re-rank and entailment; a fake provider for tests; every
  call records provider, model, version, tokens and time; outside providers disabled unless a setting
  turns them on.
- **Deliverable:** `src/vetai/models/`.
- **Tests:** an outside provider cannot be built while the setting is off; the fake provider records usage.
- **Done when:** tests pass.

## P0-T06 · Audit and logging

### P0-T06.1 Audit schema
- **Traces to:** FR-022, SAF-007, Security §2.8.
- **Depends on:** P0-T04.3, P0-T05.3.
- **Steps:** append-only audit events with trace ID, stage, payload, bundle versions, time; each event
  stores a hash of the previous event (a hash chain), so any edit or deletion is detectable.
- **Deliverable:** migration plus `src/vetai/audit/`.
- **Tests:** a changed or removed event is detected by the chain check.
- **Done when:** tests pass.

### P0-T06.2 Audit writer
- **Traces to:** Engineering §2.20; assumption A-7.
- **Depends on:** P0-T06.1.
- **Steps:** write one event per pipeline stage; if writing fails, the query is blocked (fail closed).
- **Deliverable:** writer and reconstruction function.
- **Tests:** database down means no answer; concurrent writes keep the chain valid.
- **Done when:** tests pass.

### P0-T06.3 Structured logs
- **Traces to:** NFR-006, Security C7 (no patient data in metrics).
- **Depends on:** P0-T05.1.
- **Steps:** JSON logs with trace ID; redaction of question text, patient fields and secrets.
- **Deliverable:** `src/vetai/logging.py`.
- **Tests:** planted patient text and a planted secret never appear in log output.
- **Done when:** tests pass.

## P0-T07 · Walking skeleton

### P0-T07.1 Service
- **Traces to:** Engineering §2.3, §5.1.
- **Depends on:** P0-T05.2, P0-T06.2.
- **Steps:** FastAPI app with `/health`, `/ready` (checks the databases) and `POST /api/v1/clinical/query`;
  request size limits; bound to `127.0.0.1`.
- **Deliverable:** `src/vetai/api/`.
- **Tests:** health, readiness with database up and down, oversized request rejected.
- **Done when:** tests pass.
- **Watch out:** there is no login yet, so the service must never listen beyond this machine.

### P0-T07.2 Stub query end to end
- **Traces to:** Phase 0 exit test.
- **Depends on:** P0-T07.1.
- **Steps:** the query endpoint returns a fixed, contract-valid `no_evidence` response (there is no
  knowledge yet) and audits each stage; a script reconstructs a query from its trace ID.
- **Deliverable:** stub pipeline, `scripts/reconstruct.py`.
- **Tests:** integration test from request to reconstruction.
- **Done when:** the exit test passes.

## P0-T08 · Checks automation

### P0-T08.1 Single check command
- **Depends on:** P0-T03.3, P0-T02.3, P0-T03.4.
- **Steps:** one script runs repo hygiene, format, lint, types, all tests, traceability and `plot.py --check`.
- **Deliverable:** `scripts/check.ps1`.
- **Done when:** it exits non-zero on any failure and zero on a clean tree.

### P0-T08.2 CI workflow
- **Depends on:** P0-T08.1.
- **Steps:** a GitHub Actions workflow running the same checks, with no books, secrets or paid calls;
  integration tests use a database service container.
- **Deliverable:** `.github/workflows/stage-ci.yml` at the repo root.
- **Done when:** the file is valid YAML and mirrors the local check. It only runs after the user pushes.

## P0-T09 · Phase close

### P0-T09.1 Integrated review
- **Depends on:** all tasks above.
- **Steps:** review the whole phase together; a separate security and safety review; write the exit report.
- **Deliverable:** `evals/reports/phase_0_exit.md`.
- **Done when:** every task is `VERIFIED` or explicitly `BLOCKED` with a reason.

### P0-T09.2 Handover
- **Depends on:** P0-T09.1.
- **Steps:** update every tracker; write the git commands; outline Phase 1 cards for approval; stop.
- **Deliverable:** updated `notes.md`, `tasks.md`; message to the user.
- **Done when:** the user approves Phase 0.

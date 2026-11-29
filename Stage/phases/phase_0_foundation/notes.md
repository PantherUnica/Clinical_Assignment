# Phase 0 notes

## Log

- **2026-11-29** Plan approved. Phase 0 started in auto mode.
- **2026-11-29** Rule files, Stage files and the Phase 0 folder written; `plot.py` built and tested.
- **2026-11-29** User approved installs: uv, Python 3.12, Phase 0 packages, the pgvector image.
- **2026-11-29** P0-T02.3 (traceability) and P0-T02.4 (risks, licences) delegated to sub-agents in
  parallel; both reviewed on return (see below).
- **2026-11-29** Contracts, gateway, logs, audit, database, migrations, backup, API and scripts built.
  First full run: 137 passed. After formatting and lint and type fixes: `check.ps1` exit 0.
- **2026-11-29** Exit test run on the live stack: `up.ps1` started everything; query
  `445b6231-5251-42b9-8b5e-c2b1f62b3ef4` returned `no_evidence`, was rebuilt by `reconstruct.py`, chain
  intact; ports 8000 and 55432 bound to 127.0.0.1 only; question text absent from the service log.
- **2026-11-29** Planted lint and type errors made ruff and mypy fail (exit 1), then were removed.
- **2026-11-29** Security and safety review returned 12 findings; all fixed (below). Exit test re-run
  after the fixes:
  - query `fe56766c-7ca4-48cc-84ef-5a0ee95a71ba` returned `no_evidence`;
  - an oversized request got 413;
  - `reconstruct.py` passed with the correct `--expect-head` and exited 2 on a wrong one;
  - 6 audit events, chain intact;
  - question text absent from the logs.
- **2026-11-29** Re-review returned; restore order and test gaps fixed. Final `check.ps1` run recorded
  in the exit report.

## Review findings

- **Traceability (sub-agent):** 90 IDs, 89 MVP and 1 FUTURE (FR-019). Placement rule: a requirement sits
  in the first phase that delivers working, tested behaviour, not the phase that only defines a type.
  Found a PRD clash: the testing strategy uses T-SAF-06 for "fail closed", but SAF-006 is human review of
  records. Recorded in the CSV; the PRD documents are unchanged. Lint issues it reported were in Claude's
  files and have been fixed.
- **Risks and licences (sub-agent):** reviewed and accepted. Flagged two points for the user: `.env`
  files inside OneDrive are synced to the cloud; books, PoC indexes and SQL dumps (about 21 GB) are
  synced too. Also noted `psycopg` is LGPL-3.0 and PyMuPDF (used by the PoC) is AGPL-3.0 or commercial,
  which matters if Stage reuses PoC PDF extraction in Phase 2.
- **Claude self-review:** P0-T09.1 was briefly marked verified, claiming a security review that had not
  run yet. Corrected to in progress before the review was started.
- **Security and safety review (sub-agent, read-only):** 12 findings. All fixed except item 10, where SHA
  pinning of the CI actions waits on ST-5:
  1. Migrations were git-ignored by `*.sql`. Fixed in `.gitignore`; `check_repo.py` allows only the
     exact migration path pattern; migrate fails loudly with no migration files.
  2. The audit chain could be forged by an insert or cut off at the end. Migration 0002 makes the
     database check every insert: hash, link, no forks via `UNIQUE(prev_hash)`, sequence and time order.
     `verify_chain` gained sequence, time and head-anchor checks. `reconstruct.py --expect-head` was
     added. The remaining limit (a superuser can still truncate the end of the chain) is stated in
     ADR-009, with a fix before the pilot.
  3. The body size limit read the whole body first. It is now pure ASGI middleware that stops at the
     first chunk over the limit and rejects a malformed Content-Length.
  4. The API held the admin passwords. It is now split into `Settings` (app password only) and
     `AdminSettings` (setup scripts).
  5. The env file was inside OneDrive. It moved to `%LOCALAPPDATA%\vetai\.env`, is created with
     exclusive create, and all passwords were rotated (see the Stage notes issues log).
  6. Restore was unsafe. Now: snapshot-consistent dump, fixed dump file name, allow-listed targets,
     `--replace-audit`, single transaction, chain verified.
  7. Unexpected errors gave a 500. They now return `blocked` with `INTERNAL_ERROR`. Surrogate and
     control characters are rejected.
  8. A stuck lock could hang requests. Lock and statement timeouts now apply to the app role.
  9. Log values were not limited. Allow-listed values must now be short tokens, envelope keys cannot be
     overwritten, and uvicorn and psycopg logs go through the redacting formatter.
  10. CI: `persist-credentials: false`, the env file moved outside the workspace, the image pinned by
      digest. Action SHAs still to pin (ST-5).
  11. New tests prove the triggers work against the table owner, forged inserts, forks, the chunked
      body limit and log redaction.
  12. PUBLIC is revoked on `postgres` and `template1`, and Postgres no longer logs statement text.
- **Re-review (same sub-agent):** no new critical or high problems. Items 1, 3 to 5 and 7 to 12 were
  verified; item 10 is incomplete as above. Points raised, and what was done:
  - Restore checked the chain only after replacing the target. **Fixed:** a restore over existing data
    or a real database first restores into a throwaway `vetai_restore_check_*` database and verifies it
    there. Tested with a tampered dump: the target is unchanged and the throwaway database is dropped.
  - A missing restore target gave a raw traceback. **Fixed:** it now gives a clear `BackupError`.
  - `UNIQUE(prev_hash)` and the database time-order check were never tested on their own. **Tests
    added**: the time-order test uses a valid hash, link and sequence; the unique test switches the
    triggers off.
  - A NUL character in a payload makes the audit refuse the write. **Test added** proving it fails
    closed and writes nothing. Stripping NUL at ingestion and from model output is deferred to P2 and P3
    (risk STG-R16).
  - A backwards clock step blocks answers, and `reconstruct.py` may hit the 10 s statement timeout on a
    large audit table. **Deferred** to P5 operations (STG-R16).
  - Informational, accepted for now:
    - The env file holds all three passwords, readable by the same OS user.
    - Manifests are unsigned.
    - A compromised app session can raise its own timeouts.
    - Single-word log values pass the token filter.

## Problems and blockers

- Docker Desktop must be running for the database; `up.ps1` and `check.ps1` start the container but not
  Docker Desktop itself.

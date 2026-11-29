# Phase 0 exit report: Foundation

**Date:** 2026-11-29 · **Branch:** `phase/0-foundation` (created by the user) · **Status:** waiting for the
user's approval. Task status and evidence: [`../../phases/phase_0_foundation/tasks.md`](../../phases/phase_0_foundation/tasks.md).

## 1. Result

The exit test is met. It was run twice on the live stack, before and after the security fixes.

| Exit condition | Evidence |
|---|---|
| One command starts the stack | `.\scripts\up.ps1` starts the database, creates roles, runs migrations, checks the audit chain and starts the API on 127.0.0.1:8000 |
| All checks pass | `.\scripts\check.ps1`, exit 0. Repo hygiene, tracker check, traceability, format, lint, strict type check, and **186 tests passed** (by folder: 54 integration on real Postgres, 27 safety, 105 unit) |
| A stub query returns a contract-valid response | Live query `fe56766c-7ca4-48cc-84ef-5a0ee95a71ba` returned `no_evidence`. No knowledge is loaded yet, and the system never makes an answer up |
| The query can be rebuilt from the audit trail | `reconstruct.py` rebuilt it from 6 audit events with the chain intact. It passed with the correct head hash (`--expect-head`) and exited with code 2 on a wrong one |
| `plot.py` shows the right status | `plot.py --check` passes inside `check.ps1` |

Also checked on the live stack:
- An oversized request got 413.
- The question text did not appear in the service logs.
- Both ports are bound to 127.0.0.1 only.

## 2. What exists now

| Area | What it does | Where |
|---|---|---|
| Working rules | Three layers of rules (repo, Stage, phase and folder), trackers, a runnable map and diagrams | `../../../ground_rules.md`, `../../ground.md`, `../../plot.py`, `../../docs/FLOW.md` |
| Decisions | ADR-001 to ADR-009 (all Proposed), open decisions with owners, 90 requirements traced to phases, 32 risks, 33 licence rows | `../../docs/` |
| Toolchain | Python 3.12 via uv, environment and caches outside OneDrive, ruff, mypy strict, pytest | `../../pyproject.toml`, `../../scripts/env.ps1` |
| Database | Postgres 16 with pgvector, pinned by digest, on localhost only. Four separate databases (knowledge, patient, agent state, audit) and three roles with least privilege. Versioned migrations. Snapshot-consistent backup and checked restore | `../../docker-compose.yml`, `../../src/vetai/db/`, `../../migrations/`, `../../scripts/backup.py` |
| Contracts | Types that make unsafe states impossible to build: no dose without a species; no dose for a different species than the claim; no answer without citations that match its `[n]` markers; a drug result is either a dose or `no_data`, never both | `../../src/vetai/contracts/` |
| Model gateway | One interface for every model. A fake provider for tests. Outside providers cannot be built unless explicitly enabled | `../../src/vetai/models/` |
| Audit | Append-only and hash-chained, with every insert checked by the database. Any failure to record blocks the answer | `../../src/vetai/audit/`, ADR-009 |
| Logs | Structured JSON. Only allow-listed fields, and their values must be short tokens. Question text is never logged | `../../src/vetai/logs.py` |
| Service | FastAPI with health and readiness endpoints and the query endpoint. Streamed size limit. Errors never echo the input. Any unexpected error returns `blocked` | `../../src/vetai/api/`, `../../src/vetai/pipeline.py` |
| Automation | One local check command and a CI workflow (not yet run) | `../../scripts/check.ps1`, `../../../.github/workflows/stage-ci.yml` |

## 3. Reviews

### Security and safety review (separate sub-agent, read-only)

It raised 12 findings. Eleven are fixed and tested. One is partly open: pinning the CI actions to commit
SHAs, which needs the user's decision ST-5. The full list is in
[`../../phases/phase_0_foundation/notes.md`](../../phases/phase_0_foundation/notes.md). The serious ones:

1. **The migrations were git-ignored**, so a fresh clone would have had no audit table, triggers or
   grants. Fixed, and a missing migration now fails loudly.
2. **The audit chain could be forged or cut short.** The database now refuses any insert that is not
   the true next link. The remaining limit is stated in section 5.
3. **The API process held the admin passwords**, and the env file was inside OneDrive. The API now holds
   only its own password. The env file moved outside OneDrive and all passwords were rotated.

### Re-review (same sub-agent)

It found no new critical or high problems. It raised one incomplete point and some test gaps:
- **Restore order:** a restore over live data used to check the audit chain only after replacing the
  data. Fixed: the dump is now checked in a throwaway database first. A test uses a tampered dump and
  proves the target is untouched.
- **Missing tests:** five tests were added (for the database time-order check, the unique-link
  constraint on its own, a NUL character in a payload, a tampered dump, and a missing restore target).

### Problems found in my own work

- I marked the phase-close review as verified before the security review had run. I corrected it
  before starting the review.
- **Password rotation:** the script meant to prove the old passwords are rejected failed, and the old
  file was deleted in the same step. The new passwords are verified working. A Postgres role holds only
  one password, so the old ones cannot still work, but there is no direct test showing this.
- FastAPI's default error response echoed the request back, and certain malformed text crashed it with
  a 500. A new test found this, and it is fixed.

## 4. Not done, not checked

- **CI has never run.** It runs only after you push. The uv version and image digest are confirmed only
  on this machine. The action SHAs are not pinned (ST-5).
- **Admin access is not hardened.** The env file holds all three database passwords and can be read by
  your Windows user. The separation between them exists only inside the running processes.
- **Backups are not signed.** Restore checks that the dump matches its manifest checksum, but a forged
  dump with a forged manifest would pass.
- **Old secrets may remain elsewhere.** Copies of the old `Stage/.env` may remain in OneDrive version
  history (ST-7). `PoC/.env` is still inside OneDrive (risk RS-6).
- **No vet has reviewed anything yet.** Phase 0 has no clinical content, but Phase 1 needs a vet (VET-1).

## 5. Known limits carried forward

| Limit | Handled in |
|---|---|
| A database superuser can still cut off the end of the audit chain undetected, unless a recorded head hash is checked | Interim: `reconstruct.py --expect-head` (where to keep the head hash is ST-6). Fix: a keyed hash or a write-once external copy before the pilot (SD-7, ADR-009) |
| Contract types catch doses only in the structured dose fields. A dose written in a claim's free text is not caught by the types | Verifier rebuild in P1 (STG-R01), and re-checking the model's text in P3 and P4 |
| A NUL character in a payload, a backwards clock step, or a very large audit table makes the audit refuse writes or reads. This is safe (no answer) but means downtime | Strip NUL at ingestion (P2) and from model output (P3). Time sync, alerts and paged reconstruction in P5 (STG-R16) |
| Every question returns `no_evidence` | By design until the trust core (P1) and the knowledge base (P2) exist |

## 6. Decisions waiting for you

| ID | Decision |
|---|---|
| P0-T01.1 | Approve the wording of `CLAUDE.md` and `ground_rules.md` |
| ST-4 | Accept or change ADR-001 to ADR-007 and ADR-009 (ADR-008, the model choice, stays open until measured) |
| ST-3 | Confirm that an audit failure blocks the answer (ADR-009). The trade-off: no unrecorded answers, but an audit outage means no answers |
| ST-5 | Allow a GitHub lookup to pin the CI actions to commit SHAs |
| ST-6 | Where to record the audit head hash between checks |
| ST-7 | Clear the OneDrive version history of the old `Stage/.env` |
| P0-T08.2 | Push the branch so CI runs once, then tell me the result |

## 7. Next: Phase 1, trust core and evaluation

Once you approve, I will write Phase 1 as full task cards. Phase 1 covers:
- the evaluation harness and frozen data splits;
- the adversarial safety set, written as failing tests first;
- text normalisation;
- the rebuilt verifier;
- the output check;
- fail-closed outage tests;
- calibration.

Engineering can start without a vet. Writing and reviewing the test cases needs one (blocker VET-1).

# ADR-009 · Audit: append-only, hash-chained, fail closed

**Status:** Proposed (2026-11-29, revised the same day after the Phase 0 security review). **Needs user
confirmation** of the availability trade-off (assumption A-7, open decision ST-3).
**PRD items:** FR-022, SAF-007, Security §2.8, SD-7 (tamper resistance).

## Context
Every query must be reconstructable: inputs, retrieved sources, verification outcomes, output and the
versions in effect. The PRD says audit is required, not optional, and must be tamper-resistant.

## Options
| Option | For | Against |
|---|---|---|
| Best-effort logging | Never blocks a user | A query can happen with no record, breaking FR-022 |
| **One global hash chain in Postgres; insert-only role; database triggers that forbid changes and check every insert; any failure to record blocks the answer** | Edits and deletions in the middle are detectable; no unrecorded answers; forged links refused at insert time | An audit outage stops answers; the end of the chain needs an external anchor |
| External write-once log service | Strongest guarantees | Not available locally; decided for production (SD-7) |

## Choice
The middle option:
- One global chain (not one chain per query). Each event's `body` is canonical JSON including the
  previous event's hash; `hash = sha256(body)`. Writes take a transaction-level advisory lock and use the
  database clock, so events are in order.
- `vetai_app` may only INSERT and SELECT. Triggers forbid UPDATE, DELETE and TRUNCATE for every role.
- Since migration 0002, the database checks every INSERT: hash matches body, body fields match the
  columns, the event links to the current last event, `seq` is next for its query, time is not earlier
  than the last event. A second event claiming the same predecessor is refused (no forks).
- If an event cannot be written for any reason, the pipeline returns `blocked` and no answer.
- `vetai_app` sessions have lock and statement timeouts, so a stuck lock gives a clean 503, not a hang.

## What this guarantees, and what it does not
| Threat | Detected or prevented? |
|---|---|
| The service edits or deletes events | Prevented (no privilege) |
| The service inserts a forged or unlinked event | Prevented (insert trigger, unique `prev_hash`) |
| An event in the middle is edited or removed by an admin | Detected by `verify_chain` |
| Events cut off the **end** of the chain, or the whole chain rewritten consistently by a superuser or the table owner | **Not detected by the chain alone.** Detected only against a head hash recorded elsewhere: `python scripts/reconstruct.py --verify-chain --expect-head <hash>` |
| Empty table after queries were answered | Warned by `reconstruct.py`; detected against an anchor |

**Before the pilot (SD-7):** add a keyed hash (HMAC with a key the database never sees) or an external
write-once anchor of the head hash, so even a superuser cannot rewrite history undetected.

## Consequences
- An audit outage behaves like a verifier outage: a clear error, no answer.
- The audit stores clinical text (question, answer) because reconstruction needs it. Retention and
  deletion of that data need a design before real patient data exists (REG-1, SD-5).
- Note: the header comment of migration 0001 overstates the guarantee ("whatever their role"). Applied
  migrations are never edited; the precise statement is in migration 0002 and in this record.

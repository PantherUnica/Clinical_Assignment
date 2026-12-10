# Phase 1 notes

## Log

- **2026-12-09** Phase 0 re-checked before starting: `check.ps1` exit 0, 187 tests passed (54
  integration on the live database). The branch `phase/0-foundation` has no upstream, so CI has not run.
- **2026-12-09** User asked to start Phase 1. Phase 0 closed in the trackers on that instruction; open
  decisions ST-3 to ST-7 stay open. Phase 1 planned in full cards.
- **2026-12-09** Safety tests first: `tests/safety/test_verifier_adversarial.py` was run before any
  verifier code existed and failed at collection (`ModuleNotFoundError: vetai.verify`).
- **2026-12-09** Verifier v2 (P1-T04, P1-T05 except T05.6) built. Two bugs found by the adversarial set:
  adv-024 was falsely accepted because a species heading leaked into a quote that names another species
  (fixed: the quote's own clauses decide species; regression adv-037). adv-028 was falsely rejected
  because frequency was read from both sides of the dose (fixed: directional binding shared with
  species, decision P1-D3; cases adv-038 and adv-039 added). 44 safety and 74 text unit tests pass.
- **2026-12-09** `check.ps1 -NoDb` exit 0, 251 passed. The full run stopped at "Database up" because
  Docker Desktop was not running, so the 54 integration tests were not run on this change.

## Gate runs on the held-out set

None yet.

## Problems and blockers

- P1-T05.6 (entailment model) needs the user's approval to install packages and download weights.
- P1-T09.2 (vet sample review) is blocked on VET-1.

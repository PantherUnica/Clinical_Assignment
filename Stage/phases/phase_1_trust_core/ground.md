# Phase 1 ground rules

These add to [`../../../ground_rules.md`](../../../ground_rules.md) and [`../../ground.md`](../../ground.md).

1. **No model calls and no outside services.** The verifier is code. The one model planned here, the
   entailment check (P1-T05.6), waits for the user's approval to install and download.
2. **Committed test passages are synthetic.** They are written for the tests, marked as synthetic and not
   clinical guidance, and never copied from a book. That is why they may be committed and run in CI.
3. **Book-derived claim sets stay outside the repo**, in `%LOCALAPPDATA%\vetai\evals\`. Only their
   manifests (hash, counts, origin, licence) are committed.
4. **The held-out set is frozen.** It is hashed once, read only with `--gate`, and every gate run is
   written in `notes.md`. Thresholds are set on the development set only.
5. **The verifier is deterministic.** No randomness, clock, network or set-ordering in its output. The
   same input gives a byte-identical verdict.
6. **When in doubt, reject.** An ambiguous species, unit or negation binding rejects the claim. A change
   that lets any adversarial case through is never kept. False rejects are a cost to report, not a
   reason to relax a check.
7. **The verifier never edits a claim.** It accepts or rejects, with reasons.
8. **Safety tests come before the code** and are seen failing first; that run is recorded in `notes.md`.
9. **PoC claims written by OpenAI models** may be used to measure the verifier, never to train a model.

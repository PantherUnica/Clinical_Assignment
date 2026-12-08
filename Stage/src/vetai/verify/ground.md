# Ground rules: `verify/`

Adds to `Stage/ground.md` and the Phase 1 `ground.md`. This folder is the gate every answer passes.

1. **Pure and deterministic.** No model, network, clock, randomness or unordered output. The same claims
   and passages give a byte-identical result.
2. **When in doubt, reject.** An ambiguous species, route, frequency or unit binding rejects the claim.
3. **Never edit a claim.** Accept, or reject with reasons.
4. **No change goes in unless the adversarial safety set passes in full**
   (`tests/safety/test_verifier_adversarial.py`). A new way of being wrong gets a new case first.
5. **A rule change that changes verdicts bumps `VERIFIER_VERSION`**, so audit records show which rules
   judged each claim.
6. **Thresholds live in `VerifierConfig`**, are set on the development set only, and are never lowered to
   pass a safety case.

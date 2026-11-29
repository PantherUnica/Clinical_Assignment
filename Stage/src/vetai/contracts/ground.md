# Ground rules: `contracts/`

Adds to `Stage/ground.md`. These types are the shape of every message in the system.

1. **Unsafe states must be unrepresentable where possible.** A dose without a species, a pharmacology
   result that is both a dose and `no_data`, or an answer with no citations must fail validation.
   Never loosen a validator to make a caller work; fix the caller.
2. **Every model is frozen and forbids unknown fields** (inherit from `Strict`).
3. **Changing a contract is an API change.** Update its tests, the traceability CSV if a requirement is
   affected, and note it in the phase `notes.md`.
4. **Adding a species** to `Species` is a clinical change and needs the user's approval and a safety
   validation plan.
5. **Safety tests for contracts are marked `safety`** and are never skipped.

# Adversarial safety set, version 1

**Every passage here is synthetic.** The drugs are invented and the doses mean nothing. They are written
to test the verifier and must never be read as clinical guidance or loaded into the knowledge base.

- `passages.jsonl`: the passages the verifier is given, as if retrieved.
- `cases.jsonl`: one claim per row, the expected verdict, and the reasons a rejection must include.

Used by `tests/safety/test_verifier_adversarial.py` (P1-T03.1). Adding a case is fine; changing or
removing one needs a note in `phases/phase_1_trust_core/notes.md` saying why.

# Phase 3 ground rules

These add to [`../../../ground_rules.md`](../../../ground_rules.md) and [`../../ground.md`](../../ground.md).

1. **The verifier decides what is shown.** No model output reaches the vet without passing it. It is not
   loosened to keep more of a model's answers.
2. **Book text goes only where P3-D2 allows:** this laptop, and Kaggle as a private dataset. Never to a free
   API that may train on what it is sent. Reports, tests and logs hold counts and IDs, never book text or
   model answers that quote it.
3. **Free only.** Nothing paid without the manager's approval, through the user.
4. **Every model is compared on the same frozen passages**, with a fixed seed and temperature 0.
5. **Tune on development questions.** The 30 test questions are written and hashed before any model sees
   them, and scored once. The PoC's test questions and the Phase 2 gate questions are spent.
6. **Training data learns behaviour, not facts.** No PoC GPT answers, no test question and no test page go
   into it.
7. **Nothing is downloaded, installed or sent out without the user's yes**: runtimes, models, API calls.
   Model files are pinned by SHA-256.
8. **Model weights stay internal** until the book licences are cleared (LIC-1).
9. **Safety tests come before the code** and are seen failing first; that run is recorded in `notes.md`.

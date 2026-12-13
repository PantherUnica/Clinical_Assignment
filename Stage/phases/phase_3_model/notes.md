# Phase 3 notes

## Log

- **2026-12-12** The user approved Phase 2 and asked to plan Phase 3. Planned in full cards.
- **2026-12-12** The user chose: free only (Kaggle, no GPU rental), tune on all sources to teach behaviour,
  tests by Claude, a local chatbot page. They state the licences allow it (`assumptions.md`).

- **2026-12-12** The user chose: nothing heavy on the laptop; models run and train on Kaggle only. `kaggle`
  2.2.5 installed (and `six`, which it needs but does not declare).
- **2026-12-12** P3-T02.3: `tests/safety/test_generation.py` written first and seen failing (the module did
  not exist), then passing. A scoring test then showed the first prompt asked for claims in the model's own
  words, which the verifier refuses (P1-D6); prompt version 2 asks for the quote's words only.

- **2026-12-13** Kaggle token placed by the user in the repo-root `.env`, which git did not ignore: `.env` added
  to the root `.gitignore`. The first upload failed on a dropped network lookup; the retry worked. Private
  dataset `vetai-p3-dev` (159 prompts, 335 KB). Notebooks for `Qwen/Qwen3.5-4B` (revision 851bf6e806) and
  `google/gemma-4-E4B-it` (4ecc2ba63b) started on a T4.
- **2026-12-13** Both first runs failed: the notebooks had no internet (pip and Hugging Face could not be
  reached), as Kaggle gives internet only to phone-verified accounts. Nothing was downloaded or answered.
  The notebook now stops at once with a plain message when it has no internet.
- **2026-12-13** After phone verification, version 2 ran. Qwen3.5 4B (851bf6e806, T4, prompt v2), 159 dev
  questions: 31 answered from a required book, 119 of 209 claims verified, 43 said no answer, 52 broken
  replies (48 wrong fields, 4 not JSON), 21.3 s each. Gemma 4 E4B still queued.

## Next three actions

1. The user saves the Kaggle token in `.env` (KG-1); then upload, push Qwen3.5 4B and Gemma 4 E4B, fetch.
2. The 30 test questions (P3-T03.2).
3. Error analysis of the first answers (P3-T04.1).

## Carried from Phase 2's second safety review

| Finding | Where it is handled |
|---|---|
| One passage per book can drop a book's warning next to its dose | P3-T03.3: compare one and two per book for dose questions |
| Reloading a book leaves its chapters empty until `add_chapters.py` runs | A check, before any book is reloaded |
| Missing species words (pups, bull, ram, donkey, alpaca...) | A new verifier version, before P3-T03.3 |
| More words that lean on the sentence before | With the species words |

## Waiting on the user

| Decision | Blocks |
|---|---|
| Yes to install llama.cpp (P3-D3) | Local answers and the chat page |
| A Kaggle account (KG-1) | Larger models and tuning |
| The test target (P3-D5) | The one test run |
| VET-1 | The vet sample of training data (P3-T05.3) |

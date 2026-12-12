# Phase 3 notes

## Log

- **2026-12-12** The user approved Phase 2 and asked to plan Phase 3. Planned in full cards.
- **2026-12-12** The user chose: free only (Kaggle, no GPU rental), tune on all sources to teach behaviour,
  tests by Claude, a local chatbot page. They state the licences allow it (`assumptions.md`).

## Next three actions

1. Candidate list (P3-T01.1): licences and sizes, nothing downloaded.
2. Writer prompt and output parsing, safety tests first (P3-T02.3).
3. Frozen development passages (P3-T03.1) and the 30 test questions (P3-T03.2).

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

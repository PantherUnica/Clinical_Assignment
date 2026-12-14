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
- **2026-12-13** Gemma 4 E4B (4ecc2ba63b, T4, prompt v2), same 159 questions: 44 answered from a required
  book, 161 of 230 claims verified, 0 said no answer, 52 broken replies (49 wrong fields, 2 conflict not
  text, 1 not JSON), 24.8 s each.
- **2026-12-13** The user chose: Gemma only (P3-D9), chat via Kaggle (P3-D10), test target 70/90/0 (P3-D5),
  a two-part manager report. Error analysis (`scripts/bakeoff_errors.py`): broken replies are almost all
  `conflict` left out; most rejected claims are missing species or shortened quotes. Prompt v3 written
  (test seen failing first); the dev prompts now carry the question's species (2 tests seen failing
  first). Gemma re-run with v3 started. Kaggle helpers moved to `src/vetai/kaggle.py`. Chat page:
  `src/vetai/chat.py`, `/chat` routes, `api/static/chat.html`; 8 tests seen failing first. 665 unit and
  safety tests pass; database tests not run (Docker Desktop was off). Reports: `model_bakeoff.md`,
  `progress_p0_p3.md`.

- **2026-12-13, evening: Gemma v3 scored; test questions locked; training spec.** The v3 run sat queued
  2 h 20 min and was re-pushed on the same T4. Result: unreadable replies 52 to 3, verified claims 128 to
  210 (of 368), 52 questions answered from a required book (42 before), 7 "no answer". On the 81
  one-animal questions only 17 were answered from a required book: passages that never name the animal
  (P3-D11, open). 30 test questions written from pages drawn by `scripts/sample_gate.py --p3` (seed
  20261213, every used page left out with 2 either side; the Phase 2 draw re-checked unchanged), 10 of them
  with no answer in the books (each topic checked absent from all passages). Locked by sha256 `9d5bdc85…`
  in `evaluation/questions.py`; test seen failing first. Training spec `training/data_gen/spec.md`.
- **2026-12-13, 22:43: chat page end to end.** One dog question (hypoadrenocorticism signs) went search,
  Kaggle, verifier, audit in about 25 minutes (trace `0bb80935`). Shown: "no evidence". Gemma's reply was
  well formed, 5 claims with exact quotes, all refused `species_not_in_source`: none of the 6 passages
  names the dog. The clearest case yet for P3-D11. 775 tests pass with the database up.
- **2026-12-13, late: P3-D11 A built.** The search puts passages naming the asked animal first (window 20).
  On 81 dev questions: book recall 96% unchanged, passages naming the animal 415 to 442 of 486. But the chat
  case shows the true cause: every passage named the dog, no quote did. The verifier binds a claim's animal
  at clause level. Open: P3-D12. 780 tests pass.
- **2026-12-13, night: verifier 2.4.0 (P3-D12 C).** Gemma v3 dev answers counted as *shown*, not just
  verified: one-animal questions 13 to 15 answered from a required book, 47 to 71 claims shown (2.3.1 to
  2.4.0). No-animal questions 6 and 24, unchanged: the show rules withhold any passage with a number when
  no animal is given. Earlier "verified" counts (210) overstated what a vet would see; reports now say
  shown. PoC practice: the 200 PoC single-book questions sent to Gemma on Kaggle
  (`scripts/poc_practice.py`); answers file goes to `%LOCALAPPDATA%\vetai\reports\`, outside git.
- **2026-12-14: PoC practice run.** Gemma, prompt v3, verifier 2.4.0, on the PoC's 200 single-book
  questions: 66 shown (one animal 46 of 99, none or both 20 of 101). 184 replies gave claims, 13 said no
  answer, 3 unreadable. Not graded against the answer key. File: `%LOCALAPPDATA%\vetai\reports\poc_practice_gemma.md`.

## Next three actions

1. Read the PoC practice answers with the user; agree what "good" means for the 30-question test.
2. Build the training data (P3-T05.2), with the leak check test first.
3. Try the chat page end to end with the user (P3-T10.1).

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
| VET-1 | The vet sample of training data (P3-T05.3) |

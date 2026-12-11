# Phase 2 notes

## Log

- **2026-12-11** The user approved Phase 1 and asked to start Phase 2. Planned in full cards.
- **2026-12-11** Corpus audit run (P2-T01.1, P2-T01.2): `evals/reports/corpus_audit.md`. The PoC's page text
  has no line breaks, so its headings cannot be recovered: the PDFs must be read again (P2-D1).
- **2026-12-11** The user approved PyMuPDF and the book list, and chose a graph first with passages as the
  fallback (P2-D3). They asked what the models are for, so the model download is **not** approved yet.

## Full-text search measured, 2026-12-11

The user asked to measure full-text search before any model is downloaded. Development questions only: 8 that
can be answered, with 19 key facts. The 31 test questions have not been run. **8 questions is very few.**

| | PoC (vector search) | Full text, passages we may show |
|---|---:|---:|
| Required books in the top 6 | 67% | **83%** |
| The right page in the top 6, for each key fact | **39%** | 11% (any passage) |

Full text finds the right book but not the right page. The exit test only counts books, so passing it would
not mean that search is good. **A search model is needed (P2-T03).**

## Passages, 2026-12-11

- 113,466 passages from 16 books; 45,481 (40%) may be shown. No rule of Phase 1 was loosened.
- All 19 key facts are in a passage, but only 8 in one that may be shown. The main reason is `not_whole`
  (53,215 passages): the text starts or ends mid-sentence, as lists without full stops do.
- Blackwell's bullets are a symbol font whose letter code is "r". Read as bullets, its passages that may be
  shown went from 5,245 to 13,924.
- "Found on its page" compares a passage with the page text it was built from, so it proves the page number,
  not that the PDF was read correctly. That was checked against the PoC's text: 1 page of about 14,300 lost
  more than 2% of its words.
- Safety tests were written with the code and seen failing first: `tests/safety/test_passages.py`.
  **No independent safety review of the passage builder yet.**

## Gate run, 2026-12-11: not met

56% of required books, against the PoC's 69% (`evals/reports/retrieval.md`). The held-out questions are
spent. **Never score them again.** Only passages that may be shown are embedded.

Seen failing first: `tests/integration/test_pharmacology.py` (no module yet). Then seven guards were broken
one by one, and the tests caught all seven.

## Next three actions

1. The user decides how to go on after the gate (below).
2. Independent safety review of Phase 2, with the user's yes.
3. Fix what it finds, then close the phase.

## Found: book passages are in git

`PoC/eval/multibook/frozen_contexts.jsonl` (707 KB, in git and pushed) holds retrieved book passages in
full. This breaks `ground_rules.md` section 5. Other PoC result files hold short claims taken from the books.
`PoC/` is frozen and agents do not run git, so nothing was changed. Removing it from history is the user's
decision.

## Waiting on the user

| Decision | Blocks |
|---|---|
| **How to go on after the missed gate** (`evals/reports/phase_2_exit.md`) | Closing Phase 2 |
| Yes to an independent safety review by a sub-agent | P2-T09.1 |
| Other search models and a re-ranker | P2-T03.2, P2-T04.5 |
| Calls to PubMed Central | P2-T06 |
| A short drug list | P2-T07.2 |
| A vet (VET-1) | P2-T07.3 |
| Book passages in git | Nothing, but the files are already pushed |

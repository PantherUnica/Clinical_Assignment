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

## Safety review and better search, 2026-12-11

An independent review by a sub-agent: 8 findings, 2 of them high; outcomes in the exit report. The fixes are not
re-reviewed. Seen failing first, 8 tests: `test_a_review_cannot_be_changed_or_removed`,
`test_a_passage_does_not_start_with_a_sentence_that_leans_on_the_one_before`,
`test_a_chapter_about_another_species_rules_its_passages_out`, `test_a_chapter_about_the_question_raises_its_passages`.

The first version of the new search took 9 s and hit the database's 10 s limit. Rewritten: under 1 s.
To rebuild after `load_corpus.py`: `add_chapters.py`, `embed_corpus.py`, `build_graph.py`, `knowledge_version.py`.

## Next three actions

1. Phase 2 approved 2026-12-12; the re-ranker model was deleted the same day.
2. Second safety review done 2026-12-12: one Medium fixed (a chapter kept a passage its own text rules out;
   seen failing first in `test_graph.py`). Five open findings carried to Phase 3: `evals/reports/phase_2_exit.md`.

2026-12-12: the user asked for 30 new questions and at least 95%. Pages drawn by `scripts/sample_gate.py`,
questions written by Claude and locked by hash, then one passage per book chosen on development questions.
Gate run once: **97% of required books** (29 of 30), 31 of 42 fact pages (P2-D7).

2026-12-12: a re-ranker was tried and rejected. The larger headings above a passage are now kept (migration 0008),
seen failing first: 3 tests in `test_passages.py` and `test_graph.py`.

## Found: book passages are in git

`PoC/eval/multibook/frozen_contexts.jsonl` (707 KB, in git and pushed) holds retrieved book passages in
full. This breaks `ground_rules.md` section 5. Other PoC result files hold short claims taken from the books.
`PoC/` is frozen and agents do not run git, so nothing was changed. Removing it from history is the user's
decision.

## Waiting on the user

| Decision | Blocks |
|---|---|
| Other search models | P2-T03.2 |
| Calls to PubMed Central | P2-T06 |
| A short drug list | P2-T07.2 |
| A vet (VET-1) | P2-T07.3 |
| Book passages in git | Nothing, but the files are already pushed |

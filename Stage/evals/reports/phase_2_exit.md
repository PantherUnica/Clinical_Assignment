# Phase 2 exit report: Knowledge foundation

**Date:** 2026-12-11 · **Status: not passed. One exit test failed; the safety review has not been done.**
Task status: [`../../phases/phase_2_knowledge/tasks.md`](../../phases/phase_2_knowledge/tasks.md).

## 1. Result

| Exit test | Result | Evidence |
|---|---|---|
| 1. Finds more of the required books than the PoC's 69% | **Not met: 56%** | [`retrieval.md`](retrieval.md) |
| 2. Every passage opens to its page | Met | Checked for all 113,466 when loaded. It proves the page number, not that the PDF was read correctly |
| 3. No drug row served without a vet's review | Met | 21 tests; the database enforces it. There are no drug rows yet, so every lookup says `no_data` |
| 4. Share of good claims shown is measured | Met: 7%, against 6% | [`corpus_audit.md`](corpus_audit.md) |
| 5. `check.ps1` passes | Met | Exit 0 on 2026-12-11: 730 tests, 100 of them on the real database server |

## 2. Why the search missed

- **Most of the gap is books we left out.** Five of the 26 scored questions need the dictionary or the
  vaccination schedule (P2-D2). Counting only the books we search: 67%, against the PoC's 69%.
- **The search is still no better than the PoC, and worse at the right page:** 8 of 57 facts, against 20.
- **The main suspect:** only 40% of passages may be shown, because of the Phase 1 safety rules, and only those
  are searched. The rules were not loosened.
- **The graph asked first, as you chose, was worse than ordinary search** (73% against 79% on development
  questions). Joined with the search it helps a little, so it is used that way (P2-D5). You may change this.

## 3. What exists now

| Area | What it holds |
|---|---|
| Passages | 113,466 from 16 books; 45,481 may be shown |
| Search | By words, by meaning (bge-base, on this laptop) and by graph, joined; filtered by species |
| Medical codes | 510,470 concepts from SNOMED CT, VeNom and LOINC |
| Graph | 366,910 links from codes to passages |
| Drug doses | The table, and the rule that nothing unreviewed is served. No rows |
| Version | `corpus/version.json`, recorded with every answer; backup, restore and rollback tried on a copy |

The live service still answers `no_evidence` to everything: search is joined to it in a later phase.

## 4. Not done

| Task | Waiting for |
|---|---|
| Independent safety review (P2-T09.1) | Your yes to a sub-agent |
| Compare other search models; re-ranker (P2-T03.2, P2-T04.5) | Your yes to downloads |
| PubMed Central articles (P2-T06) | Your yes to an outside service |
| Draft drug rows, then a vet's review (P2-T07.2, P2-T07.3) | A drug list, and a vet (VET-1) |

## 5. Decision for you: how to go on

The held-out questions are used up, so another honest pass or fail needs new questions.

| Option | What it means |
|---|---|
| **A. Improve the search first (recommended)** | Split lists and tables better, so that more passages can be shown; try a re-ranker; then write about 30 new questions and score once |
| B. Accept the result and start Phase 3 | Faster, but the model would be tested on weaker search than the PoC's |
| C. Put the dictionary and schedule back | Likely raises the book score, but does not fix finding the right page |

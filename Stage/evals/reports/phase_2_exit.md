# Phase 2 exit report: Knowledge foundation

**Date:** 2026-12-12 · **Status: approved by the user on 2026-12-12.**
The first gate failed at 56% (2026-12-11). You chose to improve the search, then set a new gate of 30
questions with a 95% target (P2-D7).
Task status: [`../../phases/phase_2_knowledge/tasks.md`](../../phases/phase_2_knowledge/tasks.md).

## 1. Result

| Exit test | Result | Evidence |
|---|---|---|
| 1. Finds at least 95% of the required books, on 30 new questions | **Met: 97%** (29 of 30). Right page: 74% of facts. Questions written by Claude, not a vet | [`retrieval.md`](retrieval.md) |
| 2. Every passage opens to its page | Met | Checked for all 113,133 when loaded. It proves the page number, not that the PDF was read correctly |
| 3. No drug row served without a vet's review | Met | 24 tests; the database enforces it. There are no drug rows yet, so every lookup says `no_data` |
| 4. Share of good claims shown is measured | Met: 7%, against 6% | [`corpus_audit.md`](corpus_audit.md) |
| 5. `check.ps1` passes | Met | Exit 0 on 2026-12-12: 744 tests, 109 of them on the real database server |

## 2. Why the first gate was missed

- **Most of the gap is books we left out.** Five of the 26 scored questions need the dictionary or the
  vaccination schedule (P2-D2). Counting only the books we search: 67%, against the PoC's 69%.
- **The search is still no better than the PoC, and worse at the right page:** 8 of 57 facts, against 20.
- **The cause, found later:** short passages do not say which disease or drug they are about. Now they are also
  found by their chapter, which raised right-page search from 69% to 81% on development questions. This does not
  change the gate result.
- **The graph asked first, as you chose, was worse than ordinary search** (73% against 79% on development
  questions). Joined with the search it helps a little, so it is used that way (P2-D5). You may change this.

## 3. What exists now

| Area | What it holds |
|---|---|
| Passages | 113,133 from 16 books; 44,804 may be shown |
| Search | By words, by meaning (bge-base, on this laptop) and by graph, joined; filtered by species |
| Medical codes | 510,470 concepts from SNOMED CT, VeNom and LOINC |
| Graph | 363,133 links from codes to passages |
| Drug doses | The table, and the rule that nothing unreviewed is served. No rows |
| Version | `corpus/version.json`, recorded with every answer; backup, restore and rollback tried on a copy |

The live service still answers `no_evidence` to everything: search is joined to it in a later phase.

## 4. Not done

| Task | Waiting for |
|---|---|
| Test questions written by a vet | VET-1 |
| Compare other search models (P2-T03.2) | Your yes to downloads |
| PubMed Central articles (P2-T06) | Your yes to an outside service |
| Draft drug rows, then a vet's review (P2-T07.2, P2-T07.3) | A drug list, and a vet (VET-1) |

## 5. Independent safety review

By a read-only sub-agent on 2026-12-11. It ran no code and did not read every file it was given.

| Finding | Severity | Outcome |
|---|---|---|
| A sub-heading hides the species in the heading above it | High | Fixed: the chapter and the larger headings above now rule out passages about other animals |
| Species words missing, such as "mare" and "queen" | High | Fixed; verifier 2.3.1 |
| A passage could start with "It must not..." | Medium | Fixed: 743 passages marked, some of them already withheld |
| A review of a dose could be changed or deleted | Medium | Fixed in the database. Reviewer names are free text until there is a login (P5) |
| A passage naming two species is kept for both | Medium | Accepted: the verifier checks which one a dose is for |
| Graph links keep to a passage's place, not its text | Low | Not a problem: links are deleted when a book is loaded again |
| The audit's model version comes from a file | Low | Accepted until answers use the knowledge base |
| A wrong model file stayed on disk | Low | Fixed |

### Second review, of the fixes, 2026-12-12

By a read-only sub-agent on a smaller model. It ran no code and lists the files it did not read. It confirmed
that chapters and headings above are never shown, and that the heading, passage-start, dose-review, model and
held-out fixes work and are tested.

| Finding | Severity | Outcome |
|---|---|---|
| A chapter naming dogs kept a passage whose own text is about cats, for a dog question. Never shown, but it took a place | Medium | Fixed: the passage's own text decides; the chapter only when that names no animal. Test seen failing first |
| One passage per book can drop a book's warning next to its dose | Medium | Open: doses are not served until Phase 3. Decide there |
| Loading a book again leaves its chapters empty until `add_chapters.py` is run | Medium | Open: add a check |
| Missing species words, such as pups, bull, ram, donkey, alpaca | Medium | Open: needs a verifier version and a new verifier run |
| More words that lean on the sentence before (Furthermore, Both...) | Low | Open |
| The once-only gate file is made before the questions load | Low | Open; the gate is spent now |
| A database owner can switch off the review triggers | Low | Accepted: the app role cannot |
| The species filter runs after the top 100 | Low | Accepted: it fails safe, by finding less |
| A model file could be swapped between check and load | Low | Accepted: local only |

## 6. Approval

Approved by the user on 2026-12-12. The rejected re-ranker model (1.1 GB) was deleted the same day.
The second safety review is in section 5; its open findings are for Phase 3.

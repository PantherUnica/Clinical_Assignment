# Retrieval, Phase 2

Counts and IDs only. Scores per question: [`retrieval_gate_v2.json`](retrieval_gate_v2.json) (new gate),
[`retrieval_gate.json`](retrieval_gate.json) (first gate).

## The new gate: met, 97% (2026-12-12)

30 new questions on pages drawn at random by code (P2-D7). Scored once, with one passage per book, which was
chosen on development questions only.

| Top 6 passages | Result |
|---|---:|
| Required books found (target 95%) | **97%** (29 of 30) |
| The right page, for each key fact | 31 of 42 (74%) |

- **The one miss, g2-21,** needs the WSAVA essential-medicines list, which was not found.
- **Book recall is the easier test.** The answer's page was in the top 6 for 74% of facts, not 97%.
- **Claude wrote the questions,** after reading the drawn pages, not a vet. A vet's questions would be a harder
  and fairer test. Each row in the JSON file shows `poc_books: 0.0`: the PoC was not run on these questions.

## The first gate: not met (2026-12-11)

The held-out questions were scored once, with the method fixed beforehand (P2-D5). **They are now spent.**
26 of the 31 name the books their answer needs; the other 5 cannot be scored this way.

| Top 6 passages | This search | PoC |
|---|---:|---:|
| Required books found, all 26 questions | **56%** | **69%** |
| The same, counting only books we chose to search (23 questions) | 67% | 69% |
| The right page, for each key fact | **8 of 57** | **20 of 57** |

Against the PoC, 6 questions are better, 9 worse and 11 the same.

- **About 11 of the 13 points come from a decision, not the search.** Five questions need the dictionary or the
  vaccination schedule, which were left out (P2-D2). This was worked out after the score was seen, so it
  explains the result but does not change it.
- **Even without those, this search does not beat the PoC.**
- **It finds the right page less than half as often**, which matters more to a vet than the book.

## Why: short passages did not say what they are about

Found after the gate, on development questions. 17 of the 19 key facts are on a page with a passage that may be
shown, so the safety rules were not the cause, as this report first said. The search ranked them badly: a short
passage such as "Dogs: give twice daily" does not name its disease or drug.

**Fixed (P2-D6).** Each passage is now also found by its chapter:

| Development questions, top 6 | At the gate | Now |
|---|---:|---:|
| Right page, 151 one-book questions | 69% | **81%** |
| Right page, 19 facts of 8 multi-book questions | 21% | **32%** |
| Required books, 8 multi-book questions | 79% | 80% |

**The gate is still not met.** The gain was chosen and measured on the same questions, so a new test will probably show
less, and the gate's own measure, required books, hardly moved. The 151 questions cannot be compared with the
PoC: its own search picked their pages.

## Development questions: how the method at the gate was chosen

8 questions, 19 key facts, top 6 passages. Too few to be sure of small gaps.

| Method | Required books | Right page | Slowest |
|---|---:|---:|---:|
| PoC | 67% | 39%, by the PoC's own measure | |
| Full text | 83% | 11% | 0.7 s |
| Meaning (bge-base) | 90% | 11% | 6.4 s |
| Full text and meaning | 79% | 16% | 1.9 s |
| Graph only | 54% | 5% | 0.6 s |
| Graph first, then both | 73% | 5% | 1.6 s |
| **Graph, full text and meaning joined (chosen)** | 79% | **21%** | 1.8 s |

In hindsight these questions were too few: the chosen method scored 79% here and 56% at the gate. Meaning alone, which
found most books here, was not run on the held-out questions, so whether it would have passed is unknown.

## Re-ranker (P2-T04.5): tried and rejected, 2026-12-12

`BAAI/bge-reranker-base` re-sorted the top 20 passages. Development questions, top 6 after it:

| | Right page (151) | Books (8) | Right page (19 facts) | Extra time |
|---|---:|---:|---:|---:|
| **Without it** | **81%** | 80% | 32% | - |
| Re-sorting 20 passages | 75% | 80% | 32% | 8.1 s; 14.2 s at worst |
| Its order and ours joined | 77% | 80% | 32% | the same |

It is slower and no better, so it is not used and its code was removed. It ran correctly: its scores match the
publisher's example. The PoC's search picked the 151 questions' pages, which may count against it a little.

## Run again

`scripts/eval_retrieval.py` (development). `--gate` refuses to run twice.

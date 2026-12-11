# Retrieval, Phase 2

Measured 2026-12-11. Counts and IDs only. Scores per question: [`retrieval_gate.json`](retrieval_gate.json).

## The gate: not met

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

## Likely reasons, not proved

- **Only 40% of passages may be shown, and only those are searched.** On the development questions, 8 of 19
  key facts are in such a passage, so 42% is the most any search could reach.
- Passages are about a third of the PoC's size, so six of them cover less of a book.
- The PoC's model (OpenAI's) may be better than bge-base. Not compared: it needs an outside service.

## Development questions: how the method was chosen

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

## Re-ranker (P2-T04.5)

Not tried. It needs the user's yes to a download.

## Run again

`scripts/eval_retrieval.py` (development). `--gate` refuses to run twice.

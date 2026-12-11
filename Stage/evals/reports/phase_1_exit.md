# Phase 1 exit report: Trust core and evaluation

**Date:** 2026-12-10 · **Status: waiting for your approval.** Task status and evidence:
[`../../phases/phase_1_trust_core/tasks.md`](../../phases/phase_1_trust_core/tasks.md).

## 1. Result

All five exit conditions are met. Two tasks stay blocked on you: the entailment model (P1-T05.6, needs
approval to download) and a vet's review of a sample (P1-T09.2, no vet named).

| Exit condition | Evidence |
|---|---|
| Every adversarial claim rejected for its reason, every good one accepted | 98 synthetic cases: 75 of 75 wrong claims rejected, 23 of 23 good ones accepted |
| Same verdicts on repeat runs in separate processes | Verdict hashes match; CI repeats the test |
| Error rates measured; held-out set scored once | Section 3, and [`verifier_phase_1.md`](verifier_phase_1.md) |
| Verifier down means no answer | Outage tests for the verifier, entailment model, re-check, writer and audit: all give `blocked` |
| `check.ps1` passes | Exit 0 on 2026-12-10: 635 tests, 54 of them on the real database |

## 2. What changed after the first review

The first version showed the model's sentence if the verifier accepted it. An independent review broke that:
the verifier cannot tell which word goes with which. You chose option A, so **the answer now shows the book's
own passage, whole, with nothing cut out**. A cut can lose a heading, a warning, a drug or a species, and three
reviews found a new bad cut each time. When a passage could mislead by itself, it is not shown.

## 3. How good it is

| | Development | Held-out, scored once (older version) |
|---|---:|---:|
| Good claims refused by the verifier | 44.6% | 40.5% |
| Wrong claims let through, easy test | 1 of 803 (true in the book) | 4 of 469 |
| Wrong claims let through, **harder test** | **21 of 73** | not run |
| Good claims whose whole passage can be shown | **44 of 749 (6%)** | not run |

- **The verifier alone is not safe**, which is why its wording is never shown.
- **It answers little on the PoC's data**, mostly because those passages do not say which drug a dose is for.
  Phase 2 must store the drug's name with each passage.
- **No vet has checked these numbers.** "Good" means the PoC accepted the claim.

## 4. Safety reviews

Three independent reviews each found the answer unsafe while it cut sentences out of passages. The third showed
that cutting itself is the cause, so cutting was removed (P1-D8). A fourth review of the new design found no cut or reworded text, and one high problem: a dose written in words (a tablet, a vial) skipped the species check. Fixed, with tests. Not re-reviewed.

## 5. What exists now

| Area | What it does | Where |
|---|---|---|
| Verifier 2.3.0 | Checks each claim's source, quote, numbers, units, species, route, frequency, negation and wording | `src/vetai/verify/gate.py`, `src/vetai/text/` |
| Book passages | Shows the passage whole, or gives a reason not to | `src/vetai/verify/excerpt.py` |
| Writer re-check | Keeps only harmless sentences in the book's own words | `src/vetai/verify/recheck.py` |
| Fail closed | Any failure gives `blocked`, and is audited | `src/vetai/pipeline.py` |
| Evaluation tools | Metrics, hashed datasets, a guarded held-out set, automatic wrong claims | `src/vetai/evaluation/`, `scripts/eval_verifier.py` |

The live service still answers `no_evidence` to everything: there is no knowledge base until Phase 2.

## 6. Known limits

| Limit | Handled in |
|---|---|
| Answers are whole passages, long (up to 3,500 characters), and only 6% of PoC claims qualify; most PoC passages start or end mid-sentence | P2: short passages that start and end at sentences and name the drug; the UI can highlight the quoted sentence |
| A dose is shown only if the passage's section names its drug | P2: store the drug's name |
| A wrong number printed in the book, or damaged into a believable one, cannot be seen | P2: corpus check |
| Warnings worded in ways the code does not know are not recognised | P2, P4, and the vet's review |
| Warnings in another passage or book are not looked for | P4 |
| The writer has no time limit, and confidence is passed through, not calculated | P3, P4 |
| The held-out set is spent; the next gate needs a new one | P4 |

## 7. Decisions waiting for you

| ID | Decision |
|---|---|
| Phase 1 | Approve, or ask for changes |
| P1-T05.6 | Download an entailment model now, or leave it for Phase 3 (recommended) |
| VET-1 | Name a vet |
| ST-3 to ST-7 | Still open from Phase 0 |

## 8. Next: Phase 2, knowledge foundation

Books into a searchable store, with every passage opening to its page. It must find the right books more
often than the PoC's 69%. It starts only after you approve.

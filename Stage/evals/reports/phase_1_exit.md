# Phase 1 exit report: Trust core and evaluation

**Date:** 2026-12-10 · **Status: not ready for approval.** Task status and evidence:
[`../../phases/phase_1_trust_core/tasks.md`](../../phases/phase_1_trust_core/tasks.md).

> **Correction, 2026-12-10.** An independent review found the verifier is **not safe to use as the gate**. It
> catches a claim that adds a wrong word or number, but not one built from words and numbers already in the
> quote: the wrong drug's dose, the other species' dose, a warning turned round. 17 of its examples were
> re-run and all 17 were accepted. The error rates in section 2 do not measure this kind of mistake, so they
> must not be quoted as the verifier's error rate. Findings: the phase
> [`notes.md`](../../phases/phase_1_trust_core/notes.md).

## 1. Result

The five exit conditions are met as written, but see the correction above. Two tasks stay blocked: the entailment model (P1-T05.6, needs approval to
install and download) and the vet's review of a sample (P1-T09.2, no vet named).

| Exit condition | Evidence |
|---|---|
| Every adversarial claim rejected for its reason, every good one accepted | 98 synthetic cases: 75 of 75 wrong claims rejected, 23 of 23 good ones accepted |
| Same verdicts on repeat runs in separate processes | Verdict hashes match; CI repeats the test |
| Error rates measured; held-out set scored once | Section 2, and [`verifier_phase_1.md`](verifier_phase_1.md) |
| Verifier down means no answer | Outage tests for the verifier, entailment model, re-check, writer and audit: all give `blocked` |
| `check.ps1` passes | Exit 0 on 2026-12-10: 486 tests, 54 of them on the real database |

## 2. How good the verifier is

| | Development | Held-out, scored once |
|---|---:|---:|
| Wrong claims let through | 1 of 809 (and that one is true) | **4 of 469 (0.9%)** |
| Good claims refused | 43.9% | **40.5%** |

- **The 4 held-out misses are all about negation.** They were not read, because that would spoil the set,
  so it is not known whether they are real errors. Harsher negation tests on the development set then found
  three more holes, now fixed. The fixed version (2.2.0) has not been scored on the held-out set.
- **It refuses a lot.** From 40 refusals read by hand, about a third were right and the rest were fair
  rewordings. It should fall in Phase 4, where the
  writing step can be told to stay close to the book's words.
- **These are not vet-checked numbers.** "Good" means the PoC accepted the claim.

**One finding to know about.** The PoC accepted a claim reading 1 **g**/kg where the book says 1 **µg**/kg, a
million-fold overdose: the µ sign was lost in text extraction. The new verifier rejects it.

## 3. What exists now

| Area | What it does | Where |
|---|---|---|
| Verifier 2.2.0 | Checks each claim's source, quote, numbers, units, species, route, frequency, negation and wording. Any doubt is a rejection, with reasons | `src/vetai/verify/`, `src/vetai/text/` |
| Answer writing | Lists verified claims with exact quotes, or takes a writer's text and removes every sentence the claims do not support | `src/vetai/verify/recheck.py`, `src/vetai/pipeline.py` |
| Fail closed | Any failure on the way gives `blocked`, and is audited | `src/vetai/pipeline.py` |
| Evaluation tools | Metrics, hashed datasets, a guarded held-out set, a list of questions already seen, automatic wrong versions of claims | `src/vetai/evaluation/`, `scripts/eval_verifier.py` |
| Reports | The PoC's numbers to beat; the verifier's numbers | [`poc_baseline.md`](poc_baseline.md), [`verifier_phase_1.md`](verifier_phase_1.md) |

The live service still answers `no_evidence` to everything: there is no knowledge base until Phase 2.

## 4. Safety review

It found holes: of 34 hand-made attacks, 25 got through. All are fixed, each kind with a permanent test
(list in the phase [`notes.md`](../../phases/phase_1_trust_core/notes.md)). **It was done by the same agent
that wrote the code**. The independent review that followed found much more: see the correction at the top.

## 5. Not done, and known limits

| Limit | Handled in |
|---|---|
| A claim can leave out a condition that is not on the short list of limiting words ("only", "unless", "up to" and so on) | P1-T05.6, P4 |
| Swapped roles in a sentence ("X inhibits Y" for "Y inhibits X") and weakened wording ("should" for "may") are not seen | P1-T05.6 |
| A wrong number printed in the book, or damaged into a believable one, cannot be seen | P2 (corpus audit) |
| A dose claim is tied to its drug by its words; a claim that names no drug is not refused for that | P4 |
| A verified dog claim is not withheld from a question about a cat; the answer does say "dogs" | P4 (species confirmation) |
| A sentence that leans on one that was removed ("It should ...") may read oddly or mislead | P3, P4 |
| The writer has no time limit yet | P3 |
| The answer's confidence number is passed through, not calculated | P4 |
| The held-out set is spent. The next gate needs a new one | P4 |
| CI has still never run; it needs a push | The user |

## 6. Decisions waiting for you

| ID | Decision |
|---|---|
| Phase 1 | Approve, or ask for changes |
| P1-T05.6 | Allow ML packages to be installed and a small entailment model downloaded (I will bring its licence and size first), or leave it for Phase 3, when ML packages are needed anyway (recommended) |
| P1-T09.1 | Do you want an independent safety review by a sub-agent? Recommended, as this is the safety core |
| VET-1 | Name a vet |
| ST-3 to ST-7 | Still open from Phase 0 |

## 7. Next: Phase 2, knowledge foundation

Books into a searchable store, with every passage opening to its page. It must find the right books more
often than the PoC's 69%. It starts only after you approve.

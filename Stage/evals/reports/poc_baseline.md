# PoC baseline

The proof of concept's own measured numbers, copied from its reports on 2026-12-10. Nothing was re-run.
Later phases are compared with these. The PoC used OpenAI models, 17 books and 36,224 passages.

## Answers on 31 held-out multi-book questions

Source: [`multibook_2026-11-19.md`](../../../PoC/eval/reports/multibook_2026-11-19.md) (answers by gpt-5.5).

| Measure | PoC | Compared in |
|---|---:|---|
| Required books among the 6 passages found | 69% | P2 (must beat this) |
| Required books cited in the answer | 54% | P2, P4 |
| Multi-book answers citing at least two books | 86% (two-book 90%, three-book 100%, conflict 50%) | P4 |
| Citations supported by the cited page | 100% | P4 |
| Printed page number right | 100% | P2 |
| Key facts recalled (small judge / big judge) | 72% / 70% | P3, P4 |
| Overall score out of 5 (small judge / big judge) | 3.8 / 3.9 | P3, P4 |
| Disagreements between books shown | 0 of 4 | P4 |
| Unanswerable questions refused | 100% (5 of 5) | P4 |
| Answerable questions wrongly refused | 0% | P4 |
| Median time for an answer | 13 s | P3 |
| Cost of an answer | $0.057 | P3 |

The two judges were within 1 point of each other on all 40 answers (test and development together).

## Page numbers and refusals

Source: [`multibook_findings.md`](../../../PoC/eval/reports/multibook_findings.md). Printed page numbers:
191 confirmed, 0 wrong, 32 could not be checked. All 6 unanswerable questions (test and development) were
refused without an invented dose. One answerable development question was wrongly refused.

## Models on the same passages

Source: [`llm_comparison_findings.md`](../../../PoC/eval/reports/llm_comparison_findings.md). 31 questions, big judge.

| | gpt-5-mini | gpt-4o-mini | gpt-5.5 |
|---|---:|---:|---:|
| Overall score out of 5 | 3.97 | 3.29 | 3.87 |
| Key facts recalled | 71% | 51% | 70% |
| Answerable questions wrongly refused | 0% | 19% | 0% |
| Median time | 36 s | 6 s | 13 s |
| Cost of an answer | $0.0069 | $0.0008 | $0.057 |

No local model was ever tested in the PoC (finding F5).

## Questions answered with a citation

| Question set | Answered | Source |
|---|---:|---|
| BSAVA formulary, 100 questions | 99 | [report](../../../PoC/eval/reports/BSAVA_formulary_100_QA_results_correct_books.md) |
| Blackwell's, 100 questions | 96 | [report](../../../PoC/eval/reports/Blackwells_5min_consult_100_QA_results_correct_books.md) |

## Do not read these as safe

"Citations supported 100%" means the claim's words are on the page. It does not mean the claim is right:
the PoC check cannot see a wrong species, unit or negation (finding F1). In Phase 1, one PoC-accepted claim
(`poc-0669`) was found to read 1 **g**/kg where the book says 1 **µg**/kg, a million-fold error.

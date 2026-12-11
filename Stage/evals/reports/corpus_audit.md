# Corpus audit

Written by `scripts/audit_corpus.py` on 2026-12-11. Counts only, no book text.
File hashes are in [`books.json`](../../corpus/books.json).

18 files, 17 used. Same file twice: wsava-essential-medicines = wsava-essential-medicines-dup.

| Book | Edition | Pages | Scanned (OCR) | Pages with a damaged number | Printed page known | Chapter known | Section known | Passages | Start and end whole |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bsava-formulary | 6th edition | 394 | 0% | 1 | 97% | 100% | 0% | 470 | 83% |
| blackwell-5min-canine-feline | 6th edition | 1,577 | 0% | 3 | 100% | 100% | 9% | 4,140 | 54% |
| applied-pharmacology-vet-tech | 6th edition | 513 | 0% | 30 | 100% | 100% | 83% | 814 | 68% |
| blackwell-5min-dermatology | not recorded | 810 | 0% | 0 | 100% | 100% | 88% | 476 | 46% |
| ettinger-internal-medicine | 9th edition | 8,173 | 1% | 104 | 0% | 99% | 0% | 6,998 | 76% |
| muller-kirk-dermatology | 6th edition | 1,442 | 100% | 2 | 100% | 100% | 0% | 2,030 | 80% |
| plumbs-drug-handbook | 7th edition | 3,932 | 0% | 2 | 100% | 100% | 100% | 3,542 | 75% |
| radiography-dog-cat | 2nd edition | 551 | 0% | 0 | 100% | 100% | 94% | 828 | 87% |
| saunders-solutions-dermatology | 1st edition | 354 | 0% | 0 | 100% | 98% | 91% | 493 | 81% |
| saunders-vet-dictionary | 5th edition | 1,326 | 0% | 32 | 100% | 9% | 0% | 5,041 | 33% |
| slatter-ophthalmology | 6th edition | 549 | 0% | 6 | 100% | 100% | 98% | 1,162 | 87% |
| dermatology-color-atlas | 2nd edition | 502 | 1% | 2 | 100% | 100% | 0% | 488 | 90% |
| differential-diagnosis-lists | 2nd edition | 361 | 0% | 1 | 99% | 78% | 0% | 237 | 38% |
| fossum-small-animal-surgery | 4th edition | 1,702 | 0% | 6 | 100% | 100% | 100% | 3,098 | 90% |
| merck-vet-manual | 11th edition | 3,181 | 0% | 36 | 100% | 100% | 0% | 6,379 | 91% |
| wsava-essential-medicines | 2020 | 25 | 0% | 0 | 96% | 92% | 84% | 24 | 46% |
| vaccination-schedule | not recorded | 8 | 0% | 0 | 0% | 0% | 0% | 4 | 25% |

Passages are the PoC's. 25,918 of 36,224 (72%) start with a capital letter and end a sentence.

"Damaged number" is a rough count by pattern: it misses wrong but believable numbers, and some
hits are harmless.

## How many good claims can be shown (P2-T02.5)

`scripts/eval_showable.py`, on the 749 good development claims, matched to the new passages by their quote.
**49 can be shown (7%), against 44 (6%) on the PoC's passages.** No rule was loosened.

| Result | Claims |
|---|---:|
| Shown | 49 |
| Quote not found in one passage (38 of them span two) | 335 |
| Passage may not be shown: mostly its start or end is unclear | 168 |
| The passage has a number but does not say which species | 93 |
| Refused by the verifier | 86 |
| The dose's drug is not named in the passage | 10 |
| No clear context | 8 |

The 335 say little: the PoC put its text together differently. Of the 414 that could be matched, 12% can be
shown.

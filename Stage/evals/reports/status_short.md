# VetAI: short status (2026-12-13)

## Done

| Phase | What | Key number |
| --- | --- | --- |
| P0 Foundation | Repo, database, audit log, checks | Every answer can be rebuilt from the log |
| P1 Trust core | The claim checker (verifier) | 75 of 75 wrong claims caught, 23 of 23 good ones kept |
| P2 Knowledge | 18 books, 113,133 passages, SNOMED CT, VeNom, LOINC; search | Right books found for 29 of 30 new questions (97%) |
| P3 Model (in progress) | Gemma 4 E4B picked over Qwen3.5 4B; prompt v3; chat page; 30 test questions locked; verifier 2.4.0 | Unreadable replies 52 to 3; 791 tests pass |

## Why the PoC said about 97% and we say much less

They measure different things.

| | PoC | Now |
| --- | --- | --- |
| What was counted | "Answered with at least one citation" (99 of 100 BSAVA, 96 of 100 Blackwell) | Questions where a vet is shown at least one claim from a required book, after every safety rule |
| Was the answer checked against the answer key? | No | Not yet either: we count shown claims only |
| Model | GPT-5.5 and GPT-5-mini (large, paid, in the cloud) | Gemma 4 E4B (small, free, private) |
| Books searched | First 2, later 17 | 18 |
| Safety rules | Quote check only | Quote check, plus the animal must be named where a dose is, no dose without an animal, no claim from a passage about another animal, the whole passage shown |

The PoC counted any answer with a citation, whether or not it matched the answer key. For example, its
acepromazine answer mixes the key's doses with other doses from a second book, and counts as "answered".
So 97% was never "97% correct". Our stricter rules refuse more, on purpose: a wrong
dose shown to a vet is worse than no answer.

**Today's honest number:** on 159 practice questions, Gemma's answers show a claim from a required book
for 21 questions. On questions naming one animal it is 15 of 81 with verifier 2.4.0 (13 before).

## Gemma on the PoC's 200 practice questions (2026-12-14)

Verifier 2.4.0, the real answer pipeline, 18 books. "Shown" means the vet would see at least one checked
claim. It does not mean the claim answers the question well: nobody has graded them yet.

| Book | Names one animal | Names none or both |
| --- | ---: | ---: |
| Blackwell's (100) | 31 of 43 shown | 15 of 57 shown |
| BSAVA formulary (100) | 15 of 56 shown | 5 of 44 shown |
| **All 200** | **46 of 99** | **20 of 101** |

66 of 200 in all. Gemma gave claims for 184, said "no answer" for 13, and 3 replies were unreadable, so
most losses are the safety rules refusing claims, not the model staying silent. BSAVA questions are mostly
doses, which need the animal named where the dose is. Questions naming both animals ("dogs and cats") get
no species, so any passage with a number is withheld.

## What is left

1. **Grade the 200 PoC practice answers** from Gemma (`%LOCALAPPDATA%\vetai\reports\poc_practice_gemma.md`)
   and decide what "good" means for the final test.
2. **Training data** (P3-T05.2): examples that copy whole quotes from sentences that name the animal, and
   that refuse when there is no answer. Plan: `training/data_gen/spec.md`.
3. **Train Gemma on Kaggle** (P3-T06), then **test once** on the 30 locked questions (P3-T08). The target
   (70% / 90% / 0) is unlikely without training, and may need to be revisited with the user.
4. **Close Phase 3** (P3-T09). Then P4 clinical flow, P5 login and notes, P6 quality, P7 pilot.

## Needed from people

- **A vet (VET-1):** no vet has checked any answer yet. This is the biggest gap.
- **Licences (LIC-1)** before anything goes live.

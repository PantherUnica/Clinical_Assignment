# Phase 1 tasks

The only place Phase 1 task status lives. Cards with full detail are in [`phase.md`](phase.md).
Status values and meanings are in [`../../ground.md`](../../ground.md) section 7.
`Depends` lists task IDs separated by commas, or `-`. Keep the column layout unchanged: `plot.py` reads it.

### P1-T01 Evaluation harness

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T01.1 | Metrics: retrieval, citation, verifier rates | Claude | - | TODO | User | |
| P1-T01.2 | Dataset manifests and hash check | Claude | - | TODO | User | |
| P1-T01.3 | PoC baseline record | Claude | P1-T01.2 | TODO | User | |
| P1-T01.4 | Verifier evaluation runner | Claude | P1-T01.2, P1-T05.7 | TODO | User | |

### P1-T02 Data splits

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T02.1 | Development and held-out claim sets, split by chapter | Claude | P1-T01.2 | TODO | User | |
| P1-T02.2 | Freeze the held-out set | Claude | P1-T02.1 | TODO | User | |
| P1-T02.3 | Seen questions and leakage check | Claude | P1-T02.1 | TODO | User | |

### P1-T03 Adversarial safety set

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T03.1 | Synthetic adversarial set, failing tests first | Claude | - | IN_REVIEW | User | 39 synthetic cases (`evals/safety/adversarial_v1`); tests seen failing first (ModuleNotFoundError); 44 safety tests pass 2026-12-09 |
| P1-T03.2 | Mutations of real claims | Claude | P1-T02.1, P1-T04.2 | TODO | User | |

### P1-T04 Text normalisation

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T04.1 | Text cleanup with position map | Claude | - | IN_REVIEW | User | `vetai.text.normalise`; `tests/unit/test_text.py` 74 passed 2026-12-09 |
| P1-T04.2 | Clinical tokens: quantities, units, frequency, route, species, negation | Claude | P1-T04.1 | IN_REVIEW | User | `vetai.text.clinical`; quantity, frequency, route, species, clause and polarity tables in `tests/unit/test_text.py` |

### P1-T05 Verifier v2

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T05.1 | Verdict contract and source checks | Claude | P1-T04.1 | IN_REVIEW | User | `contracts/verification.py`; UNKNOWN_CITATION and INSTRUCTION_IN_SOURCE cases pass |
| P1-T05.2 | Quote check | Claude | P1-T05.1 | IN_REVIEW | User | `verify/prepare.py`; quote cases in adversarial set pass |
| P1-T05.3 | Fact binding: quantities, route, frequency, drug, species scope | Claude | P1-T04.2, P1-T05.2 | IN_REVIEW | User | `verify/binding.py`; directional binding (P1-D3); adv-024 and adv-028 bugs fixed, regressions adv-037 to adv-039 |
| P1-T05.4 | Negation polarity | Claude | P1-T05.2 | IN_REVIEW | User | Negation cases in adversarial set pass |
| P1-T05.5 | Added-content check | Claude | P1-T05.2 | IN_REVIEW | User | Added-content cases pass; min_coverage 0.75 not yet calibrated (P1-T08.1) |
| P1-T05.6 | Entailment model, reject only, pinned | Claude | P1-T05.7 | BLOCKED | User | Needs user approval to install ML packages and download weights; licence first |
| P1-T05.7 | Gate assembly, version and config hash | Claude | P1-T05.3, P1-T05.4, P1-T05.5 | IN_REVIEW | User | `verify/gate.py` v2.0.0 with config hash; byte-identical verdicts under PYTHONHASHSEED 1 and 12345 |

### P1-T06 Output re-check

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T06.1 | Sentence re-check of written text | Claude | P1-T05.7 | TODO | User | |
| P1-T06.2 | Context strip and extractive mode | Claude | P1-T06.1 | TODO | User | |

### P1-T07 Fail closed

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T07.1 | Verifier gate in the pipeline | Claude | P1-T05.7 | TODO | User | |
| P1-T07.2 | Outage tests | Claude | P1-T07.1 | TODO | User | |

### P1-T08 Calibration

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T08.1 | False rejects on the development set; threshold | Claude | P1-T01.4, P1-T02.1 | TODO | User | |
| P1-T08.2 | False accepts on mutations; determinism | Claude | P1-T01.4, P1-T03.2 | TODO | User | |

### P1-T09 Phase close

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T09.1 | Integrated review and safety review | Claude | P1-T01.3, P1-T02.2, P1-T02.3, P1-T06.2, P1-T07.2, P1-T08.1, P1-T08.2 | TODO | User | |
| P1-T09.2 | Vet review of a sample of verdicts | Vet | P1-T08.1 | BLOCKED | User | No vet named yet (VET-1) |
| P1-T09.3 | Exit report and handover | Claude | P1-T09.1 | TODO | User | |

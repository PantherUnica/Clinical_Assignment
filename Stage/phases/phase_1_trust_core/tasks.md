# Phase 1 tasks

The only place Phase 1 task status lives. Cards with full detail are in [`phase.md`](phase.md).
Status values and meanings are in [`../../ground.md`](../../ground.md) section 7.
`Depends` lists task IDs separated by commas, or `-`. Keep the column layout unchanged: `plot.py` reads it.

`IN_REVIEW` with reviewer `User` means Claude has finished and tested the task and is waiting for the user's approval.

### P1-T01 Evaluation harness

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T01.1 | Metrics: retrieval, citation, verifier rates | Claude | - | IN_REVIEW | User | `evaluation/metrics.py`; PoC metric tests ported, verifier rates checked by hand in `tests/unit/test_evaluation.py` |
| P1-T01.2 | Dataset manifests and hash check | Claude | - | IN_REVIEW | User | `evaluation/datasets.py`, manifests in `evals/datasets/`; tests: one changed byte or a missing file fails |
| P1-T01.3 | PoC baseline record | Claude | P1-T01.2 | IN_REVIEW | User | `evals/reports/poc_baseline.md`, checked against the PoC reports by reading them |
| P1-T01.4 | Verifier evaluation runner | Claude | P1-T01.2, P1-T05.7 | IN_REVIEW | User | `scripts/eval_verifier.py`; tests: a planted false accept is listed; reports hold no claim text |

### P1-T02 Data splits

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T02.1 | Development and held-out claim sets, split by chapter | Claude | P1-T01.2 | IN_REVIEW | User | 749 development and 370 held-out claims, outside the repo; test: no group in both splits (decision P1-D5) |
| P1-T02.2 | Freeze the held-out set | Claude | P1-T02.1 | IN_REVIEW | User | Manifest hash test; run without `--gate` refused (exit 2, tested); scored once 2026-12-10, logged in `notes.md` |
| P1-T02.3 | Seen questions and leakage check | Claude | P1-T02.1 | IN_REVIEW | User | `seen_questions.json` (240 questions, hashes only); planted leakage reported in test |

### P1-T03 Adversarial safety set

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T03.1 | Synthetic adversarial set, failing tests first | Claude | - | IN_REVIEW | User | 98 synthetic cases; every new group seen failing first (`notes.md`); all pass |
| P1-T03.2 | Mutations of real claims | Claude | P1-T02.1, P1-T04.2 | CHANGES_REQUESTED | User | `evaluation/mutate.py`, 9 kinds of change, each tested; independent review found problems (`notes.md`) |

### P1-T04 Text normalisation

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T04.1 | Text cleanup with position map | Claude | - | IN_REVIEW | User | `vetai.text.normalise`; `tests/unit/test_text.py` |
| P1-T04.2 | Clinical tokens: quantities, units, frequency, route, species, negation | Claude | P1-T04.1 | CHANGES_REQUESTED | User | `vetai.text.clinical`; tables in `tests/unit/test_text.py`, including damaged numbers and forbidding headings; independent review found problems (`notes.md`) |

### P1-T05 Verifier v2

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T05.1 | Verdict contract and source checks | Claude | P1-T04.1 | CHANGES_REQUESTED | User | `contracts/verification.py`; UNKNOWN_CITATION and INSTRUCTION_IN_SOURCE cases pass; independent review found problems (`notes.md`) |
| P1-T05.2 | Quote check | Claude | P1-T05.1 | IN_REVIEW | User | `verify/prepare.py`; quote cases in adversarial set pass |
| P1-T05.3 | Fact binding: quantities, route, frequency, drug, species scope | Claude | P1-T04.2, P1-T05.2 | CHANGES_REQUESTED | User | `verify/binding.py`; directional binding (P1-D3), and words bound to their dose (`dose_moved` cases); independent review found problems (`notes.md`) |
| P1-T05.4 | Negation polarity | Claude | P1-T05.2 | CHANGES_REQUESTED | User | Negation cases pass; 2,013 negation changes to development claims, 1 accepted (same meaning); independent review found problems (`notes.md`) |
| P1-T05.5 | Added-content check | Claude | P1-T05.2 | CHANGES_REQUESTED | User | Added-content cases pass; threshold 1.00 chosen on the development set (P1-T08.1); independent review found problems (`notes.md`) |
| P1-T05.6 | Entailment model, reject only, pinned | Claude | P1-T05.7 | BLOCKED | User | Wrapper built and tested with a fake model (`vetai/entailment.py`). The real model needs user approval to install ML packages and download weights; licence first |
| P1-T05.7 | Gate assembly, version and config hash | Claude | P1-T05.3, P1-T05.4, P1-T05.5 | CHANGES_REQUESTED | User | `verify/gate.py` v2.2.0 with config hash; same verdicts in separate processes (tested); independent review found problems (`notes.md`) |

### P1-T06 Output re-check

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T06.1 | Sentence re-check of written text | Claude | P1-T05.7 | CHANGES_REQUESTED | User | `verify/recheck.py`; 4 kept and 18 removed sentence kinds in `tests/safety/test_output_recheck.py`; independent review found problems (`notes.md`) |
| P1-T06.2 | Context strip and extractive mode | Claude | P1-T06.1 | CHANGES_REQUESTED | User | Context-strip, extractive and fallback tests in `tests/safety/test_output_recheck.py`; independent review found problems (`notes.md`) |

### P1-T07 Fail closed

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T07.1 | Verifier gate in the pipeline | Claude | P1-T05.7 | IN_REVIEW | User | `pipeline.py`; verifier error, malformed result and timeout all give `blocked`; verdicts audited |
| P1-T07.2 | Outage tests | Claude | P1-T07.1 | IN_REVIEW | User | `tests/safety/test_verifier_outage.py`: verifier, entailment model, re-check, writer and audit outages |

### P1-T08 Calibration

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T08.1 | False rejects on the development set; threshold | Claude | P1-T01.4, P1-T02.1 | IN_REVIEW | User | `evals/reports/verifier_phase_1.md`: development 43.9% refused, held-out 40.5%; 40 refusals read by hand |
| P1-T08.2 | False accepts on mutations; determinism | Claude | P1-T01.4, P1-T03.2 | CHANGES_REQUESTED | User | `evals/reports/verifier_phase_1.md`: development 1 of 809 let through (true in the book); hashes match; independent review found problems (`notes.md`) |

### P1-T09 Phase close

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P1-T09.1 | Integrated review and safety review | Claude | P1-T01.3, P1-T02.2, P1-T02.3, P1-T06.2, P1-T07.2, P1-T08.1, P1-T08.2 | CHANGES_REQUESTED | User | Done in the main session, not by a separate reviewer; holes found and fixed listed in `notes.md`; independent review found problems (`notes.md`) |
| P1-T09.2 | Vet review of a sample of verdicts | Vet | P1-T08.1 | BLOCKED | User | No vet named yet (VET-1) |
| P1-T09.3 | Exit report and handover | Claude | P1-T09.1 | CHANGES_REQUESTED | User | `evals/reports/phase_1_exit.md`; waiting for the user's approval; independent review found problems (`notes.md`) |

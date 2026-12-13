# Phase 3 tasks

The only place Phase 3 task status lives. Cards with full detail are in [`phase.md`](phase.md).
Status values and meanings are in [`../../ground.md`](../../ground.md) section 7.
`Depends` lists task IDs separated by commas, or `-`. Keep the column layout unchanged: `plot.py` reads it.

### P3-T01 Candidates

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T01.1 | Candidate list | Claude | - | IN_REVIEW | User | 8 models checked, 5 proposed (`assumptions.md` P3-D1) |
| P3-T01.2 | The user picks what to download | User | P3-T01.1 | VERIFIED | User | Qwen3.5 4B and Gemma 4 E4B, on Kaggle only (the user, 2026-12-12) |

### P3-T02 Serving

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T02.1 | Local runner behind the gateway | Claude | P3-T01.2 | TODO | User | |
| P3-T02.2 | Kaggle notebook runner | Claude | P3-T01.2 | IN_REVIEW | User | Both models ran on 159 dev questions; helpers in `src/vetai/kaggle.py`, `scripts/kaggle_run.py`, `training/kaggle/answer.py` |
| P3-T02.3 | Writer prompt and output parsing | Claude | - | IN_REVIEW | User | `src/vetai/generation/`, prompt v3 (P3-T04.1); 19 tests in `tests/safety/test_generation.py`, seen failing first |

### P3-T03 Bake-off

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T03.1 | Frozen development passages | Claude | - | IN_REVIEW | User | 159 questions, 953 passages; sha256 b589741d... (`assumptions.md`), `scripts/freeze_dev_passages.py` |
| P3-T03.2 | New test questions | Claude | - | IN_REVIEW | User | 30 locked (10 two-book, 10 one-book, 10 no-answer); `scripts/sample_gate.py --p3`; hash in `evaluation/questions.py`; test seen failing first |
| P3-T03.3 | Run the candidates | Claude | P3-T02.2, P3-T02.3, P3-T03.1 | IN_REVIEW | User | 2 models, not 3 (the user chose two, P3-T01.2); `evals/reports/model_bakeoff.md` |

### P3-T04 Error analysis

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T04.1 | Why answers were lost | Claude | P3-T03.3 | IN_REVIEW | User | `scripts/bakeoff_errors.py`; groups and Gemma v3 result in `evals/reports/model_bakeoff.md`; species gap: search change done (P3-D11 A), claim rule built as verifier 2.4.0 (P3-D12 C) |

### P3-T05 Training data

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T05.1 | Dataset spec and teacher | Claude | P3-T04.1 | IN_REVIEW | User | `training/data_gen/spec.md`; teacher Gemma v3 (P3-D7) |
| P3-T05.2 | Build and filter | Claude | P3-T05.1 | TODO | User | |
| P3-T05.3 | Vet sample | Vet | P3-T05.2 | BLOCKED | User | No vet named yet (VET-1) |

### P3-T06 Training

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T06.1 | Dry run | Claude | P3-T05.2 | TODO | User | |
| P3-T06.2 | QLoRA run | Claude | P3-T06.1, P3-T02.2 | TODO | User | On Kaggle, free |

### P3-T08 Evaluate and package

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T08.1 | Score once | Claude | P3-T03.2, P3-T03.3 | TODO | User | Also after P3-T06.2 if tuning runs |
| P3-T08.2 | Model card and rollback | Claude | P3-T08.1 | TODO | User | |

### P3-T10 Chatbot page

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T10.1 | Local chat page | Claude | P3-T02.2, P3-T02.3 | IN_PROGRESS | User | Model on Kaggle, not the laptop (P3-D10); `/chat`, `src/vetai/chat.py`; 8 tests in `tests/safety/test_chat.py`, seen failing first. End to end 2026-12-13: one dog question, about 25 min, audited (trace 0bb80935); shown "no evidence": 5 well-formed claims all refused species_not_in_source (P3-D11) |

### P3-T09 Close

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T09.1 | Reviews and exit report | Claude | P3-T08.2, P3-T10.1 | TODO | User | `evals/reports/phase_3_exit.md` |

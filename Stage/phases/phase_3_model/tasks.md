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
| P3-T02.2 | Kaggle notebook runner | Claude | P3-T01.2 | IN_PROGRESS | User | Private dataset uploaded; both models running on Kaggle (`scripts/kaggle_run.py`, `training/kaggle/answer.py`) |
| P3-T02.3 | Writer prompt and output parsing | Claude | - | IN_REVIEW | User | `src/vetai/generation/`; 18 tests in `tests/safety/test_generation.py`, seen failing first |

### P3-T03 Bake-off

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T03.1 | Frozen development passages | Claude | - | IN_REVIEW | User | 159 questions, 953 passages; sha256 b589741d... (`assumptions.md`), `scripts/freeze_dev_passages.py` |
| P3-T03.2 | New test questions | Claude | - | TODO | User | Written by Claude (P3-D6) |
| P3-T03.3 | Run the candidates | Claude | P3-T02.1, P3-T02.3, P3-T03.1 | TODO | User | |

### P3-T04 Error analysis

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T04.1 | Why answers were lost | Claude | P3-T03.3 | TODO | User | |

### P3-T05 Training data

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T05.1 | Dataset spec and teacher | Claude | P3-T04.1 | TODO | User | Teach behaviour (P3-D7) |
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
| P3-T10.1 | Local chat page | Claude | P3-T02.1, P3-T02.3 | TODO | User | |

### P3-T09 Close

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P3-T09.1 | Reviews and exit report | Claude | P3-T08.2, P3-T10.1 | TODO | User | `evals/reports/phase_3_exit.md` |

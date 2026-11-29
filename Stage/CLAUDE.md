# Working in Stage/

`Stage/` is where the shippable VetAI product is built, one phase at a time. The full plan is in
[`docs/PLAN.md`](docs/PLAN.md). The rules are in [`../ground_rules.md`](../ground_rules.md) (whole repo)
and [`ground.md`](ground.md) (Stage).

## Resume a session (do this every time)

1. Read `../ground_rules.md`, then `ground.md`.
2. Read `notes.md` (where we stand) and `tasks.md` (which phase is active, and blockers).
3. Open the active phase folder in `phases/` and read its `phase.md`, `ground.md`, `tasks.md`, `notes.md`.
4. Run `python plot.py` to see the flow, the status and the next task.
5. Tell the user in two or three lines where we stand and what is next, then continue.

## Files and what each one is for

| File | Purpose | When it changes |
|---|---|---|
| `ground.md` | How agents work here: delegation, review, definitions of ready and done | When a rule changes, with user approval |
| `assumptions.md` | Approaches compared, decisions, assumptions, open questions | At every decision |
| `notes.md` | Current state, done, issues, next steps, resume checkpoint | After every meaningful step |
| `tasks.md` | Phase status and cross-phase blockers | When a phase or blocker changes |
| `phases/<phase>/tasks.md` | Status of every task in that phase. **The only place task status lives** | After every step |
| `phases/<phase>/phase.md` | Objective, entry and exit tests, full task cards | When scope changes |
| `plot.py` | Runnable map of the build flow and status | When the flow changes |
| `docs/` | Plan, flow diagrams, decision records, traceability, risks, licences, open decisions | As listed in each file |

## Layout

```
Stage/
  CLAUDE.md  ground.md  assumptions.md  notes.md  tasks.md  plot.py
  docs/      PLAN.md  FLOW.md  decisions/  traceability.csv  open_decisions.md  risks.md  licences.md
  phases/    README.md  phase_0_foundation/ ...
  src/vetai/ product code (each folder has its own ground.md)
  tests/     unit/  integration/  safety/
  evals/     datasets/  runners/  safety/  reports/
  training/  data_gen/  configs/  scripts/  model_cards/
  scripts/   helper scripts (checks, backups, database, reconstruction)
  migrations/ numbered SQL per database
```

Code folders are created by the phase that needs them, not in advance.

## Commands

| Command | What it does |
|---|---|
| `python plot.py` | Shows the build flow, status, blockers and next task |
| `python plot.py --diagram` | Rewrites `docs/FLOW.md` from the trackers |
| `python plot.py --check` | Fails if a tracker row is malformed or a dependency is unknown |

| `.\scripts\up.ps1` | Starts database, roles, migrations, audit check, then the API (127.0.0.1:8000) |
| `.\scripts\check.ps1` | Every check: hygiene, trackers, traceability, format, lint, mypy, all tests |
| `python scripts/reconstruct.py <trace_id>` | Rebuilds a query from the audit trail; verifies the chain |

The project Python is `%LOCALAPPDATA%\vetai\venv\Scripts\python.exe`; the `.ps1` scripts set it up via
`scripts/env.ps1`. Full command list: [`README.md`](README.md).

## Hard limits (details in `../ground_rules.md`)

- Never commit, push, merge or create branches. Give the user the commands.
- Ask before installs, downloads, spending, outside calls, deletions and scope changes.
- Never touch `../PoC/`, `../PRD_Documents/` or `../SQL_Dump/`.

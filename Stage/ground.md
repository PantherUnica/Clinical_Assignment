# Stage ground rules

These add to [`../ground_rules.md`](../ground_rules.md). They cannot relax it.

## 1. Start of every session

1. Read `../ground_rules.md`, this file, `notes.md`, `tasks.md`, and the active phase folder.
2. Run `python plot.py`.
3. State in two or three lines where we stand and what is next.

## 2. Before starting a task

- The task must be **ready** (section 5). If not, mark it `BLOCKED` with the reason.
- Restate the task in one or two sentences: what changes, and how we will know it worked.
- For a real design choice, compare 3 to 5 approaches (pros, cons, effort, risk), pick one, and record
  it in `assumptions.md` (or a decision record in `docs/decisions/` if it affects other phases).
- Set the task to `IN_PROGRESS` in the phase `tasks.md`.

## 3. Delegation to sub-agents

- Use sub-agents for independent work that can run in parallel: research, separate modules, reviews.
- Every delegated task states: scope, the files it may create or change, files it must not touch,
  the deliverable, and the tests that prove it.
- Agree interfaces (types, function signatures, file formats) **before** parallel work starts.
- Two agents never edit the same file at the same time.
- The main agent owns planning, integration and final quality. It reads every delegated result.
- Simple summarising work may go to a cheaper model. Safety-critical code is never written or reviewed
  only by a cheaper model.

## 4. Review

- Every task output is read and tested before it is marked `VERIFIED`.
- An agent reporting "done" is not evidence. Evidence is a passing test run, an output, or a file check,
  recorded in the `Evidence` column of the phase `tasks.md`.
- Safety-critical code (verification, species and dose handling, fail-closed paths, audit, auth) gets a
  second, separate review pass focused only on safety and security.
- If review finds a problem: status `CHANGES_REQUESTED`, the problem written in the phase `notes.md`,
  then fix and review again.
- Keep working on other independent tasks while reviews or delegated work are running.

## 5. Definition of Ready

A task may start when:
- it traces to a PRD requirement or a plan item;
- its "done when" check is written;
- its dependencies are `VERIFIED`, or explicitly stubbed with the stub recorded;
- the test method is known (and for AI work, the evaluation method).

## 6. Definition of Done

A task is `VERIFIED` when:
- code and docs are complete, and checks pass (`format`, `lint`, `type`, tests);
- it meets its "done when" check, with evidence recorded;
- audit and logs are emitted where the task touches the answer path;
- `tasks.md` and `notes.md` are updated.

**Clinical and AI tasks need more.** Engineering tests alone are never enough. They also need:
- the relevant evaluation metrics measured and recorded;
- the relevant safety scenarios passing, with zero failures on zero-tolerance cases;
- for anything that changes clinical answers, a vet review (or the task stays `BLOCKED` on the vet);
- reproducible results where required (the verifier) and fail-closed behaviour where required.

## 7. Task status values

| Status | Meaning |
|---|---|
| `TODO` | Not started |
| `IN_PROGRESS` | Being worked on |
| `IN_REVIEW` | Built; being reviewed or tested |
| `CHANGES_REQUESTED` | Review found a problem; being fixed |
| `VERIFIED` | Done, with evidence |
| `BLOCKED` | Cannot proceed; reason in the `Evidence` column and in `notes.md` |

Who owns a task: `Claude` (builds), `User` (decides, reviews, runs git), `Vet`, `Legal` or `GPU`
(not yet available, so their tasks are `BLOCKED`).

## 8. Keeping records up to date

- Update the phase `tasks.md` and `notes.md` after every meaningful step, not at the end.
- Record every decision in `assumptions.md` or `docs/decisions/` at the time it is made.
- Before context compaction or a hand-off, write a checkpoint in `notes.md`: what is done, what is in
  progress, open problems, next three actions.

## 9. End of a phase

1. Integrated review of the whole phase, plus a separate security and safety pass.
2. Exit report in `evals/reports/phase_<n>_exit.md`: what was built, what was tested and how, what is
   not done, decisions made, risks.
3. Update all trackers. Run `python plot.py --check`.
4. Give the user the exact git commands for the phase branch.
5. **Stop.** The next phase starts only after the user approves.

## 10. Writing phase plans

- A phase is planned in full (task cards) only when it is about to start, using what earlier phases taught.
- Every task card has: ID, PRD reference, dependencies, steps, deliverable, tests, done-when, watch-outs, owner.
- Task IDs look like `P0-T03.2` (phase 0, task 3, subtask 2). IDs are never reused or renumbered.

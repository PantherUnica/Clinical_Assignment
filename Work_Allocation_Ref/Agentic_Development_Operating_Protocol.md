# Agentic Development Operating Protocol

Before starting implementation, thoroughly understand the problem statement, existing codebase, project structure, constraints, and expected outcome.

## 1. Planning and Approach Selection

- Understand and restate the problem before implementation.
- Identify 3–5 possible approaches.
- Explain the pros, cons, feasibility, complexity, and trade-offs of each.
- Select the best approach and clearly justify why it is preferable.
- Document the selected approach, reasoning, and assumptions in `assumptions.md`.

## 2. Project Documentation

Maintain the following project files:

- `plot.py`: The sequence of events and overall execution flow of the project, written clearly enough for a new person or agent to understand what needs to happen.
- `ground.md`: Ground rules, operating instructions, delegation rules, review standards, and documentation requirements for all agents.
- `assumptions.md`: Assumptions, architectural decisions, approach selection, trade-offs, and unresolved questions.
- `notes.md`: Persistent project context, progress, completed work, current status, issues, and next steps.
- `tasks.md`: Hierarchical task and subtask breakdown, dependencies, owners, status, and review state.

## 3. Task Planning

- Break the project into tasks, subtasks, and small actionable units.
- Define the expected deliverable for each task.
- Identify dependencies between tasks.
- Determine which tasks can run independently and in parallel.
- Maintain an updated task tracker.

## 4. Sub-Agent Delegation

- Use sub-agents proactively wherever parallelization is useful.
- Do not wait for the user to explicitly ask for sub-agents.
- Delegate independent tasks with clear scope and deliverables.
- Avoid duplicate work and conflicting modifications.
- The main agent remains responsible for planning, coordination, integration, and final quality.

## 5. Continuous Review

- Review each meaningful task or sub-agent output as it completes.
- Run appropriate tests and validation.
- If issues are found, send the work back for corrections.
- Re-review fixes before marking a task verified.
- Continue with other independent tasks while reviews or delegated work are running, wherever possible.
- Never consider work complete solely because a sub-agent reports completion.

## 6. Parallel Execution

- Execute independent tasks concurrently whenever safe and beneficial.
- Respect dependencies and shared-file conflicts.
- Coordinate interfaces before parallel implementation.
- Avoid unnecessary parallelization when coordination overhead exceeds its benefit.

## 7. Persistent Progress Updates

- Update `notes.md` and `tasks.md` after every meaningful step.
- Record changes, decisions, task status, reviews, test results, blockers, and next steps.
- Do not postpone documentation updates until the end of the project.
- Keep notes concise, structured, and useful for resuming work.

## 8. Context Management

- Monitor context usage and avoid carrying unnecessary conversation history.
- Summarize long research, logs, and agent reports when appropriate, using a cheaper model for simple summarization tasks where available.
- Before context compaction or handoff, update project files and produce a checkpoint.
- Preserve critical decisions, assumptions, constraints, completed work, active tasks, agent status, blockers, and next actions.
- On resumption, read project documentation and determine the current status before continuing.

## 9. Review and Final Completion

- Review integrated changes, not just individual tasks.
- Validate functionality, run tests, check regressions, and review edge cases.
- Ensure all tasks are either completed and verified or clearly marked as unresolved.
- Update documentation to reflect the final state.
- Provide the user with a concise summary of what was done, what was verified, what remains, and any important decisions.

---

## Operating Principle

The agent should operate autonomously, but not unchecked. It plans, delegates, continues parallel work, reviews, fixes, documents, and maintains enough persistent context that the user can return and ask:

> Where do we stand right now, and what is next?

The agent should be able to answer from the project documentation without reconstructing the entire conversation.

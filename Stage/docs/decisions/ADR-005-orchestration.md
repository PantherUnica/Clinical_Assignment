# ADR-005 · Agent orchestration (the DAT tree)

**Status:** Proposed (2026-11-29). Built in Phase 4. **PRD items:** OQ-6, D-1 (routing mechanism),
FR-007, AI-005, AI-006, GAP-5.

## Context
The PRD requires one parent (Root) that dispatches children in parallel, children that report only to
the parent, a barrier before synthesis, timeout and quorum rules, and a fully auditable run graph. The
routing contract is fixed (input: mapped concepts plus sub-question labels; output: the set of children);
the mechanism is open.

## Options
| Option | For | Against |
|---|---|---|
| **Own small runtime on Python asyncio, typed child interface, rule-based routing table** | Parent-to-child-only is enforced by construction; easy to audit and test; no extra dependency | We write and maintain it (small) |
| LangGraph | Ready graphs, checkpoints | Any node may call any node; heavier dependency; version churn |
| CrewAI or AutoGen | Multi-agent features | Built for agents talking to each other, which the PRD forbids |
| Learned router (a model picks children) | Flexible | Not deterministic; hard to test "which agents fire for question X" |

## Choice
Own asyncio runtime with a rule table for routing (D-1 proposed answer: rules).

## Consequences
- Children cannot reference each other: they receive only their sub-question and return a typed result.
- Same concepts and labels always select the same children, so routing is testable.

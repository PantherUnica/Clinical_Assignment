# ADR-006 · Model gateway

**Status:** Proposed (2026-11-29). **PRD items:** OQ-1, NFR-010, AI-001; user decision: local models,
DeepInfra for comparison only.

## Context
Models change: we will compare several, fine-tune one, run small ones on the laptop and larger ones on a
GPU later. Sending book passages to an outside service needs the user's approval each time it is enabled.

## Options
| Option | For | Against |
|---|---|---|
| **One internal interface (generate, embed, re-rank, entailment) with providers behind it: fake (tests), Ollama or llama.cpp (laptop), vLLM (GPU), DeepInfra (comparison, opt-in)** | Swap models by configuration; every call recorded; outside calls impossible unless enabled | Small adapter per provider |
| Call each provider directly where needed | Less code at first | Provider details spread through the code; hard to audit |
| LiteLLM proxy | Many providers at once | Another service; more surface than we need |

## Choice
One gateway in `src/vetai/models/`. Most local servers and DeepInfra speak the OpenAI-compatible API, so
one HTTP adapter covers them. Outside providers stay disabled unless `VETAI_ALLOW_EXTERNAL_PROVIDERS=true`.

## Consequences
- Every call records provider, model, version, tokens and time for the audit and cost reports.
- Phase 0 ships only the interface and a fake provider; real providers arrive in Phase 3.

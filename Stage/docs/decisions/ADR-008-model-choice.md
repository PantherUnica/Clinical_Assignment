# ADR-008 · Model choice

**Status:** Open. Decided by measurement: embeddings and re-ranker in Phase 2, answer model in Phase 3.
**PRD items:** OQ-1 (answer model), OQ-2 (embedding and re-ranker).

## Candidates (availability and licence checked before any download)

| Role | Candidates | Baseline |
|---|---|---|
| Answer model | Qwen3.5 4B and 9B, a small Gemma, a Mistral Small or Nemo, a Llama 3.x 8B | PoC: gpt-5-mini scored 3.97/5 |
| Embeddings | `BAAI/bge-m3`, `Qwen/Qwen3-Embedding-0.6B`, `BAAI/bge-base-en-v1.5` | PoC: `text-embedding-3-small` |
| Re-ranker | `Qwen/Qwen3-Reranker-0.6B`, `BAAI/bge-reranker-v2-m3` | PoC: none |
| Entailment check (verifier, may only reject) | A small natural-language-inference model, pinned by revision | none |

## Decided so far

**Embeddings, 2026-12-11:** `BAAI/bge-base-en-v1.5`, the only one the user approved. The other two were **not
compared**, and the Phase 2 gate was not met with it (`evals/reports/retrieval.md`), so this stays open.

**Re-ranker, 2026-12-12:** none. `BAAI/bge-reranker-base` was tried and made search worse and slower.

## How it will be decided
Same frozen passages for every answer model; scored on accuracy, citation accuracy, multi-book synthesis,
conflict reporting, correct and wrong refusals, speed and memory on the laptop, cost, and licence. A
fine-tuned model replaces its base only if it beats it on held-out data with zero safety failures.

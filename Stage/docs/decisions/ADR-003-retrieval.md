# ADR-003 · Retrieval approach

**Status:** Proposed (2026-11-29). Models are chosen by measurement in Phase 2 (see ADR-008).
**PRD items:** FR-008, FR-009, OQ-2; PoC finding F5.

## Context
The PoC used vector search only, top 6 passages. Required books reached the top 6 in only 69% of test
questions, and the second book of a conflict was often missing. Drug names, doses and abbreviations are
exact strings, which vector search handles poorly.

## Options
| Option | For | Against |
|---|---|---|
| Vector search only (PoC) | Simple | Misses exact terms; measured 69% |
| Keyword (full text) only | Exact terms | Misses paraphrases |
| **Hybrid: Postgres full text plus pgvector, reciprocal rank fusion, then a local re-ranker; per-book and species-aware queries for multi-book and conflict questions** | Gets both exact and meaning matches; all in Postgres | More moving parts to tune |
| Generate a hypothetical answer first, then search (HyDE) | Can help recall | Puts model text into retrieval; harder to audit |

## Choice
Hybrid retrieval as above, tuned on the development set only.

## Consequences
- Success is measured against the PoC baseline (69% required-book recall) on the held-out set.
- Retrieval never fills a gap: when nothing relevant is found, it says so.

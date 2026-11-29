# ADR-004 · Textbook store: passages linked to codes, not a graph engine

**Status:** Proposed (2026-11-29). **This changes PRD wording, so it needs the user's sign-off as a PRD
change (Master PRD §M) before Phase 2 builds the store.**
**PRD items:** OQ-4 (knowledge graph engine), FR-009, PRD §12 ("textbook knowledge store / knowledge graph").

## Context
The PRD describes textbooks being turned into a knowledge graph of facts and relationships. Extracting
facts automatically from 36,224 passages is error-prone, and every extracted fact would need checking
against its page, because citations must point to real passages (AI-002). The existing `kb.*` tables in
the dump look like such extracted facts, but their sources could not be traced (finding F4).

## Options
| Option | For | Against |
|---|---|---|
| Graph database (for example Neo4j) of extracted facts | Matches PRD wording; relationship queries | Extraction errors become "facts"; another engine; provenance harder |
| Reuse the existing `kb.*` fact tables | Already populated | No traceable source; cannot be cited |
| **Passages stored with page provenance, tagged with SNOMED, VeNom and LOINC codes and species; relationships taken from the ontologies** | Every answer cites a real page; concept-aware retrieval; one engine | Fewer explicit relationships between facts |

## Choice
Passages linked to concept codes, in `vetai_knowledge`. A graph engine is added later only if tests show
questions we cannot answer without it.

## Consequences
- The PRD's FR-009 behaviour ("factual retrieval with source references") is met; the storage shape differs.
- Recorded as a proposed PRD change in `open_decisions.md` (item ST-1).

# ADR-004 · Textbook store: a graph first, with passages as the fallback

**Status:** Changed by the user, 2026-12-11: build a knowledge graph, and fall back to passages when the
graph finds nothing. This follows the PRD's wording, so no PRD change is needed (ST-1 closed).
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

## Choice (the user's, 2026-12-11)
A graph is asked first. When it finds nothing, the passages linked to codes are searched instead.

Claude's design for it, which the user may change:
- **Passages are built first.** Both need them: every link in the graph names the passage it came from.
- **The graph finds passages; it never states a fact by itself.** The vet still reads the book's own passage
  (P1-D8), so a wrong link can bring up the wrong page but cannot put a made-up fact in front of the vet.
- **Nodes** are drugs, diseases, species and findings, with their codes. **Links** come from SNOMED CT and
  VeNom, and from concepts that share a passage. No model invents links.
- **It lives in Postgres tables,** beside the passages: one database to secure and back up. A graph engine
  such as Neo4j is added only if measured to be needed.

The DAT (the tree of agents) is a separate thing: it decides which agent is asked, and is built in Phase 4.
Its knowledge agents will use this graph.

## Consequences
- Passages (P2-T02) come before the graph (P2-T05.4).
- The graph must beat passages alone on the development questions, or the user is told. **Measured
  2026-12-11: it does not when asked first; joined with the search it helps a little (P2-D5).**

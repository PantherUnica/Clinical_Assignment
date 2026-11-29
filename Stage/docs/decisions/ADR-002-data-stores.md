# ADR-002 · Data stores

**Status:** Proposed (2026-11-29). **PRD items:** OQ-3 (vector database), OQ-5 (pharmacology database),
DP-003 and DP-004 (store separation), Security §1 data classes.

## Context
The PRD requires eight logically separate stores: textbook knowledge, literature index, ontology,
pharmacology, citation/evidence, patient context, agent state, and audit. Patient data must never mix
with corpus data, and the audit must not be changeable by the application. The existing SNOMED, VeNom and
LOINC data is already in Postgres dumps that use pgvector. The laptop has 15 GB of RAM.

## Options
| Option | For | Against |
|---|---|---|
| **One Postgres 16 server with pgvector, four databases, separate roles** | Reuses the dumps directly; real permission boundaries; vectors, full text and relational data in one engine; low memory | One server is a shared failure point (acceptable locally; production may split) |
| Postgres plus a separate vector database (Qdrant, Milvus) | Specialised vector search | Another service to run, back up and secure; provenance split across systems |
| ChromaDB as in the PoC | Already used | No roles, no transactions, no full text; not suited to patient or audit data |
| One database with schemas | Simplest | Weaker separation; one role mistake exposes everything |

## Choice
One Postgres 16 server (image `pgvector/pgvector:0.8.1-pg16`, pinned) with four databases:

| Database | Holds (PRD stores) | Application role may |
|---|---|---|
| `vetai_knowledge` | Textbook passages, literature index, ontology, pharmacology, citation/evidence | Read only |
| `vetai_patient` | Patient and case context, saved SOAP notes | Read and write |
| `vetai_agent_state` | DAT run state | Read and write |
| `vetai_audit` | Audit events | Insert and read only (no update, no delete) |

Schemas are owned by a separate migration role. Ingestion (Phase 2) gets its own write role for knowledge.

## Consequences
- The online path physically cannot write knowledge or change audit, which tests can prove.
- Encryption at rest, retention and residency are decided later (SD-4, SD-5, REG-1).

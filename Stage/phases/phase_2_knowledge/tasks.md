# Phase 2 tasks

The only place Phase 2 task status lives. Cards with full detail are in [`phase.md`](phase.md).
Status values and meanings are in [`../../ground.md`](../../ground.md) section 7.
`Depends` lists task IDs separated by commas, or `-`. Keep the column layout unchanged: `plot.py` reads it.

### P2-T01 Corpus audit

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T01.1 | Book register with hashes | Claude | - | IN_REVIEW | User | `corpus/books.json`: 18 files, 1 duplicate; `tests/unit/test_corpus.py` |
| P2-T01.2 | Extraction quality report | Claude | P2-T01.1 | IN_REVIEW | User | `evals/reports/corpus_audit.md`; `tests/unit/test_corpus.py` |
| P2-T01.3 | Which books go in | User | P2-T01.2 | VERIFIED | User | Accepted 2026-12-11 (P2-D2) |

### P2-T02 Passages

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T02.1 | Page text that keeps its lines | Claude | P2-T01.2 | IN_PROGRESS | User | |
| P2-T02.2 | Passage builder | Claude | P2-T02.1 | TODO | User | |
| P2-T02.3 | Store and load | Claude | P2-T02.2 | TODO | User | |
| P2-T02.4 | Open the page | Claude | P2-T02.3 | TODO | User | |
| P2-T02.5 | Measure what can be shown | Claude | P2-T02.3 | TODO | User | |

### P2-T03 Embeddings

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T03.1 | Approval and install | User | - | BLOCKED | User | Needs the user's yes to install packages and download models |
| P2-T03.2 | Compare models | Claude | P2-T03.1, P2-T02.3, P2-T04.1 | TODO | User | |
| P2-T03.3 | Embed everything | Claude | P2-T03.2 | TODO | User | |

### P2-T04 Retrieval

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T04.1 | Question sets | Claude | - | TODO | User | |
| P2-T04.2 | Full-text search | Claude | P2-T02.3 | TODO | User | |
| P2-T04.3 | Hybrid search | Claude | P2-T04.2, P2-T03.3 | TODO | User | |
| P2-T04.4 | Species, several books, conflicts | Claude | P2-T04.3 | TODO | User | |
| P2-T04.5 | Re-ranker | Claude | P2-T04.3 | TODO | User | |

### P2-T05 Ontology

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T05.1 | What is in the dumps | Claude | - | TODO | User | |
| P2-T05.2 | Load chosen tables | Claude | P2-T05.1 | TODO | User | |
| P2-T05.3 | Map text to codes | Claude | P2-T05.2 | TODO | User | |
| P2-T05.4 | Knowledge graph | Claude | P2-T05.3, P2-T02.3 | TODO | User | |

### P2-T06 PubMed Central slice

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T06.1 | Scope and approval | User | - | BLOCKED | User | Needs the user's yes to call an outside service |
| P2-T06.2 | Fetch and load | Claude | P2-T06.1, P2-T02.3 | TODO | User | |

### P2-T07 Pharmacology

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T07.1 | Schema and no-data rule | Claude | - | TODO | User | |
| P2-T07.2 | Draft rows for a short drug list | Claude | P2-T07.1, P2-T02.2 | TODO | User | |
| P2-T07.3 | Vet review | Vet | P2-T07.2 | BLOCKED | User | No vet named yet (VET-1) |

### P2-T08 Versioning

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T08.1 | Corpus version, rebuild and rollback | Claude | P2-T03.3 | TODO | User | |

### P2-T09 Phase close

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T09.1 | Gate run and reviews | Claude | P2-T02.4, P2-T02.5, P2-T04.4, P2-T04.5, P2-T05.4, P2-T07.1, P2-T08.1 | TODO | User | |
| P2-T09.2 | Exit report and handover | Claude | P2-T09.1 | TODO | User | |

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
| P2-T02.1 | Page text that keeps its lines | Claude | P2-T01.2 | IN_REVIEW | User | `knowledge/pages.py`, `scripts/extract_pages.py`: 16 books; order jumps marked by line; `tests/safety/test_page_lines.py` |
| P2-T02.2 | Passage builder | Claude | P2-T02.1 | IN_REVIEW | User | `knowledge/passages.py`; `tests/safety/test_passages.py`. Independent safety review not done |
| P2-T02.3 | Store and load | Claude | P2-T02.2 | IN_REVIEW | User | Migration 0002, `scripts/load_corpus.py`: 113,133 passages; `tests/integration/test_passages_db.py`. Loader role: P2-D4 |
| P2-T02.4 | Open the page | Claude | P2-T02.3 | IN_REVIEW | User | Checked for every passage at load; what it does not prove is in `notes.md` |
| P2-T02.5 | Measure what can be shown | Claude | P2-T02.3 | IN_REVIEW | User | `scripts/eval_showable.py`, `corpus_audit.md`: 49 of 749 (7%), against 6%; 335 could not be matched |

### P2-T03 Embeddings

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T03.1 | Approval and install | User | - | VERIFIED | User | Approved 2026-12-11; bge-base-en-v1.5 runs offline, its files pinned by hash; `tests/unit/test_embedding.py` |
| P2-T03.2 | Compare models | Claude | P2-T03.1, P2-T02.3, P2-T04.1 | BLOCKED | User | Only bge-base measured: the other two models need the user's yes |
| P2-T03.3 | Embed everything | Claude | P2-T03.2 | IN_REVIEW | User | `scripts/embed_corpus.py`: every passage that may be shown, and its chapter. The rest are not embedded |

### P2-T04 Retrieval

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T04.1 | Question sets | Claude | - | IN_REVIEW | User | `evaluation/questions.py`. The PoC's 69% reproduced from its saved passages, on 26 of the 31: the other 5 name no book |
| P2-T04.2 | Full-text search | Claude | P2-T02.3 | IN_REVIEW | User | `retrieval/fulltext.py`; measured in `notes.md`: 83% of books, 11% of pages (development) |
| P2-T04.3 | Hybrid search | Claude | P2-T04.2, P2-T03.3 | IN_REVIEW | User | `retrieval/hybrid.py`; measured in `evals/reports/retrieval.md` |
| P2-T04.4 | Species, several books, conflicts | Claude | P2-T04.3 | IN_REVIEW | User | `retrieval/hybrid.py`, `tests/integration/test_graph.py`. One query per book was not built |
| P2-T04.5 | Re-ranker | Claude | P2-T04.3 | IN_REVIEW | User | Tried and rejected: 75% against 81%, and 8 s slower (`evals/reports/retrieval.md`) |

### P2-T05 Ontology

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T05.1 | What is in the dumps | Claude | - | IN_REVIEW | User | `evals/reports/ontology_audit.md`; `tests/unit/test_dump.py` |
| P2-T05.2 | Load chosen tables | Claude | P2-T05.1 | IN_REVIEW | User | Migration 0005, `scripts/load_ontology.py`: 510,470 concepts; `tests/integration/test_ontology_db.py` |
| P2-T05.3 | Map text to codes | Claude | P2-T05.2 | IN_REVIEW | User | `ontology/lookup.py`: exact names only; `tests/integration/test_ontology_db.py` |
| P2-T05.4 | Knowledge graph | Claude | P2-T05.3, P2-T02.3 | IN_REVIEW | User | Migration 0006, `graph/`: 363,133 links; joined with the search (P2-D6); `tests/integration/test_graph.py` |

### P2-T06 PubMed Central slice

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T06.1 | Scope and approval | User | - | BLOCKED | User | Needs the user's yes to call an outside service |
| P2-T06.2 | Fetch and load | Claude | P2-T06.1, P2-T02.3 | TODO | User | |

### P2-T07 Pharmacology

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T07.1 | Schema and no-data rule | Claude | - | IN_REVIEW | User | Migration 0004, `pharmacology/`; `tests/integration/test_pharmacology.py`; seven broken guards all caught |
| P2-T07.2 | Draft rows for a short drug list | Claude | P2-T07.1, P2-T02.2 | BLOCKED | User | Needs a drug list that the user approves |
| P2-T07.3 | Vet review | Vet | P2-T07.2 | BLOCKED | User | No vet named yet (VET-1) |

### P2-T08 Versioning

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T08.1 | Corpus version, rebuild and rollback | Claude | P2-T03.3 | IN_REVIEW | User | `corpus/version.json`, `bundle.py`; restore and rollback tried on a copy 2026-12-11; `tests/integration/test_graph.py` |

### P2-T09 Phase close

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P2-T09.1 | Gate run and reviews | Claude | P2-T02.4, P2-T02.5, P2-T04.4, P2-T04.5, P2-T05.4, P2-T07.1, P2-T08.1 | IN_REVIEW | User | First gate missed (56%). **New gate met: 97%, target 95%** (P2-D7, `evals/reports/retrieval.md`). Safety review done |
| P2-T09.2 | Exit report and handover | Claude | P2-T09.1 | IN_REVIEW | User | `evals/reports/phase_2_exit.md`: all exit tests met; waiting for approval |

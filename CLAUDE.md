# VetAI Phase 2: start here

This repository builds a decision-support tool for credentialed veterinarians. A vet asks a clinical
question about one animal and gets a species-aware answer where every claim is cited to its source.
The product rules live in `PRD_Documents/MASTER_PRD.md`.

## Read in this order

1. [`ground_rules.md`](ground_rules.md): rules for the whole repo. They override everything below them.
2. [`Stage/CLAUDE.md`](Stage/CLAUDE.md): how to work in `Stage/`, where the product is being built.
3. [`Stage/notes.md`](Stage/notes.md): where we stand and what is next.
4. [`Stage/tasks.md`](Stage/tasks.md): the current phase and its task status.
5. The current phase folder under [`Stage/phases/`](Stage/phases/).

To see the whole flow and current status: `python Stage/plot.py`

## Folders

| Folder | What it is | Who may change it |
|---|---|---|
| `Stage/` | The product being built, phase by phase | Claude, under the rules |
| `PRD_Documents/` | Product and technical specifications. `MASTER_PRD.md` is the source of truth | Only through an approved PRD change (Master PRD §M) |
| `PoC/` | Finished proof of concept: book RAG over 17 books, with evaluation results. Frozen baseline | Nobody. Read and copy from it only |
| `Work_Allocation_Ref/` | Work method, checklist and the phase plan (`plan_phases.md`) | The user |
| `Data_Sources/` | Candidate data sources and licence notes | The user |
| `SQL_Dump/` | Postgres dumps with SNOMED CT, VeNom and LOINC (about 16 GB, not in git) | Nobody. Read only |
| `output/` | Rendered architecture diagrams | Regenerated from `PRD_Documents/ARCHITECTURE.md` |

## Where rules live (most general first)

`ground_rules.md` → `Stage/ground.md` → `Stage/phases/<phase>/ground.md` → `Stage/src/vetai/<folder>/ground.md`.

A lower file may add or tighten a rule. It may never relax one.

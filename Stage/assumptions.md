# Assumptions, decisions and open questions

Cross-phase decisions with long reasoning have their own record in [`docs/decisions/`](docs/decisions/).
Phase-only decisions are in each phase's `assumptions.md`.

## 1. The problem, restated

Build the product described in `PRD_Documents/MASTER_PRD.md` so it can be shipped: a vet asks a clinical
question about one animal and gets a species-aware answer in which every claim is cited to a source that
actually supports it. The model must run locally, and we will select and fine-tune it ourselves.
The finished book-RAG proof of concept in `PoC/` is the starting point and the baseline to beat.

## 2. Approach selection

| Approach | Pros | Cons | Effort | Verdict |
|---|---|---|---|---|
| A. Extend `PoC/` in place | Fastest start | Carries the unsafe verifier and prototype structure forward; loses the baseline | Low | Rejected |
| **B. New `Stage/`, port proven PoC code, trust core first** | Fixes the biggest safety risk first; PoC stays a clean baseline; every step measurable | User-facing UI arrives late | Medium | **Chosen** |
| C. Build skeletons of all PRD services first | Whole shape visible early | Many empty parts; safety proven last | High | Rejected |
| D. Build on an agent framework | Ready-made orchestration | Dependency churn; harder to prove parent-to-child-only calls and full audit | Medium | Rejected |
| E. Fine-tune the model first | Model work starts early | No trustworthy filter or evaluation yet to build or judge training data; needs a GPU we do not have | High | Rejected |

**Why B:** the PoC showed its citation gate can pass dangerous claims (finding F1). Every later phase
(knowledge, fine-tuning, agents, UI) depends on a gate we can trust, so it comes first. B also keeps the
PoC intact as the measurement baseline.

## 3. Findings that shaped the plan (2026-11-28)

| ID | Finding | Consequence |
|---|---|---|
| F1 | PoC verifier's word and number checks pass a cat given a dog dose, a flipped negation ("not contraindicated") and a removed "do not" (all score 1.0). A mg-to-mcg plus species swap also passed the number check. The embedding half was not run. | Verifier rebuilt first (Phase 1) |
| F2 | Every `kb.drug_*` dose, interaction and contraindication table in the SQL dump has 0 rows. Only `drug_species` has data (274 rows). | No pharmacology database exists; it must be built and vet-reviewed (Phase 2) |
| F3 | The dump holds SNOMED CT (562,815 concepts), VeNom (6,405 in `standards.venom`, 11,055 staging terms, 9,475 embeddings) and LOINC (96,241, in both dumps). Stored embeddings are 1536-dimensional (OpenAI-sized). | Reuse the codes; re-embed locally; reconcile VeNom counts |
| F4 | Other populated `kb.*` tables (biomarker, logic gates, IoT and more) showed no verified provenance in the rows sampled. | Not used until their source is traced |
| F5 | PoC results: conflicts surfaced 0 of 4 (gpt-5.5); required books in the top 6: 69%; local models never tested. | Targets for Phases 2 and 3 |
| F6 | PubMed Central literature, one of the four required knowledge families, is not ingested. | Added in Phase 2 |
| F7 | Neither DeepInfra nor Fireworks is free. DeepInfra's pricing page says "add a card or pre-pay". Fireworks runs on prepaid credits (10 requests per minute without them). | DeepInfra used only for comparison tests, spending cap about $5 to $10 |
| F8 | Laptop: Ryzen 5 8540U, 15 GB RAM, no NVIDIA GPU, 93 GB free disk. Python 3.14 only. No uv, Ollama, psql or Tesseract on PATH. Docker installed. | Small quantised models locally; training on a GPU later |
| F9 | Extracted book text has OCR errors ("abnom1al", "refen-ed"). | Digits from OCR pages are a dose-safety risk; handled in Phase 1 and 2 |
| F10 | The repository is inside OneDrive. | Virtual environment, model weights and database volumes are kept outside it |

## 4. User decisions (2026-11-28 and 2026-11-29)

| Topic | Decision |
|---|---|
| Models | Run locally. DeepInfra only for comparison tests. Fine-tune our own local model |
| Book licences | Prototype now on the current PDFs; license before any real user |
| Hardware | This laptop now; a GPU machine later |
| Rule files | Three layers: repo, Stage, phase and folder |
| Phase planning | One phase at a time, in full task cards |
| Autonomy | Work freely inside a phase; stop at the end of each phase for approval |
| Team | User decides and reviews; Claude builds. Vet, legal and GPU tasks blocked until someone is named |
| `plot.py` | Runnable map plus flow diagrams |
| Git | One branch per phase. Claude never commits; it gives the exact commands |

## 5. Working assumptions (to confirm or correct)

| ID | Assumption | Risk if wrong | How it gets checked |
|---|---|---|---|
| A-1 | The first species are dogs and cats only | Other species give unsafe answers | Scope guardrail tests (Phase 4); user to confirm |
| A-2 | Users are credentialed vets only (PRD segment 1) | Roles and safety framing change | Open decision UD-1 |
| A-3 | English only | Non-English questions mishandled | Scope guardrail returns `out_of_scope` |
| A-4 | Internal Medicine is the one V1 specialist | Wrong specialist built | Open decision OQ-9 |
| A-5 | A model of 4B to 9B parameters can do the writing step well enough once retrieval and verification are strong | Quality too low locally | Phase 3 bake-off |
| A-6 | A GPU with at least 16 GB of video memory will be available for training | Fine-tuning delayed | Blocker GPU-1 |
| A-7 | Phase 0 audit rule: if the audit log cannot be written, no answer is returned | Lower availability | Recorded as proposed; confirm with user |

## 6. Open questions for the user

See [`docs/open_decisions.md`](docs/open_decisions.md) for the full list with owners.

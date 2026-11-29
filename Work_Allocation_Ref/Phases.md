Context
The book-RAG PoC in PoC/ is complete. The next build is the real product from PRD_Documents/ (source of truth: MASTER_PRD.md), made in a new folder Stage/, production grade, running on a local model that we select and fine-tune.

Your decisions: local model, with DeepInfra only for comparison tests; break the PRD into phases; prototype on the current books and license later; a GPU machine comes later.

Two rules govern every phase: retrieve and verify before writing, and the vet decides.

What I found (this changes the order of work)
#	Finding	Consequence
F1	The PoC verification gate accepts unsafe claims. In a test of its word-overlap and number checks, a cat given the dog dose, "not contraindicated" (negation flipped) and "use in dehydrated animals" ("do not" removed) each scored 1.0 with no missing numbers. A mg-to-mcg and species swap also passed the number check (word overlap 0.67). I did not run the embedding half.	Rebuild the verifier first (Phase 1). It blocks everything else.
F2	All kb.drug_* dose, interaction and contraindication tables in the SQL dump have 0 rows (only drug_species has 274).	There is no pharmacology database. It must be extracted from licensed sources and vet-reviewed.
F3	The dump does hold SNOMED CT (562,815 concepts), VeNom (6,405 rows, plus staging tables) and LOINC (96,241). Embeddings are 1536-d, so a local model needs re-embedding.	Reuse the codes. Start with text matching.
F4	Other populated kb.* tables (biomarker, logic gates, IoT, etc.) show no verified provenance from what I sampled.	Do not use them until their source is traced.
F5	PoC results: conflicts surfaced 0/4 (gpt-5.5), required books retrieved 69%, local models never tested.	Targets for Phases 2 and 3.
F6	PMC literature, one of the four required knowledge families, is not ingested.	Added in Phase 2.
F7	Neither provider is free. DeepInfra asks for a card or prepayment. Fireworks uses prepaid credits and did not list small Qwen, Llama, Gemma or Mistral models by name.	Use DeepInfra, spending cap about $5 to $10.
F8	Laptop: Ryzen 5 8540U, 15 GB RAM, no NVIDIA GPU, 93 GB free. Python 3.14 only; no Ollama, uv, psql or Tesseract on PATH. Docker is installed.	Small quantized models here. Training needs a GPU.
Technical choices (each recorded as a decision record in Stage/docs/decisions/)
Area	Choice	PRD decision
Language, API	Python 3.12 (via uv), FastAPI, Pydantic contracts	OQ-8
Stores	PostgreSQL 16 + pgvector in Docker; separate databases and roles for knowledge, patient, agent state, audit	D-3, D-4, D-5, DP-004
Retrieval	Vector + Postgres full-text, rank fusion, local re-ranker	FR-008/009
Textbook store	Passages linked to concept codes first; a graph engine only if tests show a need. This differs from the PRD "knowledge graph" wording, so it needs your sign-off as a PRD change	D-4, PRD §M
Agent tree (DAT)	Own small asyncio Root with typed children, rule-based routing; no agent framework	D-1
Model serving	One OpenAI-compatible gateway: Ollama or llama.cpp on laptop, vLLM on GPU, DeepInfra for tests	NFR-010
UI	Streamlit for internal testing; a web app (React) in Phase 5	UX-001..010
Model candidates, chosen by test and not by reputation (availability and licence checked before download):

Answer model: Qwen3.5 4B and 9B, a small Gemma, a Mistral and a Llama variant (checklist §5).
Embeddings: bge-m3, Qwen3-Embedding-0.6B, bge-base, against the PoC's text-embedding-3-small baseline.
Re-ranker: Qwen3-Reranker-0.6B, bge-reranker-v2-m3.
Folder layout
Stage/
  README.md  pyproject.toml  docker-compose.yml  .env.example  .gitignore
  docs/        PLAN.md, decisions/, traceability.csv, open_decisions.md, risks.md
  src/vetai/   contracts/ models/ ingestion/ stores/ retrieval/ understanding/
               dat/ synthesis/ verification/ safety/ generation/ soap/ audit/ api/
  ui/
  evals/       datasets/ runners/ safety/ reports/
  training/    data_gen/ configs/ scripts/ model_cards/
  tests/       unit/ integration/ safety/
PoC/ stays frozen as the baseline. Code is copied into Stage and hardened:

Reuse from PoC/	For
src/ingest.py, src/library.py, src/audit_books.py, src/cite.py	Ingestion, page provenance, citations
data/library/chunks/ (36,224 chunks)	Start without repeating extraction and OCR
src/llm.py (use_model, track_usage), src/embeddings.py	Model gateway
src/verify.py (structural and numeric checks)	First two layers of the new gate
eval/metrics.py, judge.py, citation_check.py, compare_llms.py, multibook/, 200-question run	Evaluation harness and baselines
Phases
No dates: each phase ends when its exit test passes. Size is relative (S, M, L).

Phase 0: Foundation (S)
Scaffold Stage/, Python 3.12, Docker Postgres, config, secrets in .env only, tests and CI, structured audit logging from the first commit.
Typed contracts, including the response {answer, citations[], confidence, flags[]}, needs_clarification and out_of_scope.
Decision records, open-decision list with owners, requirement traceability, licence field per source.
Exit: one command starts the stack; tests pass; a stub query is audited.
Phase 1: Trust core and evaluation (M)
Port the eval harness; freeze a held-out test set that is never used for tuning or training.
Adversarial safety set first (wrong species, unit, route, drug, negation, invented dose, fake citation), written as failing tests.
Verifier v2, layered and deterministic:
citation exists and was retrieved;
claim carries a quote found verbatim in the passage;
number, unit, drug, species and route bound together;
negation and contraindication polarity;
pinned local entailment model that may only reject, never approve.
Check generated text after writing: any sentence without a verified claim is removed, or the verified claims are shown directly.
Fail closed when verifier or safety is unavailable.
Exit: every adversarial case rejected, same input gives same verdict, false-rejection rate measured.
Phase 2: Knowledge foundation (L)
Load chunks into Postgres with book, edition, page, species, date and licence.
Local re-embedding; hybrid retrieval and re-ranker chosen on the eval set.
Fix multi-book and conflict retrieval (per-book queries, wider candidates).
Load SNOMED, VeNom, LOINC from the dump (code tables only, to save disk).
PMC open-access slice, filtered to licences allowing commercial use, with publication dates.
Pharmacology v1: extract a limited drug list (cats and dogs) from the formularies; a vet approves every row before it is used; missing entry returns no_data.
Exit: retrieval beats the PoC baseline (69% required books); every passage opens to its page.
Phase 3: Local model selection and fine-tuning (L)
Bake-off, no tuning: same retrieved passages for every candidate, local and DeepInfra. Compare accuracy, citation accuracy, multi-book synthesis, conflicts, refusals, speed, cost, licence.
Error analysis: decide what tuning should fix.
Tune behaviour, not facts: claim extraction with exact quotes, valid JSON, partial answers, honest refusal, conflict reporting, species discipline. Knowledge stays in retrieval. Optionally tune the embedder or re-ranker too.
Training data: a few thousand examples built from our passages by an open-weight teacher whose licence allows training, filtered by Verifier v2, sample-checked by a vet. Do not train on the PoC's GPT answers (provider terms) or on any test question. Split by chapter.
Train: QLoRA on a GPU (about 16 GB video memory minimum, 24 GB comfortable, for models up to 9B), your future machine or a rented one. Scripts are dry-run on a tiny set locally.
Package: quantized build for the laptop, model card, version recorded.
Promotion rule: the tuned model ships only if it beats its base on held-out data with zero safety failures; otherwise ship the base.
Exit: chosen model with a written comparison report.
Step 1 needs only the laptop and DeepInfra. Step 5 is the only part that waits for a GPU.

Phase 4: Clinical intelligence (L)
Scope guardrail, species detection with clarification, concept mapping, decomposition.
DAT Root with parallel children: Reasoning, Literature, Ontology, Pharmacology, Internal Medicine, Provenance Capture. Parent and child only; timeout and quorum.
Synthesis with confidence, conflicts and specialist disagreement.
Open PRD corrections C-5 to C-9; intent-ambiguity decision (D-4).
Exit: the "cat with suspected kidney disease" flow in PRODUCT_FLOW_SPEC.md runs end to end; S-1 to S-10 pass.
Phase 5: Product (L)
API, login and roles, vet verification, patient and case context, follow-ups.
Web UI: openable dated citations, species chip, progress stages, flags.
SOAP: draft, edit, mandatory review before save, AI-versus-vet record.
Encryption, store isolation, no patient data in logs, backups, monitoring.
Exit: login to saved SOAP on synthetic patients; security tests pass.
Phase 6: Validation and sandbox (M, needs vets)
Vet panel writes and scores cases (two reviewers each).
Load and latency tests, rollback drill of the whole bundle (code, model, prompts, indexes, drug data).
Exit: faithfulness meets the agreed bar, 0 critical errors, signed off.
Phase 7: Pilot, then production
Only after: licences confirmed, regulatory and data-retention scope decided, monitoring and incident process live.
Exit: pilot with no critical safety incident, then joint sign-off.
Blockers only people can clear (start now, in parallel)
Item	Needed by
A veterinarian (ideally two) for test cases, drug-row review and scoring	Phase 1 onward; hard stop at Phase 2 pharmacology
Licences for books (replace the PDFDrive and VetBooks.ir copies), SNOMED CT, VeNom, LOINC, drug source	Before any real user; trained weights stay internal until then
Number targets (faithfulness, latency)	Before Phase 6; we measure baselines first
GPU machine or rental budget	Phase 3 step 5
Regulatory scope, hosting, vet verification method	Phase 5 and 7
First work package after approval
Create Stage/ with the layout above; save this plan as Stage/docs/PLAN.md.
Set up Python 3.12, Docker Postgres + pgvector, contracts, audit log, tests.
Write the adversarial safety tests (they fail against the old gate).
Build Verifier v2 until they pass; run it on the PoC's saved claims to measure false rejections.
Port the eval harness and record the baseline.
Installing tools and downloading models will be listed before I run them. I will ask before the first DeepInfra call, because it sends book passages to an outside service; you create the account and put the key in Stage/.env.

How we verify
Every change: unit and safety tests (pytest).
Answer-path change (model, prompt, index, drug data, verifier): safety set plus held-out eval, with versions recorded.
Each phase: its exit test, written to Stage/evals/reports/.
Citations re-read against the original PDF pages, plus a human spot-check.
No clinical feature counts as done on engineering tests alone.
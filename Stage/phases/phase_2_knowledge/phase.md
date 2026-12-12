# Phase 2 · Knowledge foundation

**Objective.** Turn the sources into passages that can be found, opened at their page and safely shown
whole. Phase 1 proved the gate works, but on the PoC's passages it can show only 44 of 749 good claims
(6%): they start or end mid-sentence and do not name their drug. Better passages come first.

**Entry.** Phase 1 approved by the user, 2026-12-11.
**Branch.** The user works on `main`.
**Clinical content.** Real book text, kept outside the repo. No book text leaves the laptop.

**Exit test (all must hold):**
1. Required-book recall at 6 is at least 95% on the 30 new test questions (P2-D7), scored once. It was: beat
   the PoC's 69% on its 31 held-out questions; missed at 56% (P2-D5), and those questions are spent.
2. Every stored passage opens to its page: its text is found in the page it names.
3. No drug row is served unless a vet has reviewed it; a drug and species with no reviewed row gives `no_data`.
4. The share of good claims that can be shown is measured on the new passages and reported, against 6%.
5. `scripts/check.ps1` passes.

Status is in [`tasks.md`](tasks.md). Owner is Claude and reviewer is User unless stated.

---

## P2-T01 · Corpus audit

### P2-T01.1 Book register with hashes
- **Traces to:** DP-006, NFR-009. **Depends on:** none.
- **Steps:** SHA-256 and size of every PDF in the PoC manifest; find duplicates by hash.
- **Deliverable:** `src/vetai/knowledge/corpus.py`, `corpus/books.json` (no book text).
- **Tests:** a changed byte or a missing file is reported; a duplicate is found by hash.
- **Done when:** all 18 files are recorded. **Watch out:** read only; never write into `PoC/`.

### P2-T01.2 Extraction quality report
- **Traces to:** STG-R04, AI-009. **Depends on:** P2-T01.1.
- **Steps:** per book: pages, OCR pages, empty pages, pages with a damaged number, known printed page,
  chapter and section, and the share of PoC chunks that start and end at a sentence.
- **Deliverable:** `evals/reports/corpus_audit.md`, counts only.
- **Tests:** hand-made pages give the expected counts.
- **Done when:** the report names which books are weak and why. **Watch out:** no book text in it.

### P2-T01.3 Which books go in
- **Traces to:** DP-006. **Depends on:** P2-T01.2. **Owner:** User.
- **Steps:** Claude proposes; the user decides on old editions, scanned books and the dictionary.
- **Deliverable:** a decision in `assumptions.md`. **Tests:** none. **Done when:** recorded.

## P2-T02 · Passages

### P2-T02.1 Page text that keeps its lines
- **Traces to:** NFR-009. **Depends on:** P2-T01.2.
- **Steps:** the PoC joined all lines of a page, which lost headings. Compare ways to read the PDFs again
  with lines kept (decision P2-D1); use the PoC's saved OCR text for scanned pages.
- **Deliverable:** `src/vetai/knowledge/pages.py`; text in `%LOCALAPPDATA%\vetai\corpus\`.
- **Tests:** page count equals the PDF's; a sample matches the PoC's words for the same page.
- **Done when:** every kept book is read. **Watch out:** columns and tables; a wrong reading order can
  move a dose under another species.

### P2-T02.2 Passage builder
- **Traces to:** FR-009, P1-D8. **Depends on:** P2-T02.1.
- **Steps:** cut at headings, then at sentences. Never cut inside a table, or between a heading and its
  text. Each passage carries its headings, its drug if it has one, and its pages. At most 3,500 characters.
- **Deliverable:** `src/vetai/knowledge/passages.py`.
- **Tests (safety, first):** a warning heading stays with its text; a dose keeps its species and drug; an
  unclear boundary marks the passage not showable rather than guessing.
- **Done when:** tests pass and every passage starts and ends whole, or is marked.
- **Watch out:** a section name in a running head may be the next drug's.

### P2-T02.3 Store and load
- **Traces to:** FR-009, NFR-009, DP-006. **Depends on:** P2-T02.2; ADR-004 (decided).
- **Steps:** a migration for passages (book, edition, chapter, section, drug, PDF and printed page, date,
  licence, OCR flag, text hash); an ingest role that can write knowledge and nothing else; a loader that
  can be re-run.
- **Deliverable:** `migrations/vetai_knowledge/0002_*`, `scripts/load_corpus.py`.
- **Tests:** the app role cannot write; loading twice changes nothing; a bad row fails loudly.
- **Done when:** all kept books are loaded.

### P2-T02.4 Open the page
- **Traces to:** NFR-009, AI-002. **Depends on:** P2-T02.3.
- **Steps:** for every passage, find its words in the page it names.
- **Deliverable:** a check in `scripts/load_corpus.py`. **Tests:** a passage on the wrong page fails.
- **Done when:** 100% open, or the rest are marked not showable.

### P2-T02.5 Measure what can be shown
- **Traces to:** P1-D8. **Depends on:** P2-T02.3.
- **Steps:** match the development claims to the new passages by their quote; measure the share shown.
- **Deliverable:** a section in `evals/reports/corpus_audit.md`. **Tests:** the matcher, on synthetic rows.
- **Done when:** reported against 6%. **Watch out:** tune on development claims only; no rule of the
  verifier or of `excerpt.py` is loosened to raise it.

## P2-T03 · Embeddings

### P2-T03.1 Approval and install
- **Traces to:** OQ-2, ADR-008. **Depends on:** none. **Owner:** User.
- **Steps:** Claude lists packages, models, sizes and licences; the user approves; then install, pinned.
- **Done when:** the models run offline. **Tests:** a fixed sentence gives the same vector twice.
- **Deliverable:** pinned versions in `uv.lock` and `docs/licences.md`.

### P2-T03.2 Compare models
- **Traces to:** OQ-2. **Depends on:** P2-T03.1, P2-T02.3, P2-T04.1.
- **Steps:** three candidates from ADR-008 on the development questions; time and memory on the laptop.
- **Deliverable:** `evals/reports/embeddings.md`; the choice in ADR-008. **Tests:** metric tests exist.
- **Done when:** one model is chosen. **Watch out:** some models read at most 512 tokens.

### P2-T03.3 Embed everything
- **Traces to:** FR-009. **Depends on:** P2-T03.2.
- **Steps:** a run that can stop and resume; vectors in `vetai_knowledge`.
- **Deliverable:** `scripts/embed_corpus.py`. **Tests:** a stopped run resumes without duplicates.
- **Done when:** every passage has a vector.

## P2-T04 · Retrieval

### P2-T04.1 Question sets
- **Traces to:** E-1. **Depends on:** none.
- **Steps:** the PoC's 9 development and 31 test multi-book questions, read from `PoC/`, with a manifest
  (hashes only). The 31 are scored once, at the gate.
- **Deliverable:** manifests and `src/vetai/evaluation/`. **Tests:** the test split is refused without a gate flag.
- **Done when:** the PoC's 69% is reproduced from its saved retrieval, or the difference is explained.

### P2-T04.2 Full-text search
- **Traces to:** FR-009, ADR-003. **Depends on:** P2-T02.3.
- **Steps:** Postgres full text; exact drug names and abbreviations.
- **Deliverable:** `src/vetai/retrieval/`. **Tests:** drug names, hyphens and abbreviations are found.
- **Done when:** measured on development questions.

### P2-T04.3 Hybrid search
- **Traces to:** ADR-003. **Depends on:** P2-T04.2, P2-T03.3.
- **Steps:** join both result lists by rank (reciprocal rank fusion); a cap per book.
- **Deliverable:** `src/vetai/retrieval/`. **Tests:** same question, same order, every time.
- **Done when:** measured against full text alone.

### P2-T04.4 Species, several books, conflicts
- **Traces to:** SAF-002, FR-012. **Depends on:** P2-T04.3.
- **Steps:** prefer passages that name the asked species; one query per book; keep passages that disagree.
- **Deliverable:** `src/vetai/retrieval/`. **Tests (safety):** a passage for another species is never
  returned as if for the asked one; a planted conflict returns both sides.
- **Done when:** measured on development questions.

### P2-T04.5 Re-ranker
- **Traces to:** E-2, ADR-008. **Depends on:** P2-T04.3.
- **Steps:** compare with and without; keep it only if it helps enough for its time.
- **Deliverable:** a section in `evals/reports/retrieval.md`. **Tests:** same order every time.
- **Done when:** decided.

## P2-T05 · Ontology

### P2-T05.1 What is in the dumps
- **Traces to:** FR-005, finding F3. **Depends on:** none.
- **Steps:** stream the files; list tables, columns and row counts; explain the two VeNom counts and the
  two LOINC copies.
- **Deliverable:** `evals/reports/ontology_audit.md`. **Tests:** the reader, on a small made-up dump.
- **Done when:** the tables to load are chosen. **Watch out:** 16 GB: never load it whole.

### P2-T05.2 Load chosen tables
- **Traces to:** FR-005. **Depends on:** P2-T05.1.
- **Steps:** a migration and a streaming loader. **Deliverable:** `migrations/vetai_knowledge/`, loader.
- **Tests:** row counts equal the audit's. **Done when:** loaded with source and licence status.

### P2-T05.3 Map text to codes
- **Traces to:** FR-005. **Depends on:** P2-T05.2.
- **Steps:** exact and synonym lookup. **Deliverable:** `src/vetai/ontology/`.
- **Tests:** an unknown term is returned as unmapped, never guessed. **Done when:** tests pass.

### P2-T05.4 Knowledge graph
- **Traces to:** FR-009, ADR-004. **Depends on:** P2-T05.3, P2-T02.3.
- **Steps:** nodes and links in Postgres, every link naming its passage; a search that asks the graph first
  and falls back to passages when it finds nothing.
- **Deliverable:** a migration and `src/vetai/graph/`.
- **Tests (safety):** a link with no passage is refused by the database; an empty or failing graph falls
  back, and the fallback is recorded; the graph's own words are never shown.
- **Done when:** measured against passages alone. **Watch out:** a wrong link must not hide the right passage.

## P2-T06 · PubMed Central slice

### P2-T06.1 Scope and approval
- **Traces to:** FR-008. **Depends on:** none. **Owner:** User.
- **Steps:** Claude proposes topics, size, licence filter and retraction check; the user approves the
  outside calls. **Deliverable:** a decision in `assumptions.md`. **Tests:** none. **Done when:** recorded.

### P2-T06.2 Fetch and load
- **Traces to:** FR-008, AI-009. **Depends on:** P2-T06.1, P2-T02.3.
- **Steps:** download only commercial-use articles; record date, licence and retraction status.
- **Deliverable:** a loader. **Tests:** no date or licence, or retracted, means not loaded.
- **Done when:** searchable beside the books.

## P2-T07 · Pharmacology

### P2-T07.1 Schema and no-data rule
- **Traces to:** FR-010, ground rules §1.3. **Depends on:** none.
- **Steps:** a table of drug, species, dose, unit, route, frequency, source page and review status; a
  lookup that serves reviewed rows only.
- **Deliverable:** a migration and `src/vetai/pharmacology/`.
- **Tests (safety, first):** an unreviewed row is never served; a missing pair gives `no_data`; no species
  is an error; a dog row never answers a cat question; the database itself refuses a review with no reviewer.
- **Done when:** tests pass.

### P2-T07.2 Draft rows for a short drug list
- **Traces to:** FR-010. **Depends on:** P2-T07.1, P2-T02.2.
- **Steps:** a list the user approves; rows read from the formularies, all marked unreviewed.
- **Deliverable:** rows in the database and a review sheet, both local. **Tests:** every row opens to its page.
- **Done when:** ready for the vet.

### P2-T07.3 Vet review
- **Traces to:** E-7. **Depends on:** P2-T07.2. **Owner:** Vet.
- **Steps:** two-step review of each row. **Deliverable:** review records. **Tests:** none.
- **Done when:** every served row has a named reviewer.

## P2-T08 · Versioning

### P2-T08.1 Corpus version, rebuild and rollback
- **Traces to:** DP-004, NFR-009. **Depends on:** P2-T03.3.
- **Steps:** one version ID for passages, vectors and settings, recorded in the audit bundle; rebuild and
  roll back; backup. **Deliverable:** `src/vetai/bundle.py`, scripts.
- **Tests:** rebuilding gives the same version ID; rollback restores the old one. **Done when:** tests pass.

## P2-T09 · Phase close

### P2-T09.1 Gate run and reviews
- **Traces to:** exit test. **Depends on:** P2-T02.4, P2-T02.5, P2-T04.4, P2-T04.5, P2-T05.4, P2-T07.1, P2-T08.1.
- **Steps:** score the held-out questions once; integrated review; separate safety review.
- **Deliverable:** results in `evals/reports/`. **Tests:** `check.ps1`. **Done when:** findings are fixed.

### P2-T09.2 Exit report and handover
- **Traces to:** `ground.md` §9. **Depends on:** P2-T09.1.
- **Steps:** exit report, trackers, git commands, stop. **Deliverable:** `evals/reports/phase_2_exit.md`.
- **Tests:** `plot.py --check`. **Done when:** the user has it.

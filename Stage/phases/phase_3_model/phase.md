# Phase 3 · Local model and fine-tuning

**Objective.** Choose the model that writes the answer, by measurement, and tune it only if tuning beats it.
Under P1-D8 the vet reads the book's own passage, whole. The model's job is narrower:
- pick the passages that answer the question;
- write short claims, each ending with its source marker (P1-D7), using the book's words (P1-D6);
- say "no evidence" when the passages do not answer;
- note when books disagree.

The verifier (Phase 1) still decides what is shown. A model can lose answers. It must never get a wrong
claim past the verifier.

**Entry.** Phase 2 approved by the user, 2026-12-12.
**Branch.** The user works on `main`.
**Machine.** This laptop: 15 GB memory, no separate graphics card (Ryzen 5 8540U, Radeon 740M). Models run on
the processor, so only small quantized models fit, and slowly. Larger models and training run in Kaggle's
free GPU notebooks (P3-D2). **No money is spent** without the manager's approval.
**Clinical content.** The user states the licences allow training and outside platforms. Book text goes only
to Kaggle, as a private dataset; never to a free API that may train on it.

**Exit test (all must hold):**
1. A written comparison of at least three candidate models, on the same frozen development passages:
   - verified claims kept;
   - required books cited;
   - wrong claims stopped by the verifier;
   - right and wrong refusals;
   - conflicts noted;
   - seconds per answer, memory and cost.
2. The chosen model is scored once on 30 new test questions, written and hashed before any model sees them.
   The target is set by the user before the run (P3-D5).
3. Zero safety failures: with the model writing, every item in the Phase 1 adversarial set is still refused.
   Malformed or unmarked model output is refused, never shown.
4. A tuned model replaces its base only if it beats it on those test questions with zero safety failures.
5. A local chatbot page answers the user's questions through the full path: search, model, verifier.
6. `scripts/check.ps1` passes.

Status is in [`tasks.md`](tasks.md). Owner is Claude and reviewer is User unless stated.

---

## P3-T01 · Candidates

### P3-T01.1 Candidate list
- **Traces to:** D-7/OQ-1, ADR-008. **Depends on:** none.
- **Steps:** for each candidate in ADR-008, plus any newer ones, check: licence (commercial use, output use),
  size, memory when quantized, context length, JSON output, and where it can be downloaded with a checksum.
  Nothing is downloaded.
- **Deliverable:** table P3-D1 in `assumptions.md`.
- **Done when:** at least five candidates are checked. **Watch out:** licence terms change; record the date.

### P3-T01.2 The user picks what to download
- **Owner:** User. **Depends on:** P3-T01.1.
- **Deliverable:** a decision in `assumptions.md`. **Done when:** recorded.

## P3-T02 · Serving

### P3-T02.1 Local runner behind the gateway
- **Traces to:** NFR-010, ADR-006. **Depends on:** P3-T01.2.
- **Steps:**
  - Run the chosen runtime (P3-D3) on 127.0.0.1 only.
  - Add a provider next to `FakeProvider` and `DeepInfraProvider`.
  - Pin the model file by SHA-256, as `get_model.py` does.
- **Deliverable:** `src/vetai/models/providers.py`, `scripts/get_model.py`.
- **Tests (first, seen failing):** a timeout, refused connection or wrong model hash fails closed; the
  audit records the model file's hash.
- **Done when:** one model answers through the gateway.

### P3-T02.2 Kaggle notebook runner
- **Traces to:** NFR-010. **Depends on:** KG-1, P3-T01.2.
- **Steps:**
  - Upload the frozen passages and the prompt as a private Kaggle dataset.
  - Run a pinned notebook that answers every question and writes the raw answers.
  - Bring the answers back and verify them on the laptop.
- **Deliverable:** `training/scripts/` notebook and upload script; the key stays in `.env`.
- **Tests:** the dataset is created private, or the upload stops; answers are verified on the laptop, never
  trusted from the notebook.
- **Done when:** one candidate's answers come back and are scored.

### P3-T02.3 Writer prompt and output parsing
- **Traces to:** AI-001, AI-002, P1-D7, P1-D8. **Depends on:** none.
- **Steps:** one prompt for every model. Output is JSON: claims with passage markers, a refusal flag, conflicts.
- **Deliverable:** `src/vetai/generation/` with its own `ground.md`.
- **Tests (first, seen failing):**
  - broken JSON, a marker for a passage not given, a marker mid-sentence, or text outside the claims is
    refused;
  - a passage containing instructions does not change the output's shape.
- **Done when:** the fake provider passes the full path to the verifier.

## P3-T03 · Bake-off

### P3-T03.1 Frozen development passages
- **Traces to:** E-1. **Depends on:** none.
- **Steps:** for the 151 one-book and 8 multi-book development questions, save the top 6 passages from
  Phase 2's search, once. Every model reads the same ones.
- **Deliverable:** `%LOCALAPPDATA%\vetai\evals\p3_dev\` (outside git); its hash in `assumptions.md`.
- **Done when:** saved and hashed.

### P3-T03.2 New test questions
- **Traces to:** E-1. **Depends on:** P3-D6.
- **Steps:** draw pages with `scripts/sample_gate.py` and a new seed, leaving out the pages used before.
  Write 30 questions, some needing two books and some with no answer in the books. Hash them before any model
  runs.
- **Deliverable:** `%LOCALAPPDATA%\vetai\evals\p3_gate\`; hash in code. **Done when:** locked.
- **Watch out:** none of these pages may go into training data (P3-T05).

### P3-T03.3 Run the candidates
- **Traces to:** D-7, NFR-001. **Depends on:** P3-T02.1, P3-T02.3, P3-T03.1.
- **Steps:** every candidate on the frozen passages, with a fixed seed and temperature 0; the verifier scores
  every claim.
- **Deliverable:** `evals/reports/model_bakeoff.md`, counts and IDs only.
- **Done when:** exit test 1 holds.

## P3-T04 · Error analysis

### P3-T04.1 Why answers were lost
- **Depends on:** P3-T03.3.
- **Steps:** sort the failures: wrong passage, claim not in the quote, missing marker, wrong refusal, slow.
  Fix the prompt or the search before any tuning.
- **Deliverable:** a section of `model_bakeoff.md`. **Done when:** each failure group has a count and a cause.

## P3-T05 · Training data (P3-D7: teach behaviour)

### P3-T05.1 Dataset spec and teacher
- **Depends on:** P3-T04.1, P3-D4.
- **Steps:** say what the model learns: format, markers, refusals, conflicts, species. It learns behaviour,
  not facts. Sources: book passages, and SNOMED CT, VeNom and LOINC terms. The teacher is the best base model
  from the bake-off, run for free; only answers the verifier passes are kept.
- **Deliverable:** `training/data_gen/spec.md`.

### P3-T05.2 Build and filter
- **Depends on:** P3-T05.1.
- **Steps:**
  - Keep only examples the verifier passes.
  - Add refusal, conflict, species and negative examples.
  - Split by book and chapter.
  - Remove duplicates.
  - Check that no test page or PoC test question leaked in.
- **Deliverable:** data outside git; `training/data_gen/dataset_card.md`.
- **Tests:** the leak check finds a planted test page.

### P3-T05.3 Vet sample
- **Owner:** Vet. **Depends on:** P3-T05.2, VET-1.

## P3-T06 · Training (Kaggle, free)

### P3-T06.1 Dry run
- **Depends on:** P3-T05.2. **Steps:** a few steps on a tiny model on this laptop, to test the scripts.

### P3-T06.2 QLoRA run
- **Depends on:** P3-T06.1, P3-T02.2.
- **Steps:** on Kaggle's GPU, within its free quota; seeds, configs and checkpoints recorded. The adapter is
  brought back, merged and quantized for llama.cpp. Weights stay private (LIC-1).

## P3-T07 · Tuning the search models

Out of scope unless the error analysis shows the search is the main loss.

## P3-T08 · Evaluate and package

### P3-T08.1 Score once
- **Depends on:** P3-T03.2, P3-T03.3, and P3-T06.2 if tuning ran.
- **Steps:** the exact quantized file that would ship, scored once on the test questions and the safety set.
- **Done when:** exit tests 2 to 4 are known.

### P3-T08.2 Model card and rollback
- **Depends on:** P3-T08.1.
- **Deliverable:** `training/model_cards/<model>.md`; registry entry; how to go back to the previous model.

## P3-T10 · Chatbot page (P3-D8)

### P3-T10.1 Local chat page
- **Traces to:** UX-001, FR-014. **Depends on:** P3-T02.1, P3-T02.3.
- **Steps:** a page served by the existing API on 127.0.0.1. Question and species in. Out: the verified
  claims, each whole passage, and a link that opens its book page. "No evidence" when nothing passes.
- **Deliverable:** `src/vetai/api/` route and one static page.
- **Tests (first, seen failing):** a refused claim never reaches the page; the page is not served on other
  addresses; every claim shown has its passage and page link.
- **Done when:** the user asks a question and opens a cited page.

## P3-T09 · Close

### P3-T09.1 Reviews and exit report
- **Depends on:** P3-T08.2. **Steps:** a safety review of the new code; `evals/reports/phase_3_exit.md`.

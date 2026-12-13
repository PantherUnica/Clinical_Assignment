# VetAI progress report: Phase 0 to Phase 3

**Date:** 2026-12-13. Facts come from the phase exit reports and trackers in `Stage/`. Counts only; no book text.

---

## Part A: summary

### What VetAI is

VetAI is a decision-support tool for qualified veterinarians. A vet asks a clinical question about one animal and
gets an answer that:

- fits the animal's species;
- cites the book page behind every claim.

It does not replace the vet. Every claim is checked word for word against its source before it is shown. A
claim that cannot be checked is removed.

### What is done

| Phase | Status | What it delivered |
|---|---|---|
| 0. Foundation | Done | The whole system starts with one command. Every step is written to an audit log that cannot be changed unnoticed, and any answer can be rebuilt from it later |
| 1. Trust core | Done | The claim checker (verifier). It rejected all 75 deliberately wrong test claims and accepted all 23 good ones. If it fails, no answer is given |
| 2. Knowledge | Done (approved 2026-12-12) | 18 veterinary books split into 113,133 passages, each linked to its page. The SNOMED CT, VeNom and LOINC medical code lists are loaded. On 30 new questions, search finds the right books for 29 (97%; the target was 95%) |
| 3. Model | In progress | Choosing and training the small AI model that writes the answers. It runs on Kaggle's free GPUs, so it costs nothing |

### Phase 3 so far

- **Two open models compared.** Qwen3.5 4B and Gemma 4 E4B answered 159 practice questions.
  - Gemma did better: 70% of its claims passed the verifier, against 57% for Qwen. It answered 44 questions
    from the right book, against Qwen's 31.
  - Gemma goes forward. Qwen is dropped.
- **Why answers were lost:**
  - About a third of the replies were in the wrong format: the models left out one required field.
  - Many claims shortened the book's sentence and so dropped "not", a route or a frequency. The verifier
    rightly rejected those.
  - A new prompt (v3) fixed the format: unreadable replies fell from 52 to 3, and Gemma now verifies 210
    claims, against 128 before. It still shortens some quotes.
- **New finding: questions about one animal are the weak spot.** On questions naming "dog" or "cat", only 21%
  were answered from the right book. Many book passages never name the animal, so the checker rightly
  refuses to apply them to a dog or a cat. Training alone cannot fix this. Three options are in
  `model_bakeoff.md`; the user is to choose.
- **The 30 final test questions are written and locked** by hash: 10 needing two books, 10 needing one, and
  10 with no answer in the books (mostly drugs newer than the books). No model has seen them.
- **The training data plan is written** (`training/data_gen/spec.md`).
- **A local chat page is built.** The vet types a question and picks the species. The page shows only checked
  claims, each with its book and page. Each answer takes a few minutes, because the model runs on Kaggle.
  It has not yet been tried end to end with a real question.
- **The test target is agreed for the final test on 30 new questions:**
  - at least 70% of claims verified;
  - at least 90% of questions with no answer correctly refused;
  - zero wrong doses or species shown.

### What is left

1. **Phase 3:**
   - Choose how to handle passages that never name the animal (three options in `model_bakeoff.md`).
   - Build the training examples, keeping only ones the verifier passes.
   - Train Gemma on Kaggle.
   - Test once on the 30 locked questions.
   - Keep the trained model only if it beats the untrained one with zero safety failures.
2. **Phase 4:** the full clinical flow (a cat with kidney disease), and 10 safety scenarios.
3. **Phase 5:** login, and SOAP notes saved only after the vet reviews them, on made-up patients.
4. **Phase 6:** meet the agreed quality targets, with zero critical errors.
5. **Phase 7:** a pilot with real vets.

### What we need from people

| Need | Why | Needed by |
|---|---|---|
| A veterinarian, ideally two (VET-1) | No vet has checked any answer, test question or training example yet. Our numbers are measured by the system, not judged by a vet | Now: Phase 3 training data |
| Licences for the books and code lists (LIC-1) | The book copies are for testing only. Nothing can go live without licences | Phase 7 |
| Quality targets (THR-1), legal and hosting scope (REG-1), login method (AUTH-1) | They decide Phases 5 to 7 | Phase 5 |

Money: nothing has been spent. All model work runs on Kaggle's free tier.

---

## Part B: technical appendix

### Architecture

```mermaid
flowchart TD
    Vet["Vet: species + question"] --> API["VetAI API (laptop, 127.0.0.1)"]
    API --> Search["Hybrid search: keywords + meaning + medical codes, filtered by species"]
    Search --> DB[("Postgres + pgvector: 113,133 passages, SNOMED CT, VeNom, LOINC, drug table")]
    Search --> Model["Writer model: Gemma 4 E4B on Kaggle (private notebook)"]
    Model --> Verifier["Deterministic verifier: quote must match the passage; dose needs a confirmed species"]
    Verifier -->|passes| Answer["Answer: whole book passage + book + page"]
    Verifier -->|fails| Removed["Removed"]
    API -.-> Audit[("Hash-chained audit log")]
```

### Phase results

| Phase | Exit test | Result |
|---|---|---|
| P0 | One command starts the stack; checks pass; a query is rebuilt from the audit log | Met (186 tests at the time). A query was rebuilt from 6 audit events with the chain intact |
| P1 | Every adversarial claim rejected; same verdicts on repeat; error rates reported | Met: 75 of 75 wrong claims rejected, 23 of 23 good ones accepted. On held-out data the verifier refuses about 40% of good claims, so it is careful rather than generous |
| P2 | At least 95% of required books found on 30 new questions; every passage opens to its page; no drug row served without a vet's review | Met: 97% (29 of 30), and 74% of facts found on the right page. All 113,133 passages checked against their pages. There are no drug rows yet, so every drug lookup says "no data" |
| P3 | A written comparison; the tuned model ships only if it beats its base with zero safety failures | In progress |

### Model comparison: 159 dev questions, Kaggle T4

Every model gets the same frozen passages, with greedy decoding.

| | Qwen3.5 4B, prompt v2 | Gemma 4 E4B, prompt v2 | Gemma, v2 re-scored with species | Gemma 4 E4B, prompt v3 |
| --- | ---: | ---: | ---: | ---: |
| Questions answered from a required book | 31 | 44 | 42 | 52 |
| Claims verified | 119 of 209 (57%) | 161 of 230 (70%) | 128 of 230 (56%) | 210 of 368 (57%) |
| Said "no answer" | 43 | 0 | 0 | 7 |
| Unreadable replies | 52 | 52 | 52 | 3 |
| Seconds per question | 21.3 | 24.8 | 24.8 | 34.6 |

v3 is compared with v2 re-scored with each question's species, because v3 was given the species. On the 81
questions that name one animal, v3 answered 17 from a required book and verified 66 of 172 claims (38%). The
full error analysis and the three options are in `model_bakeoff.md`.

### Quality and safety practice

- **Tests:**
  - 775 automated tests in all: unit, safety, and integration on a real database.
  - Safety tests are written first and seen failing.
  - Format, lint and strict type checks run on every change.
- **Fails closed.** If the verifier, the audit log or the model fails, the answer is "blocked", never a guess.
- **Independent safety reviews** were run at the end of Phases 1 and 2. Every finding was fixed or recorded.
- **Data rules:**
  - Book text stays on the laptop and in private Kaggle datasets.
  - Nothing is sent to services that may train on it.
  - Secrets are never copied into files.

### Risks and open items

- **No vet review yet (VET-1).** This is the largest gap. All "good claim" labels come from the system, not from
  a vet.
- **Training could teach wrong habits.** Mitigations:
  - training examples are only answers the verifier passes;
  - the 30 test questions are locked by hash before any model sees them;
  - the trained model is kept only if it beats the base model.
- **Carried from the Phase 2 safety review:**
  - showing one passage per book could drop a warning that sits next to a dose;
  - some species words are not recognised yet (for example "pups" or "alpaca");
  - a check on reloading chapters.
- **Kaggle is slow for chat.** Each answer takes minutes. Faster chat would need the model on the laptop or a
  paid host.
- **Licences (LIC-1).** The current book copies cannot be used in production.

# VetAI: Veterinary Clinical Intelligence Platform

VetAI is a tool for **qualified veterinarians**. A vet asks a clinical question about one animal and gets
an answer that:

- fits that animal's species,
- cites the source of every claim, which the vet can open,
- can be turned into a SOAP note that the vet checks before saving.

It is not a general chatbot and does not replace the vet. It finds real evidence first, checks every
claim against it, and the vet always makes the final decision.

The product rules are in [`PRD_Documents/MASTER_PRD.md`](./PRD_Documents/MASTER_PRD.md). That file is the
source of truth.

---

## How it works

```mermaid
flowchart TD
    Vet["Vet asks a question<br/>(species + clinical question)"] --> API["VetAI API<br/>(runs on the laptop)"]

    API --> Search["Search<br/>keyword + meaning search, filtered by species"]

    subgraph Knowledge["Knowledge (Postgres database)"]
        Books["18 veterinary books<br/>113,133 passages, each linked to its page"]
        Codes["Medical code lists<br/>SNOMED CT, VeNom, LOINC"]
        Drugs["Drug table<br/>used only after a vet has reviewed it"]
    end

    Search --> Books
    Search --> Codes
    Search --> Drugs

    Search --> Writer["Writer model<br/>(small open model, being chosen now)"]
    Writer --> Verifier["Verifier<br/>every claim must quote its passage word for word<br/>no dose without a confirmed species"]
    Verifier -->|claim passes| Answer["Answer for the vet<br/>every claim cited and openable"]
    Verifier -->|claim fails| Removed["Claim removed"]

    API -.-> Audit["Audit log<br/>any answer can be rebuilt later"]
    Verifier -.-> Audit
```

**In short:**

1. The vet asks a question.
2. Search finds passages from the books for that species.
3. A small model writes claims from those passages.
4. The verifier keeps only the claims that quote their passage exactly. Everything else is removed.
5. Every step is written to an audit log.

### How the model is trained (current work)

```mermaid
flowchart LR
    Laptop["Laptop<br/>builds questions and passages"] -->|private upload| Kaggle["Kaggle (free GPU)<br/>runs and trains the model"]
    Kaggle -->|answers| Check["Laptop verifier<br/>scores every answer"]
    Check --> Decide{"Is the trained model<br/>better than the base model?"}
    Decide -->|yes, with zero safety failures| Use["Use the trained model"]
    Decide -->|no| Keep["Keep the base model"]
```

The laptop does only light work. The heavy work runs on Kaggle's free GPUs, so it costs nothing and does
not slow the laptop.

---

## What we are doing right now (Phase 3)

We are choosing and training the model that writes the answers.

1. **Compare models.** Two small open models answer 159 practice questions on Kaggle:
   - **Qwen3.5 4B: done.** 119 of its 209 claims passed the verifier. 52 replies were in the wrong format.
   - **Gemma 4 E4B: running now.**
2. **Find where answers fail.** Examples: wrong passage, words not in the quote, wrong format.
3. **Build training examples** from the books and the medical code lists. Keep only the ones the
   verifier passes.
4. **Train the better model on Kaggle.** It learns behaviour: quote exactly, cite, and say "no answer"
   when the passages do not have one. It does not learn new medical facts.
5. **Test once on 30 new questions.** The trained model is used only if it beats the base model with
   zero safety failures.
6. **Build a simple local chat page** for trying the system.

---

## Progress by phase

Each phase must pass its exit test and be approved before the next one starts.

| Phase | Name | Status | What it does |
| --- | --- | --- | --- |
| P0 | Foundation | Done | Starts everything with one command. Records every step in an audit log that cannot be changed unnoticed. Runs all checks with one script |
| P1 | Trust core | Done | Built the verifier. It rejected all 75 wrong test claims and accepted all 23 good ones |
| P2 | Knowledge | Done | Loaded 18 books (113,133 passages) and the medical code lists. Search finds the right books for 97% of 30 new questions |
| P3 | Model and training | In progress | Choose a small model, train it on Kaggle for free, keep it only if it is better |
| P4 | Clinical intelligence | Planned | Full flow for a cat with kidney disease. Pass 10 safety scenarios |
| P5 | Product | Planned | Login, and SOAP notes saved after the vet reviews them, on made-up patients |
| P6 | Validation | Planned | Meet the agreed quality targets, with zero critical errors |
| P7 | Pilot | Planned | A real pilot with no critical safety incident |

**Numbers today:**

- 763 automated tests pass.
- The search was tested on 30 new questions. It found the right books for 29 of them (97%).

**Waiting on people:**

- A vet to write and review test cases (VET-1).
- Licences for the books and code lists before going live (LIC-1).
- Decisions on quality targets, legal scope and login method.

The full list is in [`Stage/tasks.md`](./Stage/tasks.md). To see live status, run
`python Stage/plot.py`.

---

## Folders

| Folder | What it is |
| --- | --- |
| [`Stage/`](./Stage/) | The product, built phase by phase. Start with [`Stage/CLAUDE.md`](./Stage/CLAUDE.md) |
| [`PRD_Documents/`](./PRD_Documents/) | Product and technical specifications |
| [`PoC/`](./PoC/) | The finished proof of concept. It is frozen and used as the baseline |
| [`Work_Allocation_Ref/`](./Work_Allocation_Ref/) | Work method and phase plan |
| [`Data_Sources/`](./Data_Sources/) | Possible data sources and licence notes |
| [`output/`](./output/) | Diagrams drawn from the specifications |

Rules for working in this repository are in [`ground_rules.md`](./ground_rules.md) and
[`CLAUDE.md`](./CLAUDE.md).

---

## Specification documents

Read [`MASTER_PRD.md`](./PRD_Documents/MASTER_PRD.md) first. The others add detail to it.

| Document | What it covers |
| --- | --- |
| [`MASTER_PRD.md`](./PRD_Documents/MASTER_PRD.md) | The product: goals, requirements, phases, safety rules. **Source of truth** |
| [`PRD.md`](./PRD_Documents/PRD.md) | Users, use cases and detailed requirements |
| [`ARCHITECTURE_SPEC.md`](./PRD_Documents/ARCHITECTURE_SPEC.md) | System design and how parts connect |
| [`PRODUCT_FLOW_SPEC.md`](./PRD_Documents/PRODUCT_FLOW_SPEC.md) | Step-by-step user and system flows |
| [`VALIDATION_AND_BASELINE.md`](./PRD_Documents/VALIDATION_AND_BASELINE.md) | Cross-check of the documents and the agreed baseline |
| [`ENGINEERING_SPEC.md`](./PRD_Documents/ENGINEERING_SPEC.md) | Components, data, search and failure handling |
| [`AI_ML_VALIDATION_SPEC.md`](./PRD_Documents/AI_ML_VALIDATION_SPEC.md) | How the AI is tested, including safety scenarios |
| [`SECURITY_SAFETY_SPEC.md`](./PRD_Documents/SECURITY_SAFETY_SPEC.md) | Security, privacy and clinical safety |
| [`BACKLOG_EXECUTION_PLAN.md`](./PRD_Documents/BACKLOG_EXECUTION_PLAN.md) | Work items and their order |
| [`TESTING_QA_STRATEGY.md`](./PRD_Documents/TESTING_QA_STRATEGY.md) | Testing levels and release checks |
| [`PRODUCTION_OPS_PLAN.md`](./PRD_Documents/PRODUCTION_OPS_PLAN.md) | Running, monitoring and improving the live system |
| [`ARCHITECTURE.md`](./PRD_Documents/ARCHITECTURE.md) | Full target architecture diagrams (Mermaid) |
| [`DIAGRAMS_EXPLAINED.md`](./PRD_Documents/DIAGRAMS_EXPLAINED.md) | Plain-English guide to those diagrams |

---

## Safety rules the product always follows

- **Evidence first.** The model writes only from passages that were found. It is not the source of facts.
- **Check before showing.** If a claim cannot be checked against its source, it is removed.
- **Species matters.** No drug dose is shown without a confirmed species. If there is no data for a
  species, the answer says so. It never uses another species' data instead.
- **The vet decides.** Nothing is saved to a clinical record without the vet's review.

---

## Redrawing the specification diagrams

```bash
npx -y @mermaid-js/mermaid-cli -i PRD_Documents/ARCHITECTURE.md -o output/out.md
```

# VetAI: full report, from the start to Phase 3

**Date:** 2026-12-14. Written in simple words. Numbers come from the trackers, reports and files in this
repository. Tests were not run again for this report.

## Contents

1. What we are making
2. The journey so far
3. How one question gets answered
4. What we built, phase by phase
5. How we work (the process)
6. Where everything is stored
7. Tools and models
8. Safety rules
9. Test results
10. Problems, risks and what is missing
11. What is next
12. Words explained

---

## 1. What we are making

VetAI helps a qualified vet. The vet asks a clinical question about one animal. The tool answers from
veterinary books and shows the book and page for every answer.

Three promises:

- It only shows what it can prove from a source.
- The vet makes the decision, not the tool.
- When it cannot prove something, it says so.

## 2. The journey so far

| When (2026) | What happened |
|---|---|
| September | Product documents and architecture diagrams written |
| October to November | Proof of concept (PoC) built and tested |
| 28 November | PoC and documents reviewed; 10 findings recorded |
| 29 November | Phase 0 built |
| 9 to 11 December | Phase 1 built and approved |
| 11 to 12 December | Phase 2 built and approved |
| 12 December to now | Phase 3 in progress |

### The PoC (the first trial)

The PoC is in `PoC/`. It is frozen: we read it and copy from it, but never change it.

- It started with 2 books and grew to 17.
- It used OpenAI models in the cloud, a ChromaDB search store and a Streamlit screen.
- It answered 99 of 100 formulary questions and 96 of 100 consult-book questions **with a citation**. That
  does not mean the answers were correct.

Our review found that its checker could pass a dog's dose for a cat, and a sentence with "not" removed. One
accepted claim said **1 g/kg** where the book says **1 µg/kg**, a million times more. That is why we started
again in `Stage/`, and built the checker first.

## 3. How one question gets answered

```mermaid
flowchart TD
    V["Vet: question and animal"] --> API["Web service on the laptop"]
    API --> S["Search the books"]
    S --> M["Model on Kaggle drafts claims, each with a quote"]
    M --> C{"Checker: does the book support it?"}
    C -- yes --> A["Show the whole book passage, book and page"]
    C -- no --> N["Show nothing for that claim"]
    API -.-> L[("Audit log")]
```

1. **Search** finds up to 6 passages.
2. **The model** reads them and drafts short claims. It is not trusted as a source of facts.
3. **The checker** (verifier) tests each claim against its passage: exact quote, numbers, units, animal,
   route, how often, "not".
4. **The vet sees the book's own words**, never the model's wording for a dose, animal or warning.
5. **If anything breaks** (checker, log or model), the answer is "blocked".

**Important:** this full path works on the local chat page (`/chat`). The main query address
(`/api/v1/clinical/query`) is not joined to search yet and still answers "no evidence".

## 4. What we built, phase by phase

### Phase 0: Foundation (done, 29 of 29 tasks)

| What we made | What it does |
|---|---|
| Rules and trackers | Written rules, task lists, and `plot.py` to show progress |
| Decision records (9) | Why we chose each tool. All are still "proposed" or "open", not formally accepted |
| Requirement map | 90 product requirements, each linked to a phase |
| Database | Four separate databases: knowledge, patient, agent state, audit |
| Audit log | Records every step. Entries are chained, so tampering shows |
| Web service | Health check and query address, on this laptop only |
| Backup and checks | Backup and restore scripts, and one command that runs every check |

A separate safety review raised 12 points. 11 were fixed. One waits for your decision (locking the versions
of the GitHub automation steps).

### Phase 1: Trust core (done, 25 of 27)

| What we made | What it does |
|---|---|
| Checker (verifier), now version 2.4.0 | Rejects claims the book does not support |
| Text reading | Understands units, doses, routes, animals and "not" |
| 98 trap cases | 75 wrong claims and 23 good ones, to test the checker |
| Scoring tools | Measure how often the checker is wrong |

Independent reviews found the answer unsafe three times. Cutting sentences out of the book kept creating
misleading text. So the rule became: **show the whole passage, or nothing.**

Not done: a second meaning-checking model, and a vet's review.

### Phase 2: Knowledge (done, 23 of 28)

| What we made | Result |
|---|---|
| Book list with fingerprints | 18 files: 1 duplicate and 1 vaccination schedule left out, 16 loaded |
| Passages | 113,133, each linked to its page; 44,804 may be shown |
| Medical codes | 510,470 terms from SNOMED CT, VeNom and LOINC |
| Graph | 363,133 links between terms and passages |
| Search | By words, by meaning and by graph, combined, filtered by animal |
| Drug dose table | Built, but **empty**. Only vet-reviewed rows may ever be shown |

Muller and Kirk is loaded, but its doses are never shown, because every page was scanned. The dictionary is
kept out of search results.

The first search test scored 56% and failed. After improvements, a new test of 30 questions scored 97%.

Not done: comparing other search models, PubMed Central articles (2 tasks), drug rows and their vet review.

### Phase 3: The model (in progress, 1 of 18 verified)

| Work | State |
|---|---|
| Model list; you chose Qwen3.5 4B and Gemma 4 E4B | List in review, choice verified |
| Kaggle runner, instructions to the model, 159 practice questions | In review |
| Comparison: **Gemma chosen** | In review |
| Reasons answers were lost, and fixes | In review |
| 30 locked test questions | In review |
| Training plan (`Stage/training/data_gen/spec.md`) | In review |
| Local chat page | In progress |
| Build training data, train, final test, model description, close | Not started |
| Vet sample of training data | Blocked: no vet |

**What the training will teach:** how to behave (copy quotes whole, name the animal, refuse when there is no
answer). It will not teach facts. The aim is about 2,000 examples.

## 5. How we work (the process)

### For each phase

1. Plan the phase as task cards.
2. Build task by task.
3. For safety code, write the test first and see it fail.
4. Run all checks.
5. Get a separate safety review.
6. Write an exit report.
7. **Stop.** You approve before the next phase starts.

### For each task

`TODO` → `IN_PROGRESS` → `IN_REVIEW` → `VERIFIED` (or `CHANGES_REQUESTED`, or `BLOCKED`).

A task is finished only with proof, such as a passing test or a file. An agent saying "done" is not proof.

### Who does what

| Who | Job |
|---|---|
| You | Decide, review, run git |
| Claude | Plan, build, test, document. Never commits or pushes. Asks before installs, spending or outside calls |
| Vet | Review answers and drug data (**nobody yet**) |

### The check command

`Stage\scripts\check.ps1` checks, in order: no secrets or books in the code folder, trackers, requirement
map, formatting, code style, types, then all tests.

### Rules, from top to bottom

`ground_rules.md` → `Stage/ground.md` → phase `ground.md` → folder `ground.md`. A lower rule may be
stricter, never looser.

## 6. Where everything is stored

### A. In the project folder (inside OneDrive)

`C:\Users\Aditya\OneDrive\Desktop\VetAI_Phase2`

| Folder or file | What is in it | In git? |
|---|---|---|
| `PRD_Documents/` | Product documents; `MASTER_PRD.md` is the main one | Yes |
| `PoC/` (about 5.3 GB) | The first trial and its books | Code and results yes, book PDFs no |
| `Stage/` | The product being built | Yes |
| `Work_Allocation_Ref/` | Work method and phase plan | Partly (not checked file by file) |
| `Data_Sources/` | Lists of possible data sources | Not checked |
| `SQL_Dump/` (about 16 GB) | Medical code database dumps | No |
| `output/` | Rendered diagrams | Not checked |
| `.env` (top folder) | Your Kaggle key | No (ignored), **but OneDrive syncs it** |

Inside `Stage/`:

| Folder | What is in it |
|---|---|
| `src/vetai/verify`, `text` | The checker and text reading |
| `src/vetai/knowledge`, `ontology`, `graph`, `retrieval` | Books, medical codes, graph, search |
| `src/vetai/generation`, `models`, `kaggle.py`, `chat.py` | Model instructions, model access, Kaggle, chat |
| `src/vetai/api`, `pipeline.py` | Web service and answer path |
| `src/vetai/audit`, `db`, `contracts`, `pharmacology`, `evaluation` | Log, database, data shapes, drug table, scoring |
| `tests/` (`unit`, `safety`, `integration`) | Automatic tests |
| `scripts/` | Commands for loading, scoring, backup and checks |
| `migrations/` | Database structure |
| `phases/` | Task cards, status and notes for each phase |
| `docs/` | Plan, decisions, risks, licences, requirement map |
| `evals/` | Trap cases, dataset fingerprints, reports |
| `training/` | Training plan and Kaggle notebook |
| `corpus/` | Book list and knowledge version |

### B. On this laptop, outside OneDrive

`%LOCALAPPDATA%\vetai\` (that is `C:\Users\Aditya\AppData\Local\vetai\`)

| Folder | What is in it | Size |
|---|---|---:|
| `.env` | Database passwords. Never open or share it | small |
| `corpus/pages/` | Text read from the books | 319 MB |
| `models/` | The search model (bge-base) | 417 MB |
| `backups/` | 3 database backups, all from 11 December | 711 MB |
| `evals/` | Test questions and practice passages | 2.9 MB |
| `kaggle/` | Files sent to and received from Kaggle | 4.5 MB |
| `reports/` | `poc_practice_gemma.md`, the 200 practice answers | small |
| `venv/`, `cache/` | Python packages and caches | 353 MB |

### C. In the database

PostgreSQL with pgvector, running in Docker (container `vetai-db`, storage volume `vetai_vetai_pgdata`,
address `127.0.0.1:55432`, this laptop only).

| Database | What it holds |
|---|---|
| `vetai_knowledge` | Books, passages, search vectors, medical codes, graph, drug table |
| `vetai_audit` | The log of every question and answer |
| `vetai_patient` | Patient case details (structure only so far) |
| `vetai_agent_state` | Working state for later phases (structure only so far) |

### D. Online

| Place | What is there |
|---|---|
| GitHub (`origin`) | The code and documents. You commit and push |
| Kaggle (private) | Questions with book passages, and notebooks that run the model |

## 7. Tools and models

| Job | Tool |
|---|---|
| Language | Python 3.12 |
| Web service | FastAPI |
| Database | PostgreSQL 16 + pgvector, in Docker |
| Reading PDFs | PyMuPDF (development only; its licence needs a legal check) |
| Search by meaning | bge-base, runs on the laptop |
| Answer model | Gemma 4 E4B (free, open), runs on Kaggle's free GPU |
| Quality | pytest (tests), ruff (style), mypy (types) |

**Money spent on Stage: none** (as recorded in the 13 December progress report).

## 8. Safety rules (never relaxed)

1. Find and check evidence before writing.
2. The vet decides.
3. No dose without a confirmed animal. No borrowing a dose from another animal.
4. If the checker or log fails, give no answer.
5. No patient record is saved without vet review.
6. Show doubt and disagreement honestly.
7. Never loosen a test just to make it pass.

Once, in Phase 1, a safety test list was deleted to make tests pass. It was found, restored and recorded.

## 9. Test results

| Test | Result |
|---|---|
| Trap claims (Phase 1) | 75 of 75 wrong rejected, 23 of 23 good accepted |
| Good claims the checker refuses, unseen data (older version) | 40.5% |
| Right book found, 30 new questions | 97% (29 of 30) |
| Right page found | 74% of facts |
| Model comparison, claims passing the first check | Gemma 70%, Qwen 57% |
| Unreadable model replies after the new instructions | 52 down to 3 |
| Practice: something shown from the right book | **21 of 159** |
| PoC's 200 questions: something shown (not graded) | 66 of 200 |
| Chat page, one real question | About 25 minutes, "no evidence" (before checker 2.4.0) |
| Automated tests, latest recorded | 791 passing |

The Phase 3 targets: at least 70% of claims verified, at least 90% of unanswerable questions refused, and no
wrong dose or animal shown.

## 10. Problems, risks and what is missing

**Biggest**

- **No vet has checked anything.** Answers, test questions and results are all unreviewed by a vet.
- **Books are not licensed.** Some look like unlicensed copies. Nothing can go to real users.
- **Few answers get through.** 21 of 159. Our report says the target is unlikely without training.
- **Book text is in git and already pushed:** `PoC/eval/multibook/frozen_contexts.jsonl` holds full book
  passages. Other PoC result files hold short claims from the books. You need to decide what to do.

**Practical**

- The backups are from 11 December, older than the last Phase 2 changes. Take a new one.
- The Kaggle key and about 21 GB of books and dumps sit in OneDrive.
- The automatic checks on GitHub had not run when last recorded.
- Chat answers are slow because Kaggle loads the model each time.
- The phase plan asked for 3 models to be compared; 2 were.
- `Stage/notes.md` is out of date, and a "run the model on the laptop" task is still listed although you
  chose Kaggle only.
- Two files have changes not yet committed: `Stage/evals/reports/status_short.md` and
  `Stage/phases/phase_3_model/notes.md`.
- Open items from the last review: a warning can be lost when only one passage per book is shown; some animal
  words (such as "pups") are not recognised.

## 11. What is next

**Finish Phase 3**

1. Read some of the 200 practice answers and agree what "good" means.
2. Build the training examples.
3. Dry run, then train Gemma on Kaggle.
4. Test once on the 30 locked questions.
5. Keep the trained model only if it is better and has no safety failure.
6. Write the model description and exit report.

**Later phases** (planned only in outline)

| Phase | Aim |
|---|---|
| 4 | Full clinical flow, for example a cat with kidney disease; 10 safety scenarios |
| 5 | Login, patients, web screen, vet-reviewed SOAP notes |
| 6 | Testing with agreed quality targets and vet sign-off |
| 7 | Pilot with real vets, then launch |

## 12. Words explained

| Word | Meaning |
|---|---|
| Claim | One short statement taken from a passage |
| Verifier | The code that checks a claim against the book |
| Passage | A small piece of a book page |
| Audit log | A record of what happened, which shows if it is changed |
| Kaggle | A website that lends free computers with graphics cards |
| Training (fine-tuning) | Teaching a model from examples |
| SOAP note | The standard clinical record: Subjective, Objective, Assessment, Plan |

# Risk register

What could go wrong, how likely it is, how bad it would be, and what we do about it.

- This register merges the PRD risks (PRD §20, `R-1` to `R-10`) with the security and safety risks
  (Security spec §7, `RS-1` to `RS-12`), with duplicates removed. It also folds in the execution risks
  from Backlog §9 and Milestones §8. The `Source` column keeps every original ID, so each one can be traced.
  When two source risks describe the same problem, they share one row, named after the first ID.
- Rows `STG-R01` onwards are project risks found while planning Stage. They come from findings F1 to F10
  and assumptions in [`../assumptions.md`](../assumptions.md), and from the blockers in [`../tasks.md`](../tasks.md).
- Every risk is `OPEN`. Where the Security spec says "mitigated by design", the control is planned, not
  built. A risk is closed only when its control exists and a test proves it works.
- The `Status` column is the state of the risk. Task status lives only in the phase `tasks.md` files.

**Scales**

- **Likelihood** (Low, Med, High): judged for the project as it is now: one laptop, no vet, books not licensed.
- **Impact**: Low = small inconvenience. Med = delay or lower quality. High = blocks a phase or release,
  causes major rework, or creates legal or privacy exposure. **Critical = wrong clinical information could
  reach a vet and harm an animal.**
- **Owner**: `Claude` builds the control. `User` decides or provides something. `UNASSIGNED` means it needs a
  person who has not been named yet (vet, legal, regulatory).
- **Phase**: the phase (P0 to P7) where the main control is built.
- The Security spec's type "Governance" is filed here as Security (audit) or Legal (licences, regulation).

## Register

| ID | Source | Risk | Type | Likelihood | Impact | Mitigation | Owner | Phase | Status |
|---|---|---|---|---|---|---|---|---|---|
| R-1 | PRD R-1; Sec RS-1 | A made-up or wrongly cited claim reaches a vet | Clinical | Med | Critical | The model writes only over retrieved, verified evidence. Every claim passes the verification gate (rebuilt in P1, see STG-R01). Citation faithfulness is a release gate. Vets score cases in P6 | Claude | P1, P6 | OPEN |
| R-2 | PRD R-2; Sec RS-2; Backlog §9 | A dose is given for the wrong species, or a dose is given where no data exists | Clinical | Med | Critical | Species carried end to end. Contracts reject a dose claim with no species (P0-T05.3). Explicit `no_data`, never an estimated or borrowed dose. Species other than dogs and cats return `out_of_scope` (A-1). Zero-tolerance safety tests | Claude | P0–P4 | OPEN |
| R-3 | PRD R-3; Sec RS-10 | Vets trust answers too much and stop checking (automation bias), especially early-career vets | Clinical | Med | High | "The vet decides" wording. Uncertainty and conflicts always shown. No record saved without vet review. Usability check with vets in P6 | Claude | P5–P6 | OPEN |
| R-4 | PRD R-4; Milestones §8 | Answers are too slow to use during a consultation | Delivery | High | Med | Measure on this laptop first, then on the GPU machine. Parallel retrieval. Progress stages shown in the UI. Latency target set under THR-1 from measured baselines. Load tests in P6 | Claude | P4–P6 | OPEN |
| R-5 | PRD R-5; Sec RS-8 | Old or conflicting evidence is shown as current, or answers drift as sources change | Clinical | High | High | Every source carries its edition and date. Conflicts retrieved and shown with both sides cited (the PoC surfaced 0 of 4, F5). Corpus versioned and re-evaluated on every change. Retraction check for PubMed Central | Claude | P2–P4 | OPEN |
| R-6 | PRD R-6 | The sources do not cover the question, but the answer still sounds confident | Clinical | Med | High | `no_evidence` response type. Weak evidence labelled as weak. The model is never treated as a source of facts. Out-of-scope tests | Claude | P1–P4 | OPEN |
| R-7 | PRD R-7; Backlog §9; Milestones §8 | The verifier is too strict (useful claims dropped) or too loose, so the faithfulness release bar is never met | Clinical | Med | High | Thresholds set on the development set only and never loosened to make a case pass. False accept and false reject rates measured (P1-T08). Repeat runs must give identical verdicts. Held-out set frozen | Claude | P1 | OPEN |
| R-8 | PRD R-8; Backlog §9; Milestones §8 | Open technical decisions (model, database, routing, pharmacology source) slip or have no owner, causing stalls and rework | Delivery | Med | High | Decision records and `open_decisions.md`, each with an owner. Code sits behind interfaces so parts can be swapped. Each decision is made before the phase that depends on it | User | P0 | OPEN |
| R-9 | PRD R-9; Sec RS-11; Sec RS-9 (regulatory part); Milestones §8 | Regulatory scope, data retention and hosting location are not decided, blocking pilot and production | Legal | Med | High | Blocker REG-1. Synthetic data only until it is resolved. Retention and deletion hook built in P5. Decision needed before P5 | UNASSIGNED | P5–P7 | OPEN |
| R-10 | PRD R-10; Sec RS-9 (licence part); Milestones §8 | Sources are used outside their licence terms (terminologies, PubMed Central, pharmacology source) | Legal | High | High | Licence register in [`licences.md`](licences.md). Licence and date stored with every ingested source. PubMed Central filtered to commercial-use licences at ingestion. Nothing marked cleared without proof. Books are covered by STG-R03 | UNASSIGNED | P2, P7 | OPEN |
| RS-3 | Sec RS-3 | The verifier, safety layer or audit log fails and an unchecked answer goes out (fail open) | Clinical | Low | Critical | Fail-closed rule: no answer if any of them is down. Outage tests for each (P0-T06.2, P1-T07). Failure injection in P6 | Claude | P0–P1, P6 | OPEN |
| RS-4 | Sec RS-4 | Patient or client data leaks, or gets mixed with knowledge data | Privacy | Low | High | Synthetic data only before production. Four separate databases with least-privilege roles (P0-T04.2). No patient text in logs (P0-T06.3). Encryption in P5 | Claude | P0, P5 | OPEN |
| RS-5 | Sec RS-5 | Someone who is not a verified vet gets access | Security | Med | High | Service listens on this machine only until login exists (P0-T07.1). Login method and vet verification decided under AUTH-1. Roles with least privilege. Security tests in P5 and P6 | UNASSIGNED | P5 | OPEN |
| RS-6 | Sec RS-6 | An API key or other secret leaks | Security | Med | High | Keys only in a local `.env`, never opened or printed by agents. A check blocks keys in commits (P0-T03.4). Secrets held as secret types in settings. Log redaction. The DeepInfra spending cap limits damage from a leaked key. Stage's env file moved out of OneDrive to `%LOCALAPPDATA%\vetai\.env` and all passwords rotated (2026-11-29); the API process holds only the app password. `PoC/.env` is still inside OneDrive | Claude | P0 | OPEN |
| RS-7 | Sec RS-7 | The audit log is edited, deleted or incomplete, so an answer cannot be reconstructed | Security | Low | High | Append-only audit events, each holding a hash of the one before (P0-T06.1). The service role can only insert. The database checks every insert (hash, link, no forks, sequence, time order). No answer if the audit write fails (A-7). A superuser can still cut off the end of the chain: detected only against a recorded head hash (`reconstruct.py --expect-head`, ST-6); keyed hash or external anchor before the pilot (SD-7, ADR-009) | Claude | P0, P5 | OPEN |
| RS-12 | Sec RS-12 | Malicious input, or instructions hidden in a question or a retrieved passage (prompt injection) | Security | Med | Med | Input validation and size limits. Scope guardrail. Hidden-instruction passages in the adversarial safety set (P1-T03). The verifier rejects anything the evidence does not support. No outside calls in the answer path | Claude | P1, P4 | OPEN |
| STG-R01 | F1 | The PoC verifier passes unsafe claims: a dog dose given for a cat, a flipped negation and a removed "do not" all scored 1.0 | Clinical | High | Critical | The PoC verifier is never used in the Stage answer path. Verifier rebuilt first (P1), with the adversarial cases written as failing tests first: exact quote found in the passage; dose tied to drug, species, route and unit; negation check; an entailment model (a model that checks whether a passage supports a sentence) that can only reject | Claude | P1 | OPEN |
| STG-R02 | F2; Milestones §8; D-5 | There is no pharmacology data: every dose, interaction and contraindication table in the dump has 0 rows, and no strong open species-dosing source exists (likely paid) | Data | High | High | Every dose question returns `no_data` until reviewed rows exist. A short dog and cat drug list is built with a two-step vet review in P2. No unreviewed drug row is served (P2 exit test). The user decides the dosing source (D-5) | Claude | P2 | OPEN |
| STG-R03 | LIC-1; ground rules §5 | The book PDFs are not licensed. Three filenames contain "PDFDrive" and two contain "VetBooks.ir" (likely unlicensed copies). None of the 17 books has proof of purchase or a licence | Legal | High | High | Internal prototyping only. Nothing derived (indexes, datasets, weights) leaves the team. One row per book in [`licences.md`](licences.md). Every book bought or licensed before any real user, then re-ingested and re-evaluated | UNASSIGNED | P0, P7 | OPEN |
| STG-R04 | F9; Backlog §9 | OCR (reading text from page images) and extraction damage words and digits ("abnom1al", "refen-ed"), so a dose could be misread | Clinical | High | Critical | OCR flag stored on every passage. Text normalisation (P1-T04). Corpus audit flags damaged digits (P2-T01). A dose from an OCR page is not served unless it is checked against a second source or by a vet. Bad documents quarantined | Claude | P1–P2 | OPEN |
| STG-R05 | F10 | OneDrive syncs large and changing files. It is slow, can corrupt environments and database files, and copies the books (about 1.4 GB), PoC indexes and backups (about 3.7 GB) and SQL dumps (about 16 GB) to the cloud | Data | Med | Med | Virtual environment, model weights, database volumes and caches kept outside OneDrive (the environment is already at `%LOCALAPPDATA%\vetai\venv`). Repo check blocks large files. User decides whether to exclude the book and dump folders from sync | User | P0 | OPEN |
| STG-R06 | F8; GPU-1 | The laptop (15 GB RAM, no NVIDIA GPU) cannot train models and runs local models slowly. Parallel agent calls will queue | Delivery | High | High | Small quantised models (4B to 9B parameters) locally. Training only on a GPU machine (GPU-1). Tiny dry runs locally. Database memory limit. Laptop timings are not used as production targets | User | P3 | OPEN |
| STG-R07 | F7; DI-1; ground rules §3 | Book passages or project data sent to an outside provider (DeepInfra, for comparison tests) may break publisher rights or the provider's data terms. The PoC evaluation already sent retrieved passages to OpenAI models | Privacy | Med | High | Outside providers off by default in the model gateway (P0-T05.4). User approval before any passage is sent. DeepInfra's data-retention and training terms read first. Spending cap about $5 to $10. Never patient data. Every call logged with provider and model | User | P3 | OPEN |
| STG-R08 | Ground rules §5; P3 care points | Fine-tuning on text from unlicensed books, or on outputs of a teacher model whose terms forbid it, produces weights we may not be allowed to use | Legal | Med | High | Teach behaviour, not facts. Weights and datasets stay internal until licences clear. A dataset card records the source and licence of every example. Teacher model terms checked before use. Pipeline kept reproducible so weights can be rebuilt from licensed sources | User | P3 | OPEN |
| STG-R09 | Team decision (assumptions §4) | One person decides and reviews everything. If they are unavailable, or miss a problem, there is no second check (key-person risk) | Delivery | High | High | Everything written down (trackers, decisions, checkpoints in `notes.md`) so work can resume. Separate safety review pass on safety-critical code. Agent reports never count as evidence. Name a second reviewer, a vet and legal before P6 | User | P0–P7 | OPEN |
| STG-R10 | VET-1; Backlog §9; Milestones §8 | No veterinarian is named yet to write and review test cases, drug rows and answers | Clinical | High | High | Vet-dependent tasks stay `BLOCKED` and are never marked verified without a vet. Recruit now, ideally two. Prepare short review packs so vet time goes far. Engineering work continues in parallel | UNASSIGNED | P1 | OPEN |
| STG-R11 | Backlog §9; Milestones §8 | Scope creep: deferred features or extra user groups (nurses, students, more specialists) pulled into V1 | Delivery | Med | Med | Hold to the Master PRD boundary. Any change goes through a recorded PRD change approved by the user. UD-1 and OQ-9 are decisions, not defaults | User | P0–P7 | OPEN |
| STG-R12 | Backlog §9 | Plans, diagrams and trackers drift apart, so work follows an out-of-date picture | Delivery | Med | Low | Status lives only in `tasks.md` files. `plot.py --diagram` regenerates the diagrams. `plot.py --check` and the traceability check run in the single check command | Claude | P0 | OPEN |
| STG-R13 | F3; F4 | Terminology and other data in the SQL dump have unknown release versions and unverified origin. VeNom counts do not reconcile, LOINC appears twice, and stored embeddings are OpenAI-sized | Data | Med | High | Used only after the source and release are traced. Counts reconciled (P2-T05). Embeddings remade locally. Other `kb.*` tables unused until their source is traced | Claude | P2 | OPEN |
| STG-R14 | A-5; F5 | A local model of 4B to 9B parameters writes answers too poorly, even with good retrieval and verification. Local models were never tested in the PoC | Delivery | Med | High | Phase 3 comparison on identical passages before any tuning. Prompts and retrieval fixed first. Option to show verified claims directly (P1-T06). A tuned model ships only if it beats its base with zero safety failures | Claude | P3 | OPEN |
| STG-R15 | P1-T02; P3 care points | Test questions leak into tuning or training, so scores look better than real performance | Data | Med | High | Held-out set hashed and frozen. PoC test questions treated as already seen. Data split by book and chapter. Leakage check before training. Never train on PoC GPT answers | Claude | P1, P3 | OPEN |
| STG-R16 | Phase 0 security re-review | The audit refuses writes, so every answer is blocked (safe, but unavailable): the system clock steps backwards (insert time-order check), a payload holds a NUL character (Postgres text cannot store it), or reconstruction times out on a large table (10 s statement limit on the app role) | Delivery | Low | Med | Fail closed by design, never fail open. NUL refusal is tested. Strip NUL characters at ingestion (P2) and from model output (P3). Time synchronisation and a clock-step alert in operations (P5). Paged or separate-role reconstruction before the audit table grows (P5) | Claude | P2–P5 | OPEN |

## Critical risks

Five risks could put wrong clinical information in front of a vet: **R-1, R-2, RS-3, STG-R01, STG-R04.**
Their controls are safety-critical code. Under [`../ground.md`](../ground.md) §4, that code gets tests
written first and a separate safety review.

## Where each source ID went

| Source | Row |
|---|---|
| PRD R-1, Sec RS-1 | R-1 |
| PRD R-2, Sec RS-2 | R-2 |
| PRD R-3, Sec RS-10 | R-3 |
| PRD R-4 | R-4 |
| PRD R-5, Sec RS-8 | R-5 |
| PRD R-6 | R-6 |
| PRD R-7 | R-7 |
| PRD R-8 | R-8 |
| PRD R-9, Sec RS-11 | R-9 |
| PRD R-10 | R-10 |
| Sec RS-9 (licence and regulatory non-compliance) | R-10 (licences) and R-9 (regulation) |
| Sec RS-3, RS-4, RS-5, RS-6, RS-7, RS-12 | Own rows |
| Backlog §9: tech decisions slip / faithfulness / clinical panel / cross-species dose / ingestion quality / scope creep / docs drift | R-8 / R-7 / STG-R10 / R-2 / STG-R04 / STG-R11 / STG-R12 |
| Milestones §8: decisions unowned / pharmacology and licences / faithfulness / clinical panel / latency / regulation / scope creep | R-8 / STG-R02 and R-10 / R-7 / STG-R10 / R-4 / R-9 / STG-R11 |

## Keeping this up to date

- Add a row when a new risk is found. New IDs continue from `STG-R16`. IDs are never reused.
- Change a rating only with a reason written in the phase `notes.md`.
- Each phase exit report reviews this register (see [`../ground.md`](../ground.md) §9).

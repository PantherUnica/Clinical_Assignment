# VetAI Stage: operating system for the build, and the detailed phase plan

## 0 · Context

The book-RAG PoC in `PoC/` is complete. Next is the shippable product from `PRD_Documents/` (truth: `MASTER_PRD.md`), built in `Stage/`, on a local model we select and fine-tune. Earlier draft: `Work_Allocation_Ref/Phases.md`. Working method: `Work_Allocation_Ref/Agentic_Development_Operating_Protocol.md`.

**On approval:** save this plan as `Work_Allocation_Ref/plan_phases.md`, then start building Phase 0 in auto mode (documents first, then code), and stop at the end of Phase 0. Installs, downloads, spending and outside calls are still asked first; commits stay with you.

### Your decisions
| Topic | Decision |
|---|---|
| Models | Local; DeepInfra only for comparison; fine-tune a local model |
| Books | Prototype now, license before any real user |
| Hardware | Laptop now, GPU machine later |
| Rule files | 3 layers |
| Phase detail | One phase at a time; Phase 0 first, as the template |
| Task detail | Full task card |
| Autonomy | Work freely inside a phase; stop at each phase end |
| Team | You decide and review, Claude builds; vet, legal, GPU are blocked until named |
| `plot.py` | Runnable map plus flow diagrams |
| Rules scope | This repo only |
| Git | Branch per phase; **Claude never commits**, gives exact commands |

## 1 · Approach selection (Protocol §1; goes into `Stage/assumptions.md`)

| Approach | Pros | Cons | Effort | Verdict |
|---|---|---|---|---|
| A. Extend `PoC/` in place | Fastest start | Unsafe verifier and prototype structure carried forward; baseline lost | Low | No |
| **B. New `Stage/`, port proven code, trust core first** | Fixes the biggest risk first; PoC stays as baseline; every step measurable | UI arrives late | Medium | **Chosen** |
| C. All PRD services skeleton first | Full shape visible early | Many empty parts; safety proven last | High | No |
| D. Build on an agent framework | Ready orchestration | Dependency churn; harder to enforce parent-child-only and audit | Medium | No |
| E. Fine-tune first | Model work starts early | No trustworthy filter or eval to build or judge data; needs GPU | High | No |

## 2 · Findings that shape the plan

- **F1** PoC gate's word and number checks pass a cat given the dog dose, a flipped negation and a removed "do not" (score 1.0, no missing numbers); a mg-to-mcg plus species swap passed the number check. Embedding half not run.
- **F2** All `kb.drug_*` dose, interaction, contraindication tables have 0 rows (`drug_species` has 274). No pharmacology database exists.
- **F3** Dump holds SNOMED (562,815 concepts), VeNom (6,405 in `standards`, 11,055 staging terms, 9,475 embeddings: to reconcile), LOINC (96,241, in both dumps). Embeddings are 1536-d.
- **F4** Other populated `kb.*` tables showed no verified provenance in samples.
- **F5** Conflicts surfaced 0/4 (gpt-5.5); required books in top-6: 69%; local models untested.
- **F6** PubMed Central not ingested.
- **F7** Neither DeepInfra nor Fireworks is free. DeepInfra needs card or prepay.
- **F8** Ryzen 5 8540U, 15 GB RAM, no NVIDIA, 93 GB free; Python 3.14; no uv, Ollama, psql, Tesseract on PATH; Docker installed.
- **F9** Extracted text has OCR-style errors ("abnom1al", "refen-ed"), a risk for digits.
- **F10** The repo is inside OneDrive: virtualenv, models and database files must live outside it.

## 3 · Document system (3 layers)

```
VetAI_Phase2/
  CLAUDE.md            entry point: what to read, in order
  ground_rules.md      rules for the whole repo
  Stage/
    CLAUDE.md          how to work in Stage; resume steps
    ground.md          Stage rules: delegation, review, documentation
    assumptions.md     approaches, decisions, assumptions, open questions
    notes.md           where we stand, issues, next steps
    tasks.md           phase roll-up and blockers
    plot.py            runnable map of the whole flow
    docs/              PLAN.md, FLOW.md (diagrams), decisions/, traceability.csv,
                       open_decisions.md, risks.md, licences.md
    phases/
      README.md        all 8 phases in outline
      phase_0_foundation/   phase.md ground.md tasks.md assumptions.md notes.md
      phase_1_trust_core/ ... phase_7_pilot/      (written when reached)
    src/vetai/<folder>/ground.md                  (created with the folder)
```

| File | Holds | Updated |
|---|---|---|
| `CLAUDE.md` | Read order and pointers; no rules duplicated | When structure changes |
| `ground*.md` | Rules only | When a rule changes, with your approval |
| `phase.md` | Objective, entry, task cards, exit test | When scope changes |
| `tasks.md` | **The only place status lives**: ID, owner, depends, status, review, evidence | After every step |
| `notes.md` | Done, current, blockers, next, resume checkpoint | After every step, before context compaction |
| `assumptions.md` | Options compared, choice, reason, unverified items | At every decision |

Status is kept out of task cards so two files cannot disagree. Statuses: `TODO, IN_PROGRESS, IN_REVIEW, CHANGES_REQUESTED, VERIFIED, BLOCKED`.

**Precedence:** your instruction, then `ground_rules.md`, `Stage/ground.md`, phase `ground.md`, folder `ground.md`. A lower file may add or tighten a rule, never relax it. Product behaviour follows `MASTER_PRD.md`; any difference needs a recorded PRD change (§M).

### `ground_rules.md` contents (whole repo)
1. **Clinical safety (never relaxed):** retrieve and verify before writing; vet decides; no dose without confirmed species; `no_data` never substituted; verifier and safety fail closed; no record saved without vet review; the model is not a knowledge source; thresholds are never lowered to make a test pass.
2. **Honesty:** report failures with output; say what was skipped; no invented numbers, models or sources; label estimates.
3. **Ask first:** installs, downloads, paid or outside calls, sending book text anywhere, deleting or overwriting, changing PRD scope.
4. **Git:** Claude never commits, pushes, merges or creates branches; it prints the exact PowerShell commands. One branch per phase.
5. **Data:** never commit books, chunks, indexes, dumps, model weights, `.env`; never read or print secrets; no patient data outside production; nothing copyrighted or trained on it leaves the team.
6. **Protected:** `PoC/` is frozen; `PRD_Documents/` changes only by approved PRD change.
7. **Code:** typed, small modules, tests first for safety code, no silent exception handling, config not constants, UTF-8 everywhere.
8. **Language:** plain English; explain a term the first time.

### `Stage/ground.md` contents
- Start of session: read `CLAUDE.md`, `ground_rules.md`, `notes.md`, `tasks.md`, current phase files; state where we stand and what is next.
- Before a task: restate it; for a real design choice compare 3–5 approaches and record the pick; check dependencies.
- **Delegation:** sub-agents used proactively for independent work, each with scope, files it may touch, deliverable and tests; interfaces agreed first; no two agents on one file; main agent integrates.
- **Review:** each output is read and tested before `VERIFIED`; an agent's "done" is not evidence; safety code gets a separate review pass; failed review goes back and is re-reviewed.
- **Definition of Ready:** traced to PRD, acceptance written, dependencies met or blocked, test method known.
- **Definition of Done:** tests pass, reviewed, audit and logs emitted, docs updated; clinical or AI work also needs measured evals, safety scenarios and, on the answer path, vet review.
- Update `tasks.md` and `notes.md` after every meaningful step; checkpoint before compaction.
- **Phase end:** exit report, git commands, then stop for your approval.

## 4 · Flow diagrams and `plot.py`

`plot.py` uses only the standard library (runs before any setup):
`python Stage/plot.py` prints phases, steps, status read from `tasks.md`, blockers and the next task; `--diagram` rewrites `Stage/docs/FLOW.md`. VS Code may need a Mermaid preview extension.

Build flow:
```mermaid
flowchart LR
  P0[0 Foundation] --> P1[1 Trust core + eval] --> P2[2 Knowledge] --> P3[3 Model + fine-tune]
  P3 --> P4[4 Clinical intelligence] --> P5[5 Product] --> P6[6 Validation] --> P7[7 Pilot, production]
  VET([Vet: blocker]) -.-> P1 & P2 & P6
  GPU([GPU: blocker]) -.-> P3
  LIC([Licences, regulation: blocker]) -.-> P7
```

Question flow in the finished product:
```mermaid
flowchart TD
  Q[Vet question] --> G[Login + audit] --> S{In scope?}
  S -- no --> OOS[out_of_scope]
  S -- yes --> SP{Species clear?}
  SP -- no --> CL[needs_clarification]
  SP -- yes --> M[Map codes + split question] --> R[DAT root]
  R --> C1[Reasoning] & C2[Literature] & C3[Ontology] & C4[Pharmacology] & C5[Internal medicine] & C6[Provenance]
  C1 & C2 & C3 & C4 & C5 & C6 --> SY[Synthesis + conflicts] --> V{Verifier gate}
  V -- nothing survives --> NE[No-evidence answer]
  V -- down --> FC[Blocked: fail closed]
  V -- verified --> SF[Safety] --> W[Model writes] --> RC[Re-check text] --> A[Cited answer] --> SOAP[SOAP, vet review, save]
```

## 5 · Phase 0 · Foundation (full task cards)

**Objective:** a safe, auditable skeleton and the working system. **Entry:** this plan approved. **Branch:** `phase/0-foundation`.
**Exit test:** one command starts the stack; all checks pass; a stub query returns a contract-valid response and can be reconstructed from audit; `plot.py` shows correct status.
Owner is Claude and reviewer is You unless stated.

### P0-T01 Working system
**P0-T01.1 Repo rules** · PRD §M, §I · Depends: approval
Steps: write root `CLAUDE.md`, `ground_rules.md` from §3. Deliverable: two files. Test: every rule appears once; links resolve. Done: you approve wording. Watch: keep short; no secrets or personal data.
**P0-T01.2 Stage files** · Protocol §2 · Depends: .1
Steps: `Stage/CLAUDE.md`, `ground.md`, `assumptions.md` (§1, §2, decisions), `notes.md`, `tasks.md`, `docs/PLAN.md`. Done: a new session can answer "where are we, what next" from files alone. Watch: no status duplicated.
**P0-T01.3 Phase files** · EP list · Depends: .2
Steps: `phases/README.md` (outline of all 8); five files for Phase 0. Done: every card ID has one `tasks.md` row. Watch: later phases marked provisional.
**P0-T01.4 `plot.py` and diagrams** · Depends: .3
Steps: parse task tables; print flow, status, blockers, next; generate `FLOW.md`. Deliverable: `plot.py`, `docs/FLOW.md`. Tests: runs on 3.14; malformed row reported, not skipped; "next" respects dependencies. Done: output matches `tasks.md`.

### P0-T02 Decisions and traceability
**P0-T02.1 Decision records** · D-1..D-7, NFR-010 · Depends: T01.2
Steps: one record each for language/API, stores, retrieval, textbook store vs graph (needs your sign-off), orchestration, model gateway, UI; each with options and status. Done: none silently "decided". Watch: model choices stay open until measured.
**P0-T02.2 Open decisions** · Master PRD §J · Depends: .1
Steps: list D-, SD-, VD-, PD-, UD- items with owner and "needed by phase". Done: every blocker has an owner or `UNASSIGNED`.
**P0-T02.3 Traceability** · PRD §10–11, §16–17, §19 · Depends: T01.3
Steps: CSV of FR/AI/SAF/DP/NFR/UX to phase, task, test, status. Test: script fails on an unmapped MVP requirement. Done: zero unmapped. Watch: S-1..S-10 and E-1..E-12 included.
**P0-T02.4 Risks and licences** · R-1..R-10, DP-006, D-11 · Depends: .2
Steps: `risks.md`; per source (17 books, SNOMED, VeNom, LOINC, PMC, models): holder, terms, commercial use, status. Done: unlicensed items show `NOT CLEARED`. Watch: PDFDrive and VetBooks.ir copies recorded plainly.

### P0-T03 Toolchain
**P0-T03.1 Python** · F8 · Depends: your OK to install
Steps: list installs and size; install uv and Python 3.12; environment outside OneDrive. Test: version and import check. Done: reproducible from README. Watch: leave system 3.14 alone.
**P0-T03.2 Project and lock** · NFR-010 · Depends: .1
Steps: `pyproject.toml`, lock file, package layout `src/vetai`. Done: clean sync from lock. Watch: heavy ML packages added only in the phase that uses them.
**P0-T03.3 Quality tools** · Depends: .2
Steps: formatter, linter, type check, `pytest` with `unit/ integration/ safety/` markers; one check command. Test: a planted error fails it. Watch: safety tests can never be skipped by default.
**P0-T03.4 Repo hygiene** · SAF, C6 secrets · Depends: none
Steps: `Stage/.gitignore`, `.gitattributes`, `.env.example`, secret and large-file check. Test: dummy secret and PDF are rejected. Watch: never open `PoC/.env`.

### P0-T04 Local services
**P0-T04.1 Postgres** · DP-004 · Depends: T03.4; Docker running; OK to pull image
Steps: compose file, Postgres 16 with pgvector, pinned tag, named volume, localhost only, health check. Test: start, restart, data persists. Watch: volume not in OneDrive; memory limit for 15 GB RAM.
**P0-T04.2 Separated stores** · DP-003/004 · Depends: .1
Steps: databases for knowledge, patient, agent state, audit; least-privilege roles (online reads knowledge only; audit append only). Tests: each forbidden action is refused. Done: refusals proven.
**P0-T04.3 Migrations** · NFR-009 · Depends: .2
Steps: versioned migrations. Test: empty to latest and back. Watch: provenance and licence columns from day one.
**P0-T04.4 Backup and restore** · Depends: .3
Steps: scripted dump and restore. Done: restore into empty database verified. Watch: destination and disk space stated.

### P0-T05 Contracts and configuration
**P0-T05.1 Settings** · NFR-010 · Depends: T03.2
Steps: typed settings from `.env`; refuse to start on invalid values. Tests: missing and bad values. Watch: secrets never printed.
**P0-T05.2 Response contract** · FR-015, C-2 · Depends: .1
Steps: success `{answer, citations[], confidence, flags[], soap?}`, `needs_clarification`, `out_of_scope`, no-evidence, fail-closed error. Tests: invalid shapes rejected; a factual answer without citations rejected. 
**P0-T05.3 Internal contracts** · FR-007, FR-010, AI-002 · Depends: .2
Steps: claim (text, quote, source, species, drug, dose fields), citation (book, edition, page, span, date, licence), child return `{evidence[], source_ids[], confidence, metadata}`, pharmacology result with explicit `no_data`. Tests: dose without species is unrepresentable or rejected.
**P0-T05.4 Model gateway interface** · AI-001 · Depends: .1
Steps: interfaces for generate, embed, re-rank, entailment; a fake provider for tests; usage and version recorded; outside providers off by default. Test: outside call impossible without explicit setting.

### P0-T06 Audit and logging
**P0-T06.1 Audit schema** · FR-022, SAF-007 · Depends: T04.3, T05.3
Steps: trace ID, inputs, retrieved sources, verdicts, output, bundle versions; append only, hash chained. Test: tampering detected.
**P0-T06.2 Audit writer** · ENG §2.20 · Depends: .1
Steps: write per stage; if audit cannot write, no answer is returned (proposed rule, recorded). Tests: store down; concurrent writes.
**P0-T06.3 Logs** · NFR-006, C7 · Depends: T05.1
Steps: structured logs with trace ID and redaction. Test: planted patient text and secret never appear.

### P0-T07 Walking skeleton
**P0-T07.1 Service** · Depends: T05.2, T06.2
Steps: FastAPI app, health and readiness, size limits, localhost only. Watch: no real login yet, so never exposed.
**P0-T07.2 Stub query** · Depends: .1
Steps: question in, fixed contract-valid response out, full audit trail. Tests: integration plus reconstruction script. Done: exit test passes.

### P0-T08 Checks automation
**P0-T08.1 Local gate** · Depends: T03.3 · One script runs all checks and traceability. Done: non-zero on any failure.
**P0-T08.2 CI file** · Depends: .1 · Workflow with no books, secrets or paid calls. Watch: runs only after you push.

### P0-T09 Phase close
**P0-T09.1 Review** · all above · Integrated review, separate security pass, exit report in `Stage/evals/reports/`.
**P0-T09.2 Handover** · Update trackers, print git commands, stop for approval.

## 6 · Phases 1–7 (tasks, subtasks, care points)

Each becomes full cards when reached, after the previous phase is approved.

### Phase 1 · Trust core and evaluation (blocker: vet for case review)
| Task | Subtasks |
|---|---|
| T01 Eval harness | port metrics, judge, citation check, multibook runner; version datasets and corpora; record baseline |
| T02 Data splits | dev vs held-out; hash and freeze new held-out set; existing PoC test questions treated as seen |
| T03 Adversarial set | species, drug, unit, route, frequency, range, negation, contraindication, invented dose, fake citation, injected instructions; written as failing tests |
| T04 Text normalisation | hyphenation, units (mcg/µg), ranges, q12h/BID, per kg vs per animal vs m², tables |
| T05 Verifier layers | retrieved citation; verbatim quote; dose bound to drug+species+route+unit; polarity; pinned entailment model that only rejects |
| T06 Output check | unmatched sentence removed or claims shown directly |
| T07 Fail closed | outage tests for verifier and safety |
| T08 Calibration | false rejects and false accepts on saved PoC claims; determinism repeat runs |
| T09 Close | report, vet sample review |

Care: species headings scope the lines below them; claims joining two passages; OCR digits; entailment model licence and pinned revision; thresholds tuned on dev only.
**Exit:** all adversarial cases rejected; identical verdicts on repeat; error rates reported.

### Phase 2 · Knowledge foundation (blocker: vet for drug rows; licences recorded)
| Task | Subtasks |
|---|---|
| T01 Corpus audit | check 17 books and hashes; flag duplicate, OCR pages, damaged digits, old editions |
| T02 Load passages | schema; book, edition, chapter, section, PDF and printed page, species, date, licence, OCR flag; re-open page test |
| T03 Embeddings | compare 3 models against baseline; check token limits; resumable run; measure time and disk |
| T04 Retrieval | full-text plus vector, rank fusion, re-ranker, per-book queries, species filter, conflict retrieval |
| T05 Ontology | stream selected tables from dump without loading 16 GB; reconcile VeNom counts and duplicate LOINC; text mapping; unmapped flagged |
| T06 PMC slice | scope, commercial-use licence filter, dates, retractions, chunk, index |
| T07 Pharmacology | schema; short cat and dog drug list; extract; two-step review with vet; `no_data`; interactions and contraindications |
| T08 Versioning | corpus bundle version, rebuild, rollback, backup |

Care: `bge-base` caps at 512 tokens while chunks are 600 by the PoC counter; the dictionary (5,041 passages) may crowd out textbooks; Ettinger has no printed page numbers; dump needs pgvector and custom types; disk budget.
**Exit:** retrieval beats the 69% baseline on held-out data; every passage opens to its page; no unreviewed drug row is served.

### Phase 3 · Local model and fine-tuning (blocker: GPU for training; DeepInfra account)
| Task | Subtasks |
|---|---|
| T01 Candidates | availability, licence, size, context, JSON support |
| T02 Serving | Ollama or llama.cpp locally; DeepInfra adapter; spend cap; your approval before sending passages |
| T03 Bake-off | same passages; accuracy, citations, multi-book, conflicts, refusals, speed, memory, cost |
| T04 Error analysis | classify failures; prompt or retrieval fix before tuning |
| T05 Dataset | spec; permissive teacher; filter through verifier; refusal, conflict, species and negative examples; vet sample; dedupe; leakage check; dataset card |
| T06 Training | tiny dry run; rent or use GPU; QLoRA; seeds, configs, checkpoints |
| T07 Optional tuning | embedder or re-ranker |
| T08 Evaluate and package | evaluate the exact quantized file shipped; safety set; model card; registry; rollback |

Care: tune behaviour, not facts; no PoC GPT answers or test questions in training; split by book and chapter; weights stay internal until licences clear; results differ between serving stacks.
**Exit:** written comparison; tuned model ships only if it beats its base with zero safety failures.

### Phase 4 · Clinical intelligence
| Task | Subtasks |
|---|---|
| T01 Decisions | C-5..C-9; intent ambiguity; routing, timeout, quorum, thresholds |
| T02 Understanding | intent, scope guardrail, species detection, clarification, concept mapping, decomposition |
| T03 DAT root | rule routing, parallel dispatch, barrier, degradation, run state |
| T04 Children | reasoning, literature, ontology, pharmacology, internal medicine, provenance |
| T05 Synthesis | claim map, ranking, confidence, conflicts, disagreement |
| T06 Integration | full path, safety layer, latency profile, S-1..S-10 |

Care: no child-to-child calls (tested); multi-species and exotic questions; on a laptop parallel model calls queue.
**Exit:** the cat kidney disease flow runs end to end; safety suite passes.

### Phase 5 · Product (blockers: auth and vet-verification method, hosting, retention)
| Task | Subtasks |
|---|---|
| T01 Security design | threat model, roles, sessions |
| T02 API and auth | endpoints, rate limits, vet verification |
| T03 Patient and case | store, follow-ups, image attach only, deletion hook |
| T04 Web UI | design, openable dated citations, species chip, progress, flags, accessibility |
| T05 SOAP | draft, edit, mandatory review, AI-vs-vet record |
| T06 Operations | encryption, secrets, backups, monitoring, packaging |

**Exit:** login to saved SOAP on synthetic patients; security tests pass.

### Phase 6 · Validation and sandbox (blockers: vet panel, thresholds)
| Task | Subtasks |
|---|---|
| T01 Targets | baselines, agreed bars, harm severity scale |
| T02 Cases | authoring, dual review, adjudication, species and hard-case coverage |
| T03 Sandbox | synthetic patients, full journeys, load and latency |
| T04 Clinical scoring | faithfulness, critical-error review, sign-off |
| T05 Resilience | red team, chaos tests, rollback drill, security review |

**Exit:** agreed bars met, 0 critical errors, signed off.

### Phase 7 · Pilot and production (blockers: licences, regulation, owners)
| Task | Subtasks |
|---|---|
| T01 Clearance | licences, regulatory scope, data policy |
| T02 Deployment | production environment, GPU serving, staged release, rollback |
| T03 Monitoring | technical, AI, clinical-safety; alerts; incident process |
| T04 Pilot | small cohort, feedback, reviews |
| T05 Launch | readiness checklist, joint sign-off, change management |

**Exit:** pilot with no critical safety incident, then joint sign-off.

## 7 · Execution after approval

1. Save a copy of this plan as `Work_Allocation_Ref/plan_phases.md`.
2. P0-T01.1 to .4 plus `phases/README.md` and `phase_0_foundation/` files (cards from §5, expanded).
3. Self-review: links, one row per card, `plot.py` output checked against `tasks.md`.
4. Continue with P0-T02 onward without waiting for a template review. Pause only to ask before an install, download or outside call; carry on with independent tasks meanwhile.
5. At the end of Phase 0: exit report, git commands, **stop** for your approval of Phase 1.

Commands you will run (I run none of the branch or commit ones):
```powershell
git switch -c phase/0-foundation
git add CLAUDE.md ground_rules.md Stage
git status
git commit -m "Stage: working rules, trackers and Phase 0 plan" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```
`Work_Allocation_Ref/` is currently untracked; add it only if you want it in git.

## 8 · Verification of this delivery

- `python Stage/plot.py` and `python Stage/plot.py --diagram` run and match the trackers.
- Every Phase 0 card has exactly one tracker row; internal links resolve.
- Both diagrams render in Markdown preview.
- `git status` shows only new documentation files; nothing in `PoC/` or `PRD_Documents/` changed.

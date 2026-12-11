# Phases

Eight phases, built in order. Each ends with an exit test, an exit report and the user's approval.
A phase is planned in full task cards only when it is about to start. Until then its outline below is
**provisional**: it will change with what earlier phases teach us.

Full reasoning for this order: [`../docs/PLAN.md`](../docs/PLAN.md). Status: [`../tasks.md`](../tasks.md).

```mermaid
flowchart LR
  P0[0 Foundation] --> P1[1 Trust core + eval] --> P2[2 Knowledge] --> P3[3 Model + fine-tune]
  P3 --> P4[4 Clinical intelligence] --> P5[5 Product] --> P6[6 Validation] --> P7[7 Pilot, production]
```

| Phase | Folder | Builds | PRD phase | Main blockers |
|---|---|---|---|---|
| P0 Foundation | `phase_0_foundation/` | Rules and trackers, decisions, toolchain, separated databases, contracts, audit, stub query | Phase 0 | none |
| P1 Trust core and evaluation | `phase_1_trust_core/` | Evaluation harness, frozen test set, adversarial safety set, verifier v2, fail-closed paths | Phase 2 (verification) | VET-1 for case review |
| P2 Knowledge foundation | `phase_2_knowledge/` | Book passages in Postgres, local embeddings, hybrid retrieval, ontology codes, PubMed Central slice, reviewed drug data | Phase 1 | VET-1 for drug rows |
| P3 Local model and fine-tuning | `phase_3_model/` | Model bake-off, error analysis, training data, QLoRA fine-tune, packaged local model | Phase 2 (model) | GPU-1, DI-1 |
| P4 Clinical intelligence | `phase_4_clinical/` | Scope guardrail, species and clarification, concept mapping, DAT tree, synthesis, conflicts | Phase 2 (DAT) | open decisions D-1, D-4 |
| P5 Product | `phase_5_product/` | API, login and roles, patient context, web UI, SOAP with review, operations | Phase 2 (product) | AUTH-1, REG-1 |
| P6 Validation and sandbox | `phase_6_validation/` | Vet-scored cases, sandbox journeys, load tests, rollback drill, security review | Phase 3 | VET-1, THR-1 |
| P7 Pilot and production | `phase_7_pilot/` | Clearances, deployment on GPU, monitoring, incident process, pilot, launch | Phases 4 to 6 | LIC-1, REG-1 |

## P1 · Trust core and evaluation (planned in full: [`phase_1_trust_core/phase.md`](phase_1_trust_core/phase.md); outline kept for history)

| Task | Subtasks |
|---|---|
| T01 Evaluation harness | Port metrics, judge, citation check and multi-book runner from `PoC/eval`; version datasets and corpora; record the PoC baseline |
| T02 Data splits | Development set and held-out set; hash and freeze the held-out set; PoC test questions treated as already seen |
| T03 Adversarial safety set | Wrong species, drug, unit, route, frequency or range; flipped negation; removed contraindication; invented dose; fake citation; instructions hidden in a passage. Written as failing tests first |
| T04 Text normalisation | Hyphenation, units (mcg, µg), ranges, frequency (q12h, BID), dose basis (per kg, per animal, per m²), tables |
| T05 Verifier layers | Retrieved citation; exact quote found in passage; dose bound to drug, species, route and unit; negation polarity; pinned entailment model that can only reject |
| T06 Output re-check | Any written sentence not backed by a verified claim is removed, or verified claims are shown directly |
| T07 Fail closed | Outage tests for verifier and safety layer |
| T08 Calibration | False rejects and false accepts measured on saved PoC claims; determinism on repeat runs |
| T09 Close | Exit report; vet review of a sample |

**Care points:** species headings in formularies apply to the lines below them; claims that join two
passages; OCR damage to digits; licence and pinned version of the entailment model; thresholds set on
the development set only.

## P2 · Knowledge foundation (planned in full: [`phase_2_knowledge/phase.md`](phase_2_knowledge/phase.md); outline kept for history)

| Task | Subtasks |
|---|---|
| T01 Corpus audit | Check the 17 books and their hashes; flag the duplicate, OCR pages, damaged digits, old editions |
| T02 Load passages | Schema with book, edition, chapter, section, PDF page, printed page, species, date, licence, OCR flag; "open the page" test |
| T03 Embeddings | Compare three local models with the PoC baseline; check token limits; resumable run; record time and disk |
| T04 Retrieval | Full text plus vector search, rank fusion, re-ranker, per-book queries, species filter, conflict retrieval |
| T05 Ontology | Stream selected tables from the 16 GB dump; reconcile VeNom counts and the duplicate LOINC table; text mapping; unmapped terms flagged |
| T06 PubMed Central slice | Scope, commercial-use licence filter, dates, retractions, chunking, index |
| T07 Pharmacology | Schema; short dog and cat drug list; extraction; two-step review with a vet; explicit `no_data`; interactions and contraindications |
| T08 Versioning | Corpus bundle version, rebuild, rollback, backup |

**Care points:** `bge-base` reads at most 512 tokens while PoC chunks are 600; the dictionary
(5,041 passages) may crowd out textbooks; Ettinger prints no page numbers; the dump needs pgvector and
custom types; disk budget.

## P3 · Local model and fine-tuning (provisional)

| Task | Subtasks |
|---|---|
| T01 Candidates | Availability, licence, size, context length, JSON output |
| T02 Serving | Ollama or llama.cpp locally; DeepInfra adapter with spending cap; user approval before any passage is sent |
| T03 Bake-off | Same passages for every model; accuracy, citations, multi-book, conflicts, refusals, speed, memory, cost |
| T04 Error analysis | Classify failures; fix prompt or retrieval before tuning |
| T05 Training data | Specification; teacher model whose licence allows training; filter through the verifier; refusal, conflict, species and negative examples; vet sample; de-duplication; leakage check; dataset card |
| T06 Training | Tiny dry run locally; GPU run; QLoRA; seeds, configs, checkpoints |
| T07 Optional | Fine-tune the embedder or re-ranker |
| T08 Evaluate and package | Evaluate the exact quantised file we ship; safety set; model card; registry; rollback |

**Care points:** teach behaviour, not facts; never train on PoC GPT answers or test questions; split by
book and chapter; trained weights stay internal until licences clear; scores differ between serving stacks.

## P4 · Clinical intelligence (provisional)

| Task | Subtasks |
|---|---|
| T01 Decisions | PRD corrections C-5 to C-9; intent ambiguity (D-4); routing, timeout, quorum, thresholds |
| T02 Understanding | Intent, scope guardrail, species detection, clarification, concept mapping, decomposition |
| T03 DAT root | Rule-based routing, parallel dispatch, barrier, degradation, run state |
| T04 Children | Reasoning, literature, ontology, pharmacology, internal medicine, provenance |
| T05 Synthesis | Claim map, ranking, confidence, conflicts, specialist disagreement |
| T06 Integration | Full path, safety layer, latency profile, safety scenarios S-1 to S-10 |

**Care points:** no child-to-child calls (tested); questions about several species or exotic species;
parallel model calls queue up on a laptop.

## P5 · Product (provisional)

| Task | Subtasks |
|---|---|
| T01 Security design | Threat model, roles, sessions |
| T02 API and login | Endpoints, rate limits, vet verification |
| T03 Patient and case | Store, follow-ups, images attached only, deletion hook |
| T04 Web UI | Design, openable dated citations, species chip, progress stages, flags, accessibility |
| T05 SOAP | Draft, edit, mandatory review, record of AI versus vet text |
| T06 Operations | Encryption, secrets, backups, monitoring, packaging |

## P6 · Validation and sandbox (provisional)

| Task | Subtasks |
|---|---|
| T01 Targets | Baselines, agreed bars, harm severity scale |
| T02 Cases | Authoring, two reviewers each, adjudication, species and hard-case coverage |
| T03 Sandbox | Synthetic patients, full journeys, load and latency |
| T04 Clinical scoring | Faithfulness, critical-error review, sign-off |
| T05 Resilience | Red team, failure injection, rollback drill, security review |

## P7 · Pilot and production (provisional)

| Task | Subtasks |
|---|---|
| T01 Clearance | Licences, regulatory scope, data policy |
| T02 Deployment | Production environment, GPU serving, staged release, rollback |
| T03 Monitoring | Technical, AI and clinical-safety monitoring; alerts; incident process |
| T04 Pilot | Small group of vets, feedback, reviews |
| T05 Launch | Readiness checklist, joint sign-off, change management |

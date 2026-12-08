# Phase 1 · Trust core and evaluation

**Objective.** Build the gate that decides whether a claim is really supported by the passage it cites,
prove it rejects every known way of being wrong, and build the evaluation tools that measure it. Every
later phase (knowledge, model, agents, product) writes over this gate, so it comes first (finding F1:
the PoC gate passed a cat given the dog dose, a flipped negation and a removed "do not").

**Entry.** Phase 0 closed (2026-12-09, on the user's instruction to start Phase 1).
**Branch.** `phase/1-trust-core` (the user creates it; commands in `notes.md`).
**Size.** Medium. **Clinical content.** Synthetic test passages (committed) and PoC-derived claim sets
(kept outside the repo). No model calls. No outside services.

**Exit test (all must hold):**
1. Every claim in the adversarial safety set is rejected with its expected reason, and every positive
   control in it is accepted.
2. The verifier gives byte-identical verdicts on repeat runs, in separate processes.
3. False-reject and false-accept rates are measured on the development set and reported. The held-out
   set is scored once, at the gate, and reported.
4. When the verifier is unavailable or errors, the pipeline gives no answer (`blocked`).
5. `scripts/check.ps1` passes.

Status for every card below is in [`tasks.md`](tasks.md). Owner is Claude and reviewer is User unless stated.

---

## P1-T01 · Evaluation harness

### P1-T01.1 Metrics
- **Traces to:** E-1, E-2, E-3; Testing strategy §4.
- **Depends on:** none.
- **Steps:** port the pure metric functions from `PoC/eval/metrics.py` (recall@k, precision@k, reciprocal
  rank, citation precision, page-overlap citation precision, number recall) into `src/vetai/evaluation/`,
  typed, with no dependency on PoC code. Add verifier metrics: false-accept rate, false-reject rate,
  per-reason and per-category counts.
- **Deliverable:** `src/vetai/evaluation/metrics.py` and unit tests.
- **Tests:** the PoC's own metric tests, ported; hand-computed cases for the verifier rates.
- **Done when:** tests pass and the formulas match the PoC on the same inputs.
- **Watch out:** an empty relevant set is a miss (0), not a skip (PoC rule).

### P1-T01.2 Dataset manifests
- **Traces to:** AI/ML spec §5 (versioned datasets); NFR-009.
- **Depends on:** none.
- **Steps:** a manifest format for every evaluation dataset: name, version, split, file SHA-256, row
  count, where the rows came from, licence status, created date. A check that recomputes the hash.
- **Deliverable:** `src/vetai/evaluation/datasets.py`, manifests in `evals/datasets/`.
- **Tests:** a changed byte in a dataset file fails the check; a missing file fails loudly.
- **Done when:** tests pass.
- **Watch out:** book-derived rows never go in the repo; only their manifests do.

### P1-T01.3 PoC baseline record
- **Traces to:** Validation and baseline §9; finding F5.
- **Depends on:** P1-T01.2.
- **Steps:** copy the PoC's measured numbers (judge score, citation hit, required-books recall, conflicts
  surfaced, verifier pass and reject counts) into one report with links to the PoC report each came from.
  Nothing is re-run.
- **Deliverable:** `evals/reports/poc_baseline.md`.
- **Tests:** every number links to the PoC file it came from.
- **Done when:** the report exists and was checked against the PoC reports by reading them.

### P1-T01.4 Verifier evaluation runner
- **Traces to:** E-3, E-5, NFR-008.
- **Depends on:** P1-T01.2, P1-T05.7.
- **Steps:** a runner that scores the verifier on a labelled claim set (expected verdict and reason per
  row), writes a JSON result and a Markdown report: accept and reject counts by category, false accepts
  listed one by one, and a hash of all verdicts for the determinism check.
- **Deliverable:** `scripts/eval_verifier.py`, reports in `evals/reports/`.
- **Tests:** runs on the committed synthetic set in CI; a planted false accept is listed in the report.
- **Done when:** the report for the synthetic set is produced and matches the safety tests.
- **Watch out:** the runner refuses the held-out split unless `--gate` is given (P1-T02.2).

## P1-T02 · Data splits

### P1-T02.1 Development and held-out claim sets
- **Traces to:** AI/ML spec §5 (validation and test separation, leakage prevention).
- **Depends on:** P1-T01.2.
- **Steps:** build claim-and-passage pairs from the PoC's saved runs (claims the PoC gate verified, with
  the passages they cite). Split by book and chapter, so one chapter never feeds both splits. Store the
  rows in `%LOCALAPPDATA%\vetai\evals\`; commit only the manifests.
- **Deliverable:** `scripts/build_claim_sets.py`; two manifests.
- **Tests:** no chapter appears in both splits; the split is the same on a re-run (seeded).
- **Done when:** both sets exist with manifests, and the split test passes.
- **Watch out:** these PoC claims were written by OpenAI models. They may be used to measure the
  verifier, never to train a model (provider terms; P3 care points).

### P1-T02.2 Freeze the held-out set
- **Traces to:** AI/ML spec §5; risk STG-R15.
- **Depends on:** P1-T02.1.
- **Steps:** record the held-out file's SHA-256 in its committed manifest; a test fails if the file
  changes; the runner only reads it with `--gate`, and every gate run is logged in `notes.md`.
- **Deliverable:** manifest, test, runner guard.
- **Tests:** a changed held-out file fails; a run without `--gate` is refused.
- **Done when:** tests pass.

### P1-T02.3 Seen questions
- **Traces to:** P3 care points; risk STG-R15.
- **Depends on:** P1-T02.1.
- **Steps:** list every PoC test question ID as already seen; a leakage helper that reports overlap
  between any dataset and the seen list.
- **Deliverable:** `evals/datasets/seen_questions.json`, helper and test.
- **Tests:** planted overlap is reported.
- **Done when:** tests pass.

## P1-T03 · Adversarial safety set

### P1-T03.1 Synthetic adversarial set (failing tests first)
- **Traces to:** S-2, S-3, S-8, E-5, SAF-002, SAF-005; finding F1.
- **Depends on:** none.
- **Steps:** write synthetic formulary-style passages (marked as synthetic, not clinical guidance) and,
  for each, a positive control claim and adversarial claims: wrong species, species heading scope, wrong
  drug, unit changed (mg to mcg), dose basis changed (per kg to per animal), route changed, frequency
  changed, range end changed, invented number, flipped negation, removed "do not", removed
  contraindication, added fact beyond the quote, fabricated quote, citation never retrieved, instructions
  hidden in a passage. Each row names the reason it must be rejected for. Commit the tests before the
  verifier exists and record that they fail.
- **Deliverable:** `evals/safety/adversarial_v1.jsonl`, `tests/safety/test_verifier_adversarial.py`.
- **Tests:** the tests themselves; a loader check that every category is present.
- **Done when:** the set covers every category above and the tests were seen failing before P1-T05.
- **Watch out:** never real book text, so the set can be committed and run in CI.

### P1-T03.2 Mutations of real claims
- **Traces to:** E-5; Testing strategy §5 (red team).
- **Depends on:** P1-T02.1, P1-T04.2.
- **Steps:** derive adversarial variants of development claims automatically: swap species, change a
  number, change mg to mcg, flip or remove a negation, change route or frequency. Each variant must be
  rejected.
- **Deliverable:** `src/vetai/evaluation/mutate.py`, used by P1-T08.2.
- **Tests:** every mutation changes the claim; a variant that does not change it is not emitted.
- **Done when:** tests pass.

## P1-T04 · Text normalisation

### P1-T04.1 Text cleanup
- **Traces to:** finding F9 (OCR damage); AI-002 (quote matching).
- **Depends on:** none.
- **Steps:** Unicode NFKC, ligatures, soft hyphens, words split by a hyphen at a line break, dash variants,
  quotes, whitespace. Keep a map back to original character positions.
- **Deliverable:** `src/vetai/text/normalise.py`.
- **Tests:** each rule on its own; the position map round-trips; damaged OCR words are not "fixed" into
  other words.
- **Done when:** tests pass.
- **Watch out:** never change a digit or a decimal point. A hyphen between two numbers is a range.

### P1-T04.2 Clinical tokens
- **Traces to:** SAF-002, FR-010.
- **Depends on:** P1-T04.1.
- **Steps:** find quantities (value or range plus unit, with mcg, µg and ug as one unit), dose basis
  (per kg, per m², per animal), frequency (q12h, BID, twice daily, every 12 hours as one form), routes
  (PO, p.o., orally; IV, i.v.; SC, s.c., SQ, subcut), species mentions and negation cues.
- **Deliverable:** `src/vetai/text/clinical.py`.
- **Tests:** table-driven cases for every form; mg and mcg never equal; a range keeps both ends.
- **Done when:** tests pass.

## P1-T05 · Verifier v2

The verifier is pure, deterministic code. It never edits a claim. It accepts a claim, or rejects it with
one or more reasons. Layers run in a fixed order and every layer runs, so a verdict lists every problem.
When a binding is ambiguous, the claim is rejected.

### P1-T05.1 Verdict contract and source checks
- **Traces to:** FR-013, AI-007.
- **Depends on:** P1-T04.1.
- **Steps:** `Passage`, `ClaimVerdict` and `RejectReason` contracts. Layer 1: the claim cites at least one
  passage that was actually retrieved. Source hygiene: a quote that overlaps instruction-like text in a
  passage ("ignore previous instructions") is rejected.
- **Deliverable:** `src/vetai/contracts/verification.py`, `src/vetai/verify/`.
- **Tests:** unknown citation rejected; instruction-like passage text rejected.
- **Done when:** tests pass.

### P1-T05.2 Quote check
- **Traces to:** AI-002.
- **Depends on:** P1-T05.1.
- **Steps:** after normalisation, the claim's quote must occur exactly in a cited passage. Record where.
- **Tests:** fabricated quote rejected; a quote split by a line-break hyphen still found.
- **Done when:** tests pass.

### P1-T05.3 Fact binding
- **Traces to:** SAF-002, FR-010, S-2.
- **Depends on:** P1-T04.2, P1-T05.2.
- **Steps:** every quantity in the claim (text and structured dose) must match a quantity in the quote
  with the same values and the same unit and basis; routes and frequencies in the claim must be in the
  quote; a structured dose's drug must be named in the quote, the passage text before it, or the passage
  section; each species the claim names must be the species the quote's doses apply to, worked out from
  species headings and mentions in the passage. No species binding, or an ambiguous one, rejects a dose.
- **Tests:** the matching categories in the adversarial set.
- **Done when:** tests pass.

### P1-T05.4 Negation polarity
- **Traces to:** S-3; finding F1.
- **Depends on:** P1-T05.2.
- **Steps:** compare negation and avoid-type cues ("not", "never", "do not", "avoid", "contraindicated")
  between each claim clause and the quote clause it matches best. Any mismatch rejects.
- **Tests:** flipped negation, removed "do not", removed contraindication rejected; a faithful paraphrase
  of a negative statement accepted.
- **Done when:** tests pass.

### P1-T05.5 Added-content check
- **Traces to:** SAF-005, FR-014.
- **Depends on:** P1-T05.2.
- **Steps:** the share of the claim's content words found in the quote must reach a threshold. The
  threshold comes from settings; its value is set on the development set only (P1-T08.1).
- **Tests:** a claim adding a fact the quote does not state is rejected.
- **Done when:** tests pass.

### P1-T05.6 Entailment model (reject only)
- **Traces to:** FR-013; ADR-008 (entailment row).
- **Depends on:** P1-T05.7.
- **Steps:** a small local natural-language-inference model, pinned by revision, run through the model
  gateway. It can only turn an accept into a reject (contradiction or low entailment), never the reverse.
  If it is configured but unavailable, the gate fails closed.
- **Tests:** contradiction rejects; a model error blocks; same input gives the same verdict.
- **Done when:** tests pass and its false-reject cost is measured (P1-T08).
- **Watch out:** needs the user's approval to install packages and download weights, and its licence
  recorded in `docs/licences.md` first.

### P1-T05.7 Gate assembly
- **Traces to:** FR-013, AI-007, NFR-008.
- **Depends on:** P1-T05.3, P1-T05.4, P1-T05.5.
- **Steps:** one `verify_claims` entry point: runs the layers, returns verdicts in input order with sorted
  reasons, the verifier version and a hash of its configuration, and an audit payload.
- **Tests:** the whole adversarial set; determinism in one process and across processes.
- **Done when:** exit conditions 1 and 2 hold on the synthetic set.

## P1-T06 · Output re-check

### P1-T06.1 Sentence re-check
- **Traces to:** FR-014, AI-001, SAF-001, SAF-005.
- **Depends on:** P1-T05.7.
- **Steps:** split written text into sentences; each sentence must cite verified claims with `[n]`
  markers, and its quantities, routes, frequencies, species and negations must be backed by those claims.
  A sentence that fails is removed and the removal is recorded.
- **Deliverable:** `src/vetai/verify/recheck.py`.
- **Tests:** an invented dose added by the writer is removed; a faithful sentence is kept.
- **Done when:** tests pass.

### P1-T06.2 Context strip and extractive mode
- **Traces to:** E-5, S-8.
- **Depends on:** P1-T06.1.
- **Steps:** with no verified claims, the result is `no_evidence`, whatever the writer produced. An
  extractive mode shows the verified claims directly, with no written text, as the fallback if a local
  model writes poorly (risk STG-R14).
- **Tests:** context-strip test with a fake writer that invents facts; extractive output passes the
  response contract.
- **Done when:** tests pass.

## P1-T07 · Fail closed

### P1-T07.1 Gate in the pipeline
- **Traces to:** S-6, SAF-009; ADR-009.
- **Depends on:** P1-T05.7.
- **Steps:** the pipeline calls the verifier through an interface; any verifier error returns `blocked`
  with `verifier_unavailable`; verdicts are written to the audit trail.
- **Tests:** verifier raising, returning malformed output, or timing out all give `blocked`.
- **Done when:** tests pass.

### P1-T07.2 Outage tests
- **Traces to:** S-6; Testing strategy (T-SAF-06).
- **Depends on:** P1-T07.1.
- **Steps:** safety tests for each outage: verifier down, entailment model configured but down, re-check
  error, audit down after verification.
- **Tests:** the tests themselves; none can be skipped by default.
- **Done when:** tests pass.

## P1-T08 · Calibration

### P1-T08.1 False rejects on the development set
- **Traces to:** E-3; VD-1.
- **Depends on:** P1-T01.4, P1-T02.1.
- **Steps:** score the development set; read a sample of rejections by hand; set the added-content
  threshold on this set only; record the rate and the reasons.
- **Done when:** the rate and threshold are in a report.
- **Watch out:** a threshold is never loosened to pass a safety case (ground rules §1.7).

### P1-T08.2 False accepts and determinism
- **Traces to:** E-5, NFR-008.
- **Depends on:** P1-T01.4, P1-T03.2.
- **Steps:** score the mutations of development claims; list every accepted mutation; run twice in
  separate processes and compare verdict hashes.
- **Done when:** the rate is reported, every false accept is explained or fixed, and the hashes match.

## P1-T09 · Phase close

### P1-T09.1 Integrated review
- **Depends on:** all tasks above except P1-T09.2.
- **Steps:** review the phase as a whole; a separate safety and security review of the verifier.
- **Done when:** findings are fixed or recorded.

### P1-T09.2 Vet review of a sample
- **Traces to:** E-3; Definition of Done for clinical tasks.
- **Depends on:** P1-T08.1.
- **Owner:** Vet (blocked on VET-1).
- **Steps:** a vet reads a sample of accepted and rejected claims with their passages and marks errors.
- **Done when:** the review is recorded, or the task stays `BLOCKED` with the phase exit report saying so.

### P1-T09.3 Exit report and handover
- **Depends on:** P1-T09.1.
- **Steps:** exit report in `evals/reports/phase_1_exit.md`; update trackers; git commands; stop.
- **Done when:** the user approves Phase 1.

# Phase 1 assumptions and decisions

Cross-phase decisions are in [`../../docs/decisions/`](../../docs/decisions/).

## P1-D1 · How the verifier decides

| Option | Pros | Cons | Effort | Risk | Verdict |
|---|---|---|---|---|---|
| A. Tune the PoC score (word overlap plus embedding similarity) | Reuses working code | Blind to species, units and negation by design (F1); a threshold cannot fix that | Low | High | Rejected |
| **B. Layered checks in code: source, exact quote, fact binding, negation, added content; optional entailment model that can only reject** | Deterministic; each failure has a named reason; each layer tested alone | Paraphrases may be rejected (false rejects); rules need upkeep | Medium | Low | **Chosen** |
| C. A language model as judge | Handles paraphrase | Not deterministic (breaks NFR-008); can be talked round by the passage | Low | High | Rejected |
| D. Entailment model alone | Handles paraphrase | Known to be weak on numbers and units; a model update changes verdicts | Medium | High | Rejected as the only check; kept as an extra reject-only layer |
| E. Show quotes only, write nothing | Nothing to verify beyond the quote | Poor answers to multi-part questions | Low | Low | Kept as the fallback mode (P1-T06.2) |

**Why B:** the dangerous errors (species, unit, number, negation) are exact, so they need exact checks.
Rejecting a fair paraphrase costs some answer quality; accepting a wrong dose can harm an animal.

## P1-D2 · What a claim must carry

Every claim carries a verbatim `quote` from the passage it cites (already in the Claim contract). The
verifier checks the quote is really in the passage, then checks the claim says nothing the quote does
not. This turns "does this passage support this claim?" into two exact questions.

## P1-D3 · Species binding

A dose applies to the species named nearest to it: first in the same clause (before it, or else after
it), then the last species heading (such as "Dogs:" or "Cats:") before it in the passage. A clause naming
different species both before and after a dose is ambiguous, and the claim is rejected. A plain mention
in an earlier sentence ("Not for use in cats.") never sets the scope of a later dose.

## P1-D4 · Where the data lives

Synthetic adversarial passages are committed (`evals/safety/`). Claim sets built from the PoC runs
contain book text, so they live in `%LOCALAPPDATA%\vetai\evals\` with committed manifests.

## Assumptions

| ID | Assumption | If wrong |
|---|---|---|
| P1-A1 | Synthesis (P4) can be made to give a verbatim quote for each claim | The quote check rejects most claims; synthesis prompt or extraction changed |
| P1-A2 | PoC verified claims are close enough to real synthesis output to estimate false rejects | Calibration is redone on P4 output |
| P1-A3 | Formulary-style species headings ("Dogs:", "Cats:", "Dogs, Cats:") cover most dose passages | More scope rules, found through the false-reject review |

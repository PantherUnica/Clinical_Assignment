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

## P1-D5 · How the claim sets are split

By book and chapter, about 30% held out, by a seeded hash. Two exceptions: a chapter of more than 100
passages (an A-to-Z drug list) and an unnamed chapter are split by blocks of 10 pages, or one book's whole
drug list would land on one side. Claims that share a chapter or block stay together.

## P1-D6 · Every word of a claim must be in its quote (threshold 1.00)

Measured on the development set: at 0.75 the verifier let 106 wrong claims through, at 1.00 one (and that
one is true), for 79 more good claims refused of 749. A wrong claim can harm an animal and a refused one
cannot, so the strictest setting is used.

## P1-D7 · Written answers cite at the end of each sentence

A sentence is kept only if it ends with its markers. A marker in the middle is refused: code cannot tell
which words it covers. The Phase 3 writer's prompt must ask for this. P1-D8 limits what a writer may say.

## P1-D8 · The answer shows the book's own sentence

| Option | Verdict |
|---|---|
| **A. Show the book's whole sentence with its heading; the claim only points at it** | **Chosen by the user, 2026-12-10** |
| B. Keep showing the model's wording and add more rules | Rejected: the review got 110 of 113 aimed mistakes past the rules |

- The vet never reads the model's wording for a dose, species or warning.
- A writer may add only sentences that carry no risk and use the book's words in the same order.
- Neighbouring warnings and warning headings are shown too. If the code cannot show enough, it shows nothing.
- No dose is shown unless the question names the species and the source makes the drug clear.
- If a claim that warns could not be shown, no dose from that source is shown.

**What it asks of Phase 2:** passages must start and end at whole sentences, and each must carry the drug's
name as its section. Without the name, its doses are not shown.

## Assumptions

| ID | Assumption | If wrong |
|---|---|---|
| P1-A1 | Synthesis (P4) can be made to give a verbatim quote for each claim | The quote check rejects most claims; synthesis prompt or extraction changed |
| P1-A2 | PoC verified claims are close enough to real synthesis output to estimate false rejects | Calibration is redone on P4 output |
| P1-A3 | Formulary-style species headings ("Dogs:", "Cats:", "Dogs, Cats:") cover most dose passages | More scope rules, found through the false-reject review |

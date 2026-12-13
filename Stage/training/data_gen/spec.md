# Training data spec (P3-T05.1)

What the trained Gemma 4 E4B learns, where each example comes from, and what is kept out. The model learns
**behaviour, not facts** (P3-D7): at answer time every fact still comes from the passages the search finds,
and the verifier still decides what is shown.

## 1. What the model learns

The bake-off error analysis (`evals/reports/model_bakeoff.md`) gives the targets, biggest loss first:

| Behaviour | Why | Seen in the bake-off |
| --- | --- | --- |
| Reply with exactly `answerable`, `claims`, `conflict` | Any other shape gives no claims at all | 52 broken replies per model, mostly `conflict` left out |
| Use only passages that name the asked species; a dose only from such a passage | Otherwise the claim is refused | species_not_bound 45, species_not_in_source 35 (Gemma) |
| `text` is the `quote`, unchanged | Shortening drops "not", route, frequency | negation, route and frequency rejects |
| Say `"answerable": false` when the passages hold no answer | A wrong answer is worse than none | Gemma never refused on 159 questions |
| Put a disagreement between passages in `conflict` | The vet must see both | rare, but must not be lost |

Not taught: doses, drug facts, diagnoses. No target ever holds a fact that is not in that example's
passages.

## 2. Example shape

Input: `build_prompt(question, species, passages)` from `src/vetai/generation/`, exactly as at answer time,
prompt version 3. Target: one JSON reply that `read_reply` accepts. If the prompt version changes, the data is
rebuilt.

## 3. Where the examples come from

| Kind | Share | How it is made | Kept when |
| --- | --- | --- | --- |
| Answer | about 60% | A question written by template from a passage's section heading (for example "Contraindications" for a drug gives "When should {drug} not be used in a {species}?"). Wording varied with SNOMED CT and VeNom synonyms of the drug or disease. Passages from the Phase 2 search. The teacher writes the reply | `read_reply` accepts it and **every** claim passes `verify_claims` |
| Refusal | about 20% | The same questions paired with passages from another chapter, so the answer is not there | Built, not generated: `{"answerable": false, "claims": [], "conflict": null}`. A check confirms none of the passages holds the question's drug or disease name |
| Species | about 10% | A cat question with only dog passages, or the reverse; and dose questions with species "not given" | Built: refusal, or only the claims that name no dose and pass the verifier |
| Conflict | about 10% | Dose passages for the same drug and species from two books (BSAVA and Plumb's) that give different numbers | The teacher's reply passes the verifier and its `conflict` is not null |

**Teacher:** base Gemma 4 E4B (revision 4ecc2ba63b), prompt v3, greedy, run on Kaggle (free). Its licence,
Apache 2.0, allows training on its output. No PoC GPT answers are used (P3 ground rule 6).

**LOINC** terms are used only for lab-test question wording (for example "What does a high {test} mean in a
dog?"), never as answers.

## 4. What is kept out (the leak check)

Every page that `used_pages()` in `scripts/sample_gate.py` returns, plus the Phase 3 test pages, each with 2
pages either side:
- the 30 Phase 3 test questions' pages (`%LOCALAPPDATA%\vetai\evals\p3_gate\`);
- the Phase 2 gate pages;
- the PoC claim pages, dev and held out;
- the 953 frozen dev passages, so the 159 dev questions stay a fair before-and-after measure.

No PoC test question (`evals/datasets/seen_questions.json`), Phase 2 gate question or Phase 3 test question
text goes in, checked by hash after normalising. P3-T05.2's test plants a test page and checks that the
filter finds it.

## 5. Splits and size

- Split by book and chapter group (the same grouping as `vetai.evaluation.claim_sets`): 90% train, 10%
  validation. No chapter is in both.
- Duplicates are removed by question text and passage set.
- Aim: about 2,000 kept examples. With about 70% of teacher replies passing, that needs about 1,800 answer
  prompts on Kaggle. At about 25 seconds each that is about 12 GPU hours unbatched, or about 3 hours with
  batch 8. Kaggle's free GPU quota is about 30 hours a week, so the teacher run is batched.

## 6. Where the data lives

Built on this laptop under `%LOCALAPPDATA%\vetai\training\p3\`, and sent to Kaggle only as a private
dataset (P3-D2). Never in git. `training/data_gen/dataset_card.md` (P3-T05.2) holds counts, hashes and the
split, not text.

## 7. Open points

- A vet should look at a sample of 50 (P3-T05.3). Blocked until a vet is named (VET-1).
- Training libraries (`transformers`, `peft`, `trl`) are installed only on Kaggle, and only after the
  user's yes (P3-D4).

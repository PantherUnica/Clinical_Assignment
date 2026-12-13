# Model bake-off and error analysis (P3-T03.3, P3-T04.1)

**Date:** 2026-12-13. Counts and ids only; no book text.

## Setup

- **Questions:** 159 dev questions, each with its frozen top passages. That is 953 passages in all, with
  sha256 `b589741d…` (`assumptions.md`). Every model reads the same passages.
- **Where:** a Kaggle T4 in a private notebook (`training/kaggle/answer.py`).
  - Greedy decoding (temperature 0), with up to 1,024 new tokens.
  - fp16 weights, pinned by revision.
- **Scoring:** on the laptop, by `read_reply` and the deterministic verifier (`scripts/kaggle_run.py`).
- **Models:** two were run, not three. The user picked two (P3-T01.2). Exit test 1 asks for three models, so
  this gap is recorded here.

| Model | Revision |
| --- | --- |
| Qwen/Qwen3.5-4B | 851bf6e806 |
| google/gemma-4-E4B-it | 4ecc2ba63b |

## Results with prompt v2 (as run, species "not given")

| | Qwen3.5 4B | Gemma 4 E4B |
| --- | ---: | ---: |
| Questions answered from a required book | 31 | **44** |
| Claims verified | 119 of 209 (57%) | **161 of 230 (70%)** |
| Said "no answer" | 43 | 0 |
| Unreadable replies | 52 | 52 |
| Seconds per question | 21.3 | 24.8 |

**Decision P3-D9:** Gemma goes forward and Qwen is dropped.

## Why answers were lost (`scripts/bakeoff_errors.py`)

### 1. Unreadable replies: 52 for each model

| Cause | Qwen | Gemma |
| --- | ---: | ---: |
| `"conflict"` field left out, and the claims were otherwise well formed | 41 | 36 |
| `"conflict"` left out, with no claims | 7 | 13 |
| `"conflict"` given as something other than text | 0 | 2 |
| Not JSON | 4 | 1 |

The models dropped `"conflict"` when there was no conflict. The reader stays strict: a reply that is only half
read could lose the warning that matters. **The fix is in the prompt (v3):** the reply must always include all
three fields, with `"conflict": null` when there is none.

### 2. Claims rejected by the verifier

These were re-scored with each question's own species. A species is used only when the question names exactly
one animal. 81 of the 159 questions do; the other 78 name none or several. The species was not in the v2
prompt, so this re-scoring is stricter than the run itself.

| Reason | Qwen | Gemma | Cause |
| --- | ---: | ---: | --- |
| `species_not_bound` | 42 | 45 | A dose claim on a question with no single species. Correct: no dose without a confirmed species |
| `species_not_in_source` | 35 | 35 | The passage does not name the asked species |
| `negation_mismatch` | 15 | 7 | The claim shortened the quote and lost a "not" |
| `frequency_not_in_quote` / `route_not_in_quote` | 16 | 24 | Shortening lost how often or how a drug is given |
| `quote_not_found` | 12 | 10 | The quote was not copied exactly |
| `added_content`, `qualifier_dropped`, `dose_not_bound`, `species_mismatch`, `unreadable_number` | 28 | 9 | Words added, a condition dropped, or a dose for another animal |

**Fix (prompt v3):**

- The claim's text is the quote, copied unchanged.
- Passages that name the asked species come first.
- A dose must come from a passage that names the species.
- The species is now given in the prompt.

The verifier is unchanged.

### 3. Refusals

- **Qwen** refused 42 questions even though a book the question needs was among its passages. It is too
  careful.
- **Gemma** never refused. The dev set has no questions labelled "no answer", so wrong answers to such
  questions cannot be counted here. The 30 test questions will include some (P3-D5).

## Results with prompt v3 (Gemma only)

Run on 2026-12-13 on the same 159 questions and the same T4, now with each question's own species in the
prompt. The fair "before" is v2 re-scored with the species (section 2), not the v2 row above.

| Gemma 4 E4B | v2 re-scored | **v3** |
| --- | ---: | ---: |
| Questions answered from a required book | 42 | **52** |
| Claims verified | 128 of 230 (56%) | **210 of 368 (57%)** |
| Said "no answer" | 0 | 7 |
| Unreadable replies | 52 | **3** |
| Seconds per question | 24.8 | 34.6 |

Answers file sha256 `e13c59bd…`. The v2 answers are kept beside it, sha256 `b0d784c2…`.

**What v3 fixed:**

- Unreadable replies fell from 52 to 3. Two still left a claim's `quote` out, and one gave `conflict` as
  something other than text.
- Gemma now says "no answer" sometimes (7). All 7 had a required book among their passages, so they count
  as too careful, not as correct refusals.
- 82 more claims were verified, because the replies are now readable.

**What it did not fix: questions that name one animal.**

| v3, by question | Questions | Answered from a required book | Claims verified |
| --- | ---: | ---: | ---: |
| Names one animal | 81 | 17 (21%) | 66 of 172 (38%) |
| Names none or several | 78 | 35 (45%) | 144 of 196 (73%) |

On v2 re-scored, the same split was 16 and 45 of 119 for one animal, and 26 and 83 of 111 for the rest.

| Reject reason (v3) | Count | Cause |
| --- | ---: | --- |
| `species_not_bound` | 71 | A dose claim on a question with no single species. Correct: no dose without a species |
| `species_not_in_source` | 43 | The passage never names the asked animal, so the claim cannot be bound to it |
| `frequency_not_in_quote` / `route_not_in_quote` | 37 | Still shortening the quote |
| `quote_not_found` | 20 | The quote was not copied exactly |
| `negation_mismatch` | 12 | Lost a "not" |
| Others | 15 | `species_mismatch` 6, `dose_not_bound` 4, `qualifier_dropped` 2, `added_content` 2, `unreadable_number` 1 |

**Why this matters for the test.** 29 of the 30 test questions name one animal (P3-T03.2). On such
questions only 21% were answered from a required book. The target is 70% (P3-D5). The main block is not the
model: many passages (surgery and radiology chapters, for example) never write "dog" or "cat", so the verifier
rightly refuses to bind a claim to the asked animal. Training can teach the model to prefer passages that
name the animal and to copy quotes whole. It cannot make a passage name an animal.

**Options, for the user to choose (none loosen the verifier):**

1. The search prefers passages that name the asked animal when it picks the top passages. This changes
   Phase 2 retrieval, so it needs a re-check of search recall.
2. A chapter-level species: a passage in a chapter titled for one animal, such as "Disease in the Dog and
   Cat", counts as naming it. This changes the verifier's species source, so it is a verifier version change
   with its own safety tests. It is the carried item "species words and verifier version bump".
3. Accept the gap and report it. Training goes ahead on format, quotes and refusals.

**Update, 2026-12-13 late.** Option 1 was chosen and built: the search now puts passages naming the asked
animal first. On the 81 one-animal dev questions it kept required-book recall at 96% and raised the top-6
passages naming the animal from 415 to 442 of 486. That was already 85% before the change, so the passages
are not the main block. The verifier binds a claim's animal at clause level: the animal must be named in
the quoted sentence itself. In the one chat test all 6 passages named the dog, and none of the 5 quotes did.
The next choice is P3-D12 in `phases/phase_3_model/assumptions.md`.

## Verifier 2.4.0 and counting what is shown (2026-12-13, night)

Up to here, "claims verified" meant claims that passed the first check. A vet is shown only claims that
also pass the show rules (`book_words`). Counted that way, Gemma v3 on the same answers:

| Gemma v3 | Questions | Answered from a required book | Claims shown |
| --- | ---: | ---: | ---: |
| Names one animal, verifier 2.3.1 | 81 | 13 | 47 of 172 |
| Names one animal, verifier 2.4.0 | 81 | 15 | 71 of 172 |
| Names none or several, either version | 78 | 6 | 24 of 196 |

- 2.4.0 (P3-D12 C) shows a claim without a dose when its passage names the asked animal in its heading or
  text. Doses keep the old rule.
- Questions naming no animal lose most claims to the existing rule that withholds any passage with a
  number when no animal is given. That rule stays: no dose without a confirmed species.
- In all, 21 of 159 dev questions now show something from a required book. This is the honest baseline
  for training.

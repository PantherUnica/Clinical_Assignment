# Verifier measurements, Phase 1

2026-12-10. Case IDs and rates only; the claims contain book text and stay outside the repo.
Re-run with `scripts/eval_verifier.py` (the held-out set needs `--gate` and a log entry).

**What was measured.** "Good" claims are ones the PoC accepted, written by OpenAI models, with a quote
picked by code. No vet has checked them, so some are wrong and refusing them is right. "Wrong" claims are
good claims changed by code (a swapped species, number, unit, route, negation and so on). The rate of wrong
claims let through counts only changes to claims the verifier accepts, plus any change it accepted anyway.

> **Read this first.** "Wrong claims let through" understates the risk. Most wrong claims here hold a word
> or number the quote does not have, the easy case. On the harder test below, the verifier let 29% through.
> That is why the answer shows the book's own passage, never the claim (decision P1-D8).

## Results

| Set | Verifier | Good claims refused | Wrong claims let through |
|---|---|---:|---:|
| Synthetic safety set (98 cases) | 2.3.0 | 0 of 23 | 0 of 75 |
| Development | 2.3.0 | 44.6% (334 of 749) | 0.1% (1 of 803), and that one is true |
| Development, **harder**: parts of the same quote swapped | 2.3.0 | - | **28.8% (21 of 73)**, some true by chance |
| **Held-out, scored once** | **2.1.0** | **40.5% (150 of 370)** | **0.9% (4 of 469)** |

- The one development case, `poc-0072:species_swapped`, is not an error: the book gives that dose for both
  species.
- The four held-out cases are `poc-0047`, `poc-0756`, `poc-0951` (negation added) and `poc-0251` (negation
  removed). **They have not been read**, because that would spoil the set. Later versions have not been
  scored on it.

## How often the book's passage can be shown, whole (development)

| Result for a good claim | Claims of 749 |
|---|---:|
| **Whole passage shown** | **44 (6%)** |
| Refused by the verifier | 334 |
| Withheld: a dose claim without its drug in its fields | 65 |
| Withheld: a number, but no species asked or named | 149 |
| Withheld: starts or ends mid-sentence, or too long | 153 |
| Withheld: bracketed numbers like [2] | 4 |

Most of what is withheld is doses, because the PoC's passages do not carry the drug's name. Phase 2 must add
it. Claims are asked about the species they name.

## Before and after, on the development set

| Verifier | Good claims refused | Changed claims accepted, of all 1,743 made |
|---|---:|---:|
| 2.0.0 (start of this work) | 32.6% (244) | 133 |
| 2.2.0 | 43.9% (329) | 1 |

## The word-match threshold

The share of a claim's words that must be in its quote. Chosen on the development set (verifier 2.1.0).

| Threshold | Good claims refused | Wrong claims let through |
|---:|---:|---:|
| 0.60 | 233 of 749 | 121 |
| 0.75 | 250 of 749 | 106 |
| 0.90 | 311 of 749 | 40 |
| 0.95 | 328 of 749 | 3 |
| **1.00** | **329 of 749** | **1** |

**Chosen: 1.00.** Below it, one changed word ("increases" for "decreases") gets through.

## Why good claims are refused (development; a claim can have several reasons)

| Reason | Claims |
|---|---:|
| A word that is not in the quote | 167 |
| A dose with no species, or a species that cannot be tied to it | 105 |
| Words or a second dose that may belong to another dose | 64 |
| A limiting word dropped ("only", "up to", "loading", "toxic") | 48 |
| Negation unclear | 46 |
| Route / frequency not tied to the dose | 29 / 16 |
| Other | 16 |

I read 40 refusals chosen at random. By my reading about 14 were right to refuse (mostly doses that name no
species) and about 25 were fair rewordings; one was a bug, now fixed. This is not a vet's reading (P1-T09.2).

**What it means for Phase 4.** The step that writes claims must stay close to the book's words, name the
species in every dose, and state one dose per claim. Then far fewer good claims should be refused.

## Same result every time

Two runs in separate processes with different Python hash seeds gave the same verdict hashes: development
`c5e3d3f156f5`, changed claims `100bcec2888c`. CI repeats this on the synthetic set.

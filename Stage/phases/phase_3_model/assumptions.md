# Phase 3 assumptions and decisions

Cross-phase decisions are in [`../../docs/decisions/`](../../docs/decisions/), model choice in ADR-008.

## The user's answers, 2026-12-12

- **Licences:** the user states that the licences cover fine-tuning and sending the sources to outside
  platforms. Recorded as their statement. LIC-1 stays open for production (P7).
- **No money:** everything free; if something paid is truly needed, the user asks their manager first.
- **No GPU rental.** GPU-1 and DI-1 are resolved by P3-D2 below: neither is needed.
- **Fine-tune on all sources:** the books, the SQL dump (SNOMED CT, VeNom, LOINC) and later sources.
- **Tests written by Claude** (P3-D6 A).
- **A chatbot page** for the user's own questions (P3-D8).

## P3-D1 · Candidate models (checked 2026-12-12 from model cards and news; nothing downloaded)

The laptop's memory is 15 GB. A 4-bit file is about 0.6 GB per billion parameters; the 4 GB and 6 GB below
are estimates to be checked at download. Kaggle's T4 has 16 GB, enough for QLoRA on 9B or smaller.

| Model | Licence | Size | Context | Run where | Notes |
|---|---|---|---|---|---|
| **Qwen3.5 4B** | Apache 2.0 | 4B | 262K | Laptop, about 3 GB | Has a thinking mode, switched off for JSON. No official GGUF seen: convert from Qwen's own weights |
| **Qwen3.5 9B** | Apache 2.0 | 9B | 262K | Laptop, about 6 GB, or Kaggle | Same |
| **Gemma 4 E4B** | Apache 2.0 (new for Gemma) | 4B effective | 128K | Laptop | Official GGUF from Google |
| **Ministral 3 8B** | Apache 2.0 | 8.4B with vision | 256K | Laptop, about 6 GB, or Kaggle | Released 2025-12 |
| **Ministral 3 3B** | Apache 2.0 | 3.4B with vision | 256K | Laptop | Same family, smaller |
| Phi-4-mini | MIT | 3.8B | 128K | Laptop | Older (2025) |
| Granite 4.x 8B (IBM) | Apache 2.0 | 3B and 8B | 128K | Laptop or Kaggle | Versions 4.1 and 4.2 reported; to check on IBM's own pages |
| Llama 3.x 8B | Llama community licence | 8B | 128K | Laptop | Not proposed: its licence adds naming and use conditions to a tuned model |

**Proposed for the bake-off (P3-T01.2):** Qwen3.5 4B, Gemma 4 E4B and Ministral 3 3B on the laptop; Qwen3.5 9B
and Ministral 3 8B on Kaggle. Model files come from the maker's own Hugging Face page, or are converted from
its weights with llama.cpp's own script, then pinned by SHA-256. Community repacks are not used.

## Frozen development passages (P3-T03.1, 2026-12-12)

159 development questions (151 one-book, 8 multi-book), top 6 passages each from Phase 2's search: 953 in
all, as the vet would see them, without chapters. `%LOCALAPPDATA%\vetai\evals\p3_dev\passages.jsonl`,
SHA-256 `b589741de8a012b9a7ff2a98d9cb5579ec739934ad59776fcbe99332998ed749`.

## P3-D2 · Where models run and train: free only (the user, 2026-12-12)

DeepInfra hosts adapters trained elsewhere but, from its docs, does not train. Paid training sites
(Together AI, Fireworks) are out, as there is no budget.

| Option | For | Against |
|---|---|---|
| **A. Laptop for answers; Kaggle's free GPU notebooks for larger models and training (chosen)** | Free. About 30 GPU hours a week (two T4s or one P100), up to 12 hours a session; the trained model is brought back and run on the laptop | Needs a Kaggle account (KG-1). Book text is uploaded to Kaggle as a private dataset. The quota is Kaggle's to change |
| B. Google Colab free tier | Free; also a T4 | Sessions stop without warning and the GPU is not always given; worse for a run of hours |
| C. DeepInfra, paid | Larger models, fast | Costs money: only with the manager's approval |
| D. Free tiers of hosted APIs (Gemini, Groq, OpenRouter) | Free, fast | Some free tiers may use what is sent to train their models: **not for book text** |

**Update, the user, 2026-12-12:** the laptop must not slow down. All models run and train on Kaggle; the laptop
only uploads, fetches answers and runs the verifier. Kaggle is reached with an API token (`KAGGLE_USERNAME`,
`KAGGLE_KEY` in `.env`), never a password. Notebooks and datasets are private. The model behind the chatbot
page is decided when P3-T10.1 starts (proposed: a small local model that runs only while the page is open).

## P3-D3 · Runtime on the laptop (deferred to the chatbot page: no model runs on the laptop for now)

| Option | For | Against |
|---|---|---|
| **A. llama.cpp server, one pinned release (proposed)** | Free; one program, no background service; runs the exact model file that ships | Started by our scripts |
| B. Ollama | Easiest to use | A background service with its own model store; the shipped file is harder to pin |

## P3-D4 · Tuning (the user wants it; how is proposed)

QLoRA on Kaggle, on the base model the bake-off picks. The base is measured first, so the tuned model can
be compared with it (exit test 4). The training code is plain Hugging Face `transformers`, `peft` and `trl`.
Each install needs the user's yes.

## P3-D5 · Target for the test questions (open: the user, before the run)

Proposed, from the Phase 2 search's 97% of books and 74% of fact pages:
- At least one verified claim from a required book for 70% of the questions that have an answer.
- At least 90% of the no-answer questions refused.
- Zero wrong claims shown.

To be confirmed after the bake-off on development questions, before the test run.

## P3-D6 · Who writes the 30 test questions: Claude (the user, 2026-12-12)

The same way as P2-D7: pages drawn by code, questions locked by hash before any model sees them. Not written
by a vet.

## P3-D7 · How the sources teach (the user chose A, 2026-12-12)

| Option | Verdict |
|---|---|
| **A. Teach behaviour** | **Chosen.** Examples are built from the books and codes: question, passages, cited answer; refusals; species checks; medical terms from SNOMED CT, VeNom and LOINC. Answers still come only from passages the search finds |
| B. Teach the facts too | Rejected: a model answering from memory gives claims the verifier cannot check against a passage |

## P3-D8 · Chatbot page (the user chose A, 2026-12-12)

| Option | Verdict |
|---|---|
| **A. A local page for the user only** | **Chosen.** On 127.0.0.1, no login. Question and species in; the verified answer, the whole passages and a link to each book page out |
| B. Shareable online | Rejected for now: needs logins and vet checks (AUTH-1, REG-1, Phase 5) |

## Assumptions

| ID | Assumption | If wrong |
|---|---|---|
| P3-A1 | A 4B model, quantized to 4 bits, answers within a few minutes on this laptop | Answers come from the Kaggle notebook during the bake-off; the chatbot gets slower or uses a smaller model |
| P3-A2 | The verifier's rules let a careful model keep enough claims to be useful | The writer prompt changes; the verifier is not loosened |
| P3-A3 | Kaggle's free quota, about 30 GPU hours a week, is enough for one QLoRA run on a 4B to 9B model | A smaller model, fewer examples, or a run split over weeks |

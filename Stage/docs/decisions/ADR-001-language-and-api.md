# ADR-001 · Language, packaging and API framework

**Status:** Proposed (2026-11-29). **PRD items:** OQ-8 (API contracts), NFR-010 (swappable parts).

## Context
The PoC is Python. The machine-learning tools we need later (embeddings, re-rankers, fine-tuning with
QLoRA, vLLM serving) are Python-first. The laptop has Python 3.14, which many ML packages do not support yet.

## Options
| Option | For | Against |
|---|---|---|
| **Python 3.12 + uv + FastAPI + Pydantic** | Widest ML package support; typed contracts with validation; uv installs its own Python and keeps one lock file | Two Python versions on the machine |
| Python 3.14 + pip | Already installed | Many ML wheels missing; no lock file |
| Poetry or conda | Mature | Slower; conda environments are large |
| TypeScript backend + Python ML service | Strong web stack | Two languages and a network hop for every query |

## Choice
Python 3.12 managed by uv; FastAPI for HTTP; Pydantic v2 for every contract; mypy strict; ruff; pytest.
The virtual environment lives outside OneDrive at `%LOCALAPPDATA%\vetai\venv`.

## Consequences
- Contracts are validated at every boundary, so an unsafe shape (a dose without a species) can be rejected
  at the type level.
- The API paths from the PRD stay `PROPOSED` until the user ratifies them (OQ-8).

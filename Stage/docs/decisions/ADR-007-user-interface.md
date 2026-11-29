# ADR-007 · User interface

**Status:** Proposed (2026-11-29). **PRD items:** UX-001..UX-010, FR-015, FR-016..018.

## Options
| Option | For | Against |
|---|---|---|
| Streamlit only (as in the PoC) | Fast to build | Hard to meet accessibility, login, review-before-save and production needs |
| **Streamlit for internal testing now; a React (TypeScript) web app for the product in Phase 5** | Fast internal feedback; a proper product UI later | Two UIs for a while |
| Server-rendered pages (HTMX) | One language | Weaker for rich citation viewers |

## Choice
Streamlit for internal test screens in Phases 1 to 4; a React web app in Phase 5, designed against the
PRD UX requirements.

## Consequences
- The API contract (ADR-001) is the only thing either UI depends on.

# Open decisions

Every decision the PRD leaves open, plus those this build added. None may be silently assumed (Master
PRD §J). **Owner** is who decides: `User`, `Claude` (proposes, the user accepts), `Vet`, `Legal`, or
`UNASSIGNED`. **Needed by** is the first phase that cannot finish without it.

Source keys: D = Validation and Baseline §10; OQ = PRD §22; SD = Security §8; VD = AI/ML §10.5;
PD = Production plan §9.8; UD = Master PRD §J; C = Validation corrections §11; ST = added by Stage.

## Blocking build

| ID | Decision | Owner | Needed by | Current proposal |
|---|---|---|---|---|
| D-1 | DAT routing mechanism (rules or learned) | Claude, User accepts | P4 | Rules (ADR-005) |
| D-2 / OQ-2 | Embedding and re-ranker models | Claude, by measurement | P2 | Candidates in ADR-008 |
| D-3 / OQ-3 | Vector database | User | P2 | pgvector in Postgres (ADR-002) |
| D-4 / OQ-4 | Textbook store engine | User | P2 | **Decided 2026-12-11:** graph first, passages as fallback (ADR-004) |
| D-5 / OQ-5 | Pharmacology database and data source | User, Vet, Legal | P2 | Postgres table built from formularies, every row vet-reviewed; source licence open |
| D-7 / OQ-1 | Foundation (answer) model | Claude, by measurement | P3 | Bake-off then fine-tune (ADR-008) |
| OQ-6 | Orchestration runtime | User | P4 | Own asyncio runtime (ADR-005) |
| OQ-7 | Cloud or hosting target | User | P7 | Undecided; laptop now, GPU machine later |
| OQ-8 | Exact API paths and fields | User | P5 | PRD `PROPOSED` paths kept |
| D-11 / OQ-11 | Source licences and refresh cadence | Legal, User | P7 (prototype may continue) | See `licences.md` |
| SD-1 | Login mechanism and session policy | UNASSIGNED | P5 | OIDC with JWT (PRD proposal) |
| SD-2 | How vets are verified as credentialed | UNASSIGNED | P5 | Undecided |
| SD-3 | Role and permission model | User | P5 | Vet only for MVP (UD-1) |

## Blocking a gate

| ID | Decision | Owner | Needed by | Current proposal |
|---|---|---|---|---|
| VD-1 / OQ-13 | Number targets: faithfulness gate, latency, availability, coverage | User, Vet | P6 | Measure baselines in P1 to P3 first |
| VD-2 | Vet panel size and case volumes per species and specialty | User | P6 (P1 for first cases) | At least one vet from P1; two for P6 |
| VD-3 / SD-8 | Validation and pilot data: synthetic or de-identified | User, Legal | P6 | Synthetic only until decided |
| VD-4 / D-4 (intent) | Vague clinical question: ask the vet, or answer with low confidence | User | P4 | Ask when the question cannot be routed; otherwise answer and flag |
| VD-5 / SD-9 | Harm severity scale (what is "critical") | Vet, User | P1 (for test labels) | Draft from the PRD rubric, vet to confirm |
| VD-6 | How much re-evaluation runs automatically on a change | Claude, User accepts | P1 | Safety set on every change; full evals on answer-path changes |
| D-9 / OQ-9 | V1 specialist | User | P4 | Internal Medicine |
| D-2 (threshold) | Species-confidence level that triggers a question | Claude, by measurement | P4 | Set on the development set |
| D-3 (values) | Timeout and quorum for child agents | Claude, by measurement | P4 | Set from measured latency |
| D-5 (values) | Confidence level that shows "limited evidence" | Claude, Vet | P4 | Set on the development set |
| D-6 | Scope guardrail method | Claude | P4 | Rules plus a small classifier, both tested |

## Blocking production only

| ID | Decision | Owner | Needed by |
|---|---|---|---|
| D-10 / OQ-10 / SD-6 | Regulatory classification and jurisdictions | Legal | P7 |
| SD-4 | Encryption at rest; secret rotation | User | P7 |
| SD-5 | Retention periods, deletion cascade, data residency | Legal, User | P7 |
| SD-7 | Audit retention and external tamper-proof copy | User | P7 |
| SD-10 / PD-3 | Incident response times and owners | User | P7 |
| PD-1 | Deployment method (canary, blue-green) | User | P7 |
| PD-2 | Monitoring thresholds and alerts | User | P7 |
| PD-4 | Review meeting cadence | User | P7 |
| PD-5 | Knowledge refresh cadence | User | P7 |
| PD-6 | Incident disclosure duties | Legal | P7 |
| PD-7 | Named owners for each monitoring layer | User | P7 |
| OQ-12 | Accessibility standard (WCAG level) | User | P5 |
| OQ-14 | How far images and reports are interpreted | User | FUTURE (V1: attached only) |

## User scope

| ID | Decision | Owner | Needed by | Current proposal |
|---|---|---|---|---|
| UD-1 | Whether vet nurses, technicians and students may use the product | User | P5 | Vets only for MVP |
| ST-2 | Species covered in V1 | User, Vet | P1 (test design) | Dogs and cats only (assumption A-1) |

## PRD corrections still open (C-5 to C-9) and Stage changes

| ID | Item | Owner | Needed by |
|---|---|---|---|
| C-5 | Specialist disagreement handled as conflicting evidence | Claude (implements), User approves wording | P4 |
| C-6 | Explicit fail-closed rule in the flow spec | Claude, User approves | P1 |
| C-7 | Record the intent-ambiguity decision (VD-4) | User | P4 |
| C-8 | Citation shows its source date | Claude | P5 |
| C-9 | Add PRD lines for degradation policy, SOAP edit record, image attach-only | User | P4 |
| ST-1 | Closed 2026-12-11. The user chose a graph first with passages as the fallback, as the PRD says (ADR-004) | User | P2 |
| ST-3 | Audit failure blocks the answer (ADR-009, assumption A-7) | User | P0 end |
| ST-4 | Accept or change ADR-001 to ADR-007 and ADR-009 | User | P0 end |
| ST-5 | Pin the CI actions (`actions/checkout`, `astral-sh/setup-uv`) to full commit SHAs. Needs a GitHub lookup, which Claude may only do with the user's OK | User | Before CI gates a release |
| ST-6 | Where to record the audit head hash between checks (external anchor) until HMAC or write-once storage exists (SD-7) | User | P5 (before pilot) |
| ST-7 | Remove the OneDrive version history of the old `Stage/.env` (passwords already rotated, so low risk) | User | Any time |

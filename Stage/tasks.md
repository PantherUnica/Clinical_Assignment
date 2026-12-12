# Stage tasks: phases and blockers

Task-level status lives in each phase's `tasks.md`. This file holds only phase status and the blockers
that cross phases. `python plot.py` reads both tables below. Keep the column layout unchanged.

## Phases

| Phase | Name | Folder | Status | Exit test |
|---|---|---|---|---|
| P0 | Foundation | phases/phase_0_foundation | VERIFIED | Stack starts with one command; checks pass; stub query answered and reconstructed from audit |
| P1 | Trust core and evaluation | phases/phase_1_trust_core | VERIFIED | Every adversarial claim rejected; identical verdicts on repeat; error rates reported |
| P2 | Knowledge foundation | phases/phase_2_knowledge | VERIFIED | Retrieval finds 95% of required books on 30 new questions (97%); every passage opens to its page; no unreviewed drug row served |
| P3 | Local model and fine-tuning | phases/phase_3_model | IN_PROGRESS | Written comparison; tuned model ships only if it beats its base with zero safety failures |
| P4 | Clinical intelligence | phases/phase_4_clinical | TODO | Cat kidney disease flow runs end to end; safety scenarios S-1 to S-10 pass |
| P5 | Product | phases/phase_5_product | TODO | Login to saved SOAP note on synthetic patients; security tests pass |
| P6 | Validation and sandbox | phases/phase_6_validation | TODO | Agreed bars met; zero critical errors; signed off |
| P7 | Pilot and production | phases/phase_7_pilot | TODO | Pilot with no critical safety incident; joint sign-off |

## Blockers (need a person, money or a decision)

| ID | Blocker | Owner | Needed by | Status |
|---|---|---|---|---|
| VET-1 | A veterinarian (ideally two) to write and review test cases, drug rows and answers | UNASSIGNED | P1 | OPEN |
| LIC-1 | Licences for the books (replace the PDFDrive and VetBooks.ir copies), SNOMED CT, VeNom, LOINC and the drug source | UNASSIGNED | P7 | OPEN |
| GPU-1 | A GPU machine or rental budget (at least 16 GB of video memory) for fine-tuning | User | P3 | RESOLVED |
| DI-1 | DeepInfra account with a spending cap of about $5 to $10, key placed in `%LOCALAPPDATA%\vetai\.env` | User | P3 | RESOLVED |
| KG-1 | A Kaggle account with a verified phone, for its free GPU notebooks; its key placed in `%LOCALAPPDATA%\vetai\.env` or the repo-root `.env` (git-ignored) | User | P3 | RESOLVED |
| THR-1 | Number targets: faithfulness, latency, availability (measured baselines come first) | User | P6 | OPEN |
| REG-1 | Regulatory scope, data retention and hosting location | UNASSIGNED | P5 | OPEN |
| AUTH-1 | Login method and how vets are verified as credentialed | UNASSIGNED | P5 | OPEN |

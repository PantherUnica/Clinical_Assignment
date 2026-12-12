# Licence register

Every source, model, service and software package the project uses or plans to use, with what we know
about its licence. Blocker **LIC-1** in [`../tasks.md`](../tasks.md) covers getting these cleared.

## The rule (from [`../../ground_rules.md`](../../ground_rules.md) §5)

- The current book PDFs are **not cleared for product use**. Several come from unlicensed sites.
- They may be used **for internal prototyping only**.
- **Nothing derived from them leaves the team** (indexes, datasets, fine-tuned weights) until its licence
  is confirmed in this file.
- Every ingested source records its licence and date.

**This register is not legal advice.** "Terms known" means what the team understood when it was written.
It comes mostly from the team's source shortlist (`Data_Sources/Data_Sources_for_RAG_UPDATED.xlsx`, terms
as understood on 2026-09-30, which may have changed since). Every entry is **to be confirmed by legal**.

## Status values

| Status | Meaning |
|---|---|
| `CLEARED` | Written proof of a licence covering our use is on file, and legal has confirmed it. **No row has this status today.** |
| `NOT CLEARED` | We hold or use it now, and no proof of a licence is on file. |
| `UNKNOWN` | Not in use yet, or its terms have not been looked at yet. |

A row becomes `CLEARED` only when all of these hold: the proof is stored (a signed licence, a receipt plus
licence terms, or a written grant); legal confirms that it covers our uses (storage, retrieval, quoting
passages to vets, training if planned, commercial use); and the approver's name and the date are written
in the row.

## Books

These are the 18 entries in `PoC/books/library_manifest.json`: 17 books plus one skipped duplicate. File
paths are relative to `PoC/books/`. The PDFs were **not opened** for this register.

- All books are copyrighted. The team's shortlist says that ingesting textbooks needs publisher permission.
- Publisher names come from general knowledge of these titles. Each must be checked against the book's
  title page.
- A filename containing **"PDFDrive"** or **"VetBooks.ir"** names a PDF-sharing site. **Such a file is
  likely an unlicensed copy.** There are five: three PDFDrive and two VetBooks.ir.
- For the other files, where they came from is not recorded.

| Source | Type | File or access | Licence holder | Terms known | Commercial use allowed | Proof on file | Status |
|---|---|---|---|---|---|---|---|
| BSAVA Small Animal Formulary, 6th ed. | Formulary | `BSAVA_formulations_document.pdf` | BSAVA | Team notes: proprietary, BSAVA membership or subscription required. Filename does not match the book title; origin unknown | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Blackwell's Five-Minute Veterinary Consult: Canine and Feline, 6th ed. | Textbook | `Blackwell's Five-Minute Veterinary Consult - Canine and Feline .pdf` | Wiley-Blackwell (John Wiley & Sons) | Copyrighted; origin of file unknown | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Applied Pharmacology for Veterinary Technicians, 6th ed. | Textbook | `books_library/Applied Pharmacology for Veterinary Technicians, 6th Edition (1).pdf` | Elsevier | Copyrighted; origin of file unknown | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Blackwell's Five-Minute Veterinary Consult Clinical Companion: Small Animal Dermatology | Textbook | `books_library/Blackwell's Five-Minute Veterinary Consult Clinical Companion _ Small Animal Dermatology ( PDFDrive ).pdf` | Wiley-Blackwell (John Wiley & Sons) | **Filename contains "PDFDrive": likely an unlicensed copy.** Edition not recorded in the manifest | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Ettinger's Textbook of Veterinary Internal Medicine, 9th ed. | Textbook | `books_library/Ettinger’s Textbook of Veterinary Internal Medicine, 9th Edition.pdf` | Elsevier | Copyrighted; origin of file unknown | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Muller and Kirk's Small Animal Dermatology, 6th ed. | Textbook | `books_library/Muller and Kirk's Small Animal Dermatology, 6th Edition ( PDFDrive ).pdf` | Elsevier (Saunders imprint) | **Filename contains "PDFDrive": likely an unlicensed copy.** Scanned book (OCR on every page) | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Plumb's Veterinary Drug Handbook, 7th ed. | Formulary | `books_library/Plumbs Veterinary drug handbook.pdf` | Wiley-Blackwell (John Wiley & Sons) | Team notes: proprietary, commercial licence required. Origin of file unknown | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Radiography of the Dog and Cat: Guide to Making and Interpreting Radiographs, 2nd ed. | Textbook | `books_library/Radiography of the Dog and Cat Guide to Making and Interpreting Radiographs, 2nd Edition (VetBooks.ir).pdf` | Publisher not confirmed (check title page) | **Filename contains "VetBooks.ir": likely an unlicensed copy** | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Saunders Solutions in Veterinary Practice: Small Animal Dermatology, 1st ed. | Textbook | `books_library/Saunders Solutions in Veterinary Practice_ Small Animal Dermatology, 1e ( PDFDrive ).pdf` | Elsevier (Saunders imprint) | **Filename contains "PDFDrive": likely an unlicensed copy** | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Saunders Comprehensive Veterinary Dictionary, 5th ed. | Dictionary | `books_library/Saunders-Comprehensive-Veterinary-Dictionary-5th-Edition.pdf` | Elsevier (Saunders imprint) | Copyrighted; origin of file unknown | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Slatter's Fundamentals of Veterinary Ophthalmology, 6th ed. | Textbook | `books_library/Slatter's Fundamentals of Veterinary Ophthalmology, 6th Edition (VetBooks.ir).pdf` | Elsevier | **Filename contains "VetBooks.ir": likely an unlicensed copy** | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Small Animal Dermatology: A Color Atlas and Therapeutic Guide, 2nd ed. | Textbook | `books_library/Small Animal Dermatology_ A Color Atlas and Therapeutic Guide Second Edition.pdf` | Elsevier (Saunders imprint) | Copyrighted; origin of file unknown | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Small Animal Medical Differential Diagnosis: A Book of Lists, 2nd ed. | Textbook | `books_library/Small Animal Medical Differential Diagnosis - A Book of Lists,.pdf` | Elsevier (Saunders imprint) | Copyrighted; origin of file unknown | No licence held. To be confirmed by legal | None | NOT CLEARED |
| Small Animal Surgery (Fossum), 4th ed. | Textbook | `books_library/Small Animal Surgery.pdf` | Elsevier (Mosby imprint) | Copyrighted; origin of file unknown | No licence held. To be confirmed by legal | None | NOT CLEARED |
| The Merck Veterinary Manual, 11th ed. | Reference | `books_library/The-Merck-Veterinary-Manual-11th-Edition.pdf` | Merck & Co., Inc. | Team notes: free to read online, but copyrighted; ingestion needs publisher permission. Origin of file unknown | No licence held. To be confirmed by legal | None | NOT CLEARED |
| WSAVA List of Essential Medicines for Cats and Dogs (2020) | Guideline | `books_library/WSAVA_List_of_Essential_Medicines_for_Cats_and_Dogs_final.pdf` | WSAVA | Team notes (WSAVA guidelines in general): published for free clinical use; terms for commercial ingestion to be checked. Likely the simplest book to clear | Not confirmed. To be confirmed by legal | None | NOT CLEARED |
| Veterinary Drug Index 3 by WSAVA (duplicate) | Guideline | `books_library/Veterinary Drug Index 3 by WSAVA.pdf` | WSAVA | **Skipped, not indexed.** The manifest records it as a byte-identical copy of the WSAVA list above (both files are 682,436 bytes). Same terms as that file | Same as the WSAVA list | None | NOT CLEARED |
| Veterinary Vaccination Schedule | Guideline | `books_library/Veterinary Vaccination Schedule.pdf` | Unknown (no author or publisher recorded) | Nothing known. Origin of file unknown | Unknown. To be confirmed by legal | None | NOT CLEARED |

## Data made from the books

| Source | Type | File or access | Licence holder | Terms known | Commercial use allowed | Proof on file | Status |
|---|---|---|---|---|---|---|---|
| Everything derived from the books | Chunks, indexes, embeddings, backups, and later passages, training sets and weights | Now: `PoC/data/` (chunks, index, library; about 1.3 GB) and `PoC/backups/` (vector store and its zip; about 2.4 GB). Later: Stage passages, embeddings, training data and fine-tuned weights | Follows each source book | Carries every restriction of the books it came from. Must not leave the team (ground rules §5) | No, until the books are cleared | None | NOT CLEARED |

## Terminologies (in `SQL_Dump/`, read only)

The two dump files are `kb_snomed_backup_20260609_100806.sql` (about 16 GB) and
`venom_loinc_codes_backup_20260610_114941.sql` (about 122 MB). Row counts come from finding F3. Who
obtained this data, under which licence, and which release version it is, are **not recorded**.

| Source | Type | File or access | Licence holder | Terms known | Commercial use allowed | Proof on file | Status |
|---|---|---|---|---|---|---|---|
| SNOMED CT | Clinical terminology | `kb_snomed_backup_20260609_100806.sql` (562,815 concepts). Release version unknown | SNOMED International, licensed through a National Release Centre in member countries | Team notes: free in member countries for many uses, otherwise a paid affiliate licence. Depends on the country of use. Flagged as a real licensing gate (D-11) | Depends on country and licence type. To be confirmed by legal | None | NOT CLEARED |
| VeNom codes | Veterinary terminology | `SQL_Dump/`: 6,405 rows in `standards.venom`, 11,055 staging terms, 9,475 stored embeddings. Which dump holds which table is checked in P2-T05 | VeNom Coding Group | Team notes: obtained by request under a VeNom Coding Group agreement; free for clinical and academic use | Not confirmed; team notes flag commercial terms as unconfirmed. To be confirmed by legal | None | NOT CLEARED |
| LOINC | Lab test codes | 96,241 codes, present in both dumps | Regenstrief Institute | Team notes: free with registration and acceptance of the LOINC licence; redistribution terms apply | Team notes say free to use; redistribution terms to be confirmed by legal | None; no registration recorded | NOT CLEARED |

## Literature and drug data (not yet in use)

| Source | Type | File or access | Licence holder | Terms known | Commercial use allowed | Proof on file | Status |
|---|---|---|---|---|---|---|---|
| PubMed Central (planned, P2-T06) | Research articles | Not ingested. Planned: NCBI E-utilities and the PMC Open Access bulk download | Each article's copyright holder; the licence is set per article | Team notes: mixed Creative Commons. Articles with commercial-use licences (such as CC BY) must be kept apart from non-commercial or no-derivatives ones (CC BY-NC, CC BY-ND). Store the licence per article | Only for articles whose licence allows it; filter at ingestion. To be confirmed by legal | Not applicable yet | UNKNOWN |
| Pharmacology dosing source (D-5, not chosen) | Drug data | None. The `kb.drug_*` dose, interaction and contraindication tables are empty (F2) | To be chosen. Candidates in team notes include a Plumb's subscription and the BSAVA library, both paid | Team notes: no strong open species-dosing source exists; likely paid | To be confirmed once a source is chosen | None | UNKNOWN |

The shortlist lists 38 candidate sources in total. The others are not in use. Each gets a row here when a
phase plans to ingest it.

## Model services and models

An open-weight model is one whose weights can be downloaded and run locally.

| Source | Type | File or access | Licence holder | Terms known | Commercial use allowed | Proof on file | Status |
|---|---|---|---|---|---|---|---|
| DeepInfra | Outside model service (paid API), for comparison tests only | Not set up. Blocker DI-1: account with a spending cap, key in `%LOCALAPPDATA%\vetai\.env` | DeepInfra | Paid: add a card or pre-pay (F7). Data retention, logging and any use of inputs for training **not yet reviewed**. Each hosted model also has its own licence | To be confirmed by legal | None; terms not yet read | UNKNOWN |
| OpenAI (used by the PoC only) | Outside model service | PoC `config.py` defaults to `text-embedding-3-small` for embeddings. PoC evaluation scripts call `gpt-5.5`, `gpt-5-mini` and `gpt-4o-mini` with retrieved book passages. Not used in Stage | OpenAI | Service terms not reviewed. Book passages were already sent in PoC runs | To be confirmed by legal | None | UNKNOWN |
| Open-weight language models (Phase 3) | Local model for writing answers | Candidates chosen in P3-T01 | Each model's publisher | To be filled in Phase 3. Licences vary: some limit use, user numbers, or training on outputs | To be filled in Phase 3 | None | UNKNOWN |
| Entailment model for the verifier (Phase 1) | Local model that checks whether a passage supports a sentence | Chosen in P1-T05, with a pinned version | Model publisher | To be filled in Phase 1 | To be filled in Phase 1 | None | UNKNOWN |
| Embedding and re-ranking models (Phase 2) | Local models for search | `BAAI/bge-base-en-v1.5`, in use since 2026-12-11, stored in `%LOCALAPPDATA%\vetai\models` | BAAI | MIT, by its model card. No re-ranker is used | MIT allows it. To be confirmed by legal | None | NOT CLEARED |
| Teacher model for training data (Phase 3) | Model used to write training examples | Chosen in P3-T05 | Model publisher or provider | Its terms must allow its outputs to be used to train another model | To be filled in Phase 3 | None | UNKNOWN |

## Software

**Check all software again at release.** The package list grows as phases add packages.

| Source | Type | File or access | Licence holder | Terms known | Commercial use allowed | Proof on file | Status |
|---|---|---|---|---|---|---|---|
| Stage Python packages | Open-source software | `Stage/uv.lock` (PyMuPDF, AGPL, is a development tool only; since 2026-12-12 also `kaggle` 2.2.5, Apache-2.0, and its dependencies, a development tool for Kaggle notebooks), installed in `%LOCALAPPDATA%\vetai\venv` | Each package's authors | Licences declared in installed package metadata, read on 2026-11-29: most are MIT, BSD or Apache-2.0. `typing_extensions` is PSF-2.0. `certifi` and `pathspec` are MPL-2.0. `psycopg` and `psycopg-binary` are LGPL-3.0-only, and the binary bundles compiled C libraries (such as libpq) that have their own licences. LGPL and MPL add conditions when software is distributed | Open source. The LGPL and MPL conditions are to be confirmed by legal | Package metadata only | UNKNOWN |
| PoC Python packages | Open-source software | `PoC/requirements.txt`: openai, tiktoken, pymupdf, chromadb, streamlit, python-dotenv, numpy, jupyter, pytesseract, pillow | Each package's authors | Not checked from metadata. PyMuPDF is commonly published under AGPL-3.0 or a paid commercial licence from Artifex. That matters if Stage reuses the PoC's PDF extraction code | To be confirmed by legal before any of them ship | None | UNKNOWN |
| Database and tools | Open-source software | PostgreSQL 16 with pgvector (Docker image, planned in P0-T04.1); Tesseract OCR (not installed, F8); uv | Each project | Not yet checked | To be checked at release | None | UNKNOWN |

## What must happen before release

- [ ] Name an owner for LIC-1 and a legal reviewer. Both are unassigned today.
- [ ] Buy or license every book, with written terms that cover storage, retrieval, quoting passages to
      vets, and training if planned. The five PDFDrive and VetBooks.ir files come first.
- [ ] Replace the current PDFs with the licensed copies. Re-ingest and re-run the evaluations (editions and
      page numbers may change). Removing the old copies and everything made from them is the user's call.
- [ ] Remake every derived item that is meant to ship (passages, embeddings, training data, fine-tuned
      weights) from licensed sources only.
- [ ] SNOMED CT: get a licence for the country of use (National Release Centre or SNOMED International),
      record the release version, and confirm commercial use.
- [ ] VeNom: get a written agreement with the VeNom Coding Group that covers commercial use.
- [ ] LOINC: register, accept the licence, record the release version, and confirm the redistribution
      terms (for example, showing codes to vets).
- [ ] Reload the terminology data from official licensed releases, or trace the dump's copies to one.
- [ ] PubMed Central: ingest only articles whose licence allows commercial use. Store each article's
      licence and date.
- [ ] Choose and license the pharmacology dosing source (D-5).
- [ ] For every model that ships (writer, embedder, re-ranker, entailment, fine-tuned weights), record its
      licence, version and any use limits. Confirm the base model's licence allows a fine-tuned version to
      be shipped, and the teacher model's terms allow training.
- [ ] DeepInfra: read the data-use terms before the first call. Record what PoC runs sent to OpenAI.
- [ ] Run a licence scan on all software and container images. Have legal confirm the LGPL, MPL and any
      AGPL conditions. Produce third-party notices.
- [ ] Check that every ingested source has its licence and date stored in the database (ground rules §5).
- [ ] Legal signs off this register. Each row moves to `CLEARED` only with stored proof, a named approver
      and a date.

# Ground rules for the whole repository

These rules apply to every person and every agent working anywhere in this repository.

**Order of authority:** the user's direct instruction, then this file, then `Stage/ground.md`, then the
phase `ground.md`, then a folder `ground.md`. A lower file may add or tighten a rule, never relax one.
What the product does is set by `PRD_Documents/MASTER_PRD.md`. Any change to that needs a recorded PRD
change (Master PRD §M), approved by the user.

## 1. Clinical safety (never relaxed, by anyone, for any reason)

1. **Retrieve and verify before writing.** The model writes only over evidence that was retrieved and
   passed the verification gate. The model is never treated as a source of facts.
2. **The vet decides.** The product presents evidence and options. It never states a diagnosis or
   prescription as its own decision.
3. **No dose without a confirmed species.** A drug and species pair with no data returns `no_data`.
   No dose is ever estimated, or borrowed from another species.
4. **Fail closed.** If the verifier, the safety layer or the audit log is unavailable, no answer is
   given. A clear error is returned instead.
5. **No record without review.** A SOAP note or any clinical record is saved only after a vet reviews it.
6. **Honest uncertainty.** Weak, conflicting or missing evidence is shown as such. Conflicts are shown
   with both sides cited, never silently resolved.
7. **Gates are not tuned to pass.** A threshold, test or safety check is never loosened to make a
   failing case pass. A failing safety test means the code is wrong until shown otherwise.

## 2. Honesty in reporting

- Report failures with the actual output. Never describe a failing or skipped test as passing.
- Say plainly what was not done, not checked, or only partly done.
- Never invent numbers, model names, sources, citations, page numbers or results. Label estimates as estimates.
- "Done" needs evidence: a test run, a file, an output. A sub-agent saying it finished is not evidence.

## 3. Ask the user first

Ask before doing any of these, and wait for a yes:

- installing software, or downloading packages, images or model weights;
- anything that costs money, or any call to an outside service (DeepInfra, Fireworks, OpenAI and others);
- sending book text, passages or any project data to an outside service;
- deleting, moving or overwriting files that the agent did not create in this task;
- changing product scope or behaviour, or editing anything in `PRD_Documents/`.

## 4. Git

- **Agents never commit, push, merge, rebase, tag or create branches.** At the end of a task or phase the
  agent prints the exact PowerShell commands for the user to run.
- One branch per phase, named `phase/<number>-<short-name>`, for example `phase/0-foundation`.
- Commit messages end with the attribution line the user has asked for.

## 5. Data, secrets and licences

- Never commit or upload books, extracted text, chunks, indexes, database dumps, model weights,
  datasets made from the books, or `.env` files.
- Never open, print or copy secrets. Keys live only in the local env file at `%LOCALAPPDATA%\vetai\.env`
  (outside OneDrive, so they are never synced to the cloud), never in code, logs or the repository.
- The running service holds only its own database password; admin passwords are used by setup scripts only.
- No real patient or client data outside a production environment. Development uses synthetic data only.
- The current book PDFs are **not cleared for product use** (several are from unlicensed sites).
  They may be used for internal prototyping only. Nothing derived from them (indexes, datasets,
  fine-tuned weights) leaves the team until licences are confirmed in `Stage/docs/licences.md`.
- Every ingested source records its licence and date.

## 6. Protected folders

- `PoC/` is the frozen baseline. Read it and copy from it. Never modify it.
- `PRD_Documents/` changes only through an approved PRD change.
- `SQL_Dump/` is read only.
- Large or generated files (virtual environments, model weights, database volumes, caches) live
  outside the OneDrive folder, because syncing them is slow and can corrupt them.

## 7. Code standards

- Typed Python, small modules, one job per module. Configuration comes from settings, not constants in code.
- Tests are written first for safety-critical code (verification, species and dose handling, fail-closed paths).
- No silent error handling: never catch an exception and carry on as if nothing happened.
- Text files are read and written as UTF-8.
- New dependencies are added only when the task needs them, and are recorded with the reason.

## 8. Writing

- Plain English. Short sentences. Explain a technical term the first time it is used.
- Documents say what is true now. Status lives in `tasks.md` only, so two files never disagree.

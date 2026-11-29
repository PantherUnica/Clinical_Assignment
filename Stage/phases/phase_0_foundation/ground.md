# Phase 0 ground rules

These add to [`../../../ground_rules.md`](../../../ground_rules.md) and [`../../ground.md`](../../ground.md).

1. **No clinical content in this phase.** No book text, model calls, embeddings or patient data. The stub
   query returns a fixed `no_evidence` response.
2. **Nothing leaves this machine.** The service and the database listen on `127.0.0.1` only, because
   there is no login yet.
3. **Installs are listed before they run.** Each install or image pull is named with its approximate size
   and waits for the user's approval.
4. **Large files stay out of OneDrive.** The virtual environment goes in `%LOCALAPPDATA%\vetai\`;
   database data lives in a Docker volume; backups go to `%LOCALAPPDATA%\vetai\backups\`.
5. **Minimal dependencies.** Only what Phase 0 needs: FastAPI, Pydantic, a Postgres driver, settings,
   and dev tools. Machine-learning packages wait for the phase that uses them.
6. **Safety-shaped from day one.** Contracts make unsafe states impossible to represent where they can
   (a dose without a species, an answer without citations), and audit failure blocks the answer.

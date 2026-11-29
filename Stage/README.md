# VetAI Stage

The shippable build of the VetAI clinical decision-support product. Start with [`CLAUDE.md`](CLAUDE.md)
for how work is organised, and [`docs/PLAN.md`](docs/PLAN.md) for the full phase plan.

## Setup (Windows, PowerShell)

Large files stay outside OneDrive: the virtual environment lives in `%LOCALAPPDATA%\vetai\venv`.

1. Install `uv` (Python package manager): `winget install --id astral-sh.uv -e`
2. Open a new terminal so `uv` is on PATH, then from this `Stage` folder:

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$env:LOCALAPPDATA\vetai\venv"
uv python install 3.12
uv sync
```

3. Start Docker Desktop.
4. Start everything with one command: `.\scripts\up.ps1`. The first time, it creates the env file at
   `%LOCALAPPDATA%\vetai\.env` (outside OneDrive, so passwords are never synced) with random database
   passwords, never printed and never committed.

If PowerShell blocks the scripts, run them as `powershell -ExecutionPolicy Bypass -File .\scripts\up.ps1`.

## Everyday commands

| Command | What it does |
|---|---|
| `.\scripts\up.ps1` | Starts the database, creates roles, runs migrations, checks the audit chain, starts the API on `http://127.0.0.1:8000` |
| `.\scripts\check.ps1` | Runs every check: repo hygiene, trackers, traceability, format, lint, types, all tests (`-NoDb` skips integration) |
| `.\scripts\serve.ps1` | Runs only the API (database already up) |
| `python plot.py` | Shows the build flow, status and next task (works without setup). `--product`, `--diagram`, `--check` |
| `python scripts/db.py setup / migrate / status / down` | Database roles and migrations |
| `python scripts/reconstruct.py <trace_id>` | Rebuilds one query from the audit trail and verifies the chain |
| `python scripts/backup.py create / list / restore` | Backs up or restores the databases to `%LOCALAPPDATA%\vetai\backups` |
| `docker compose down` | Stops the database (data is kept in the Docker volume) |

`python` above means the project environment: `%LOCALAPPDATA%\vetai\venv\Scripts\python.exe`.

## Try it

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/v1/clinical/query `
  -ContentType "application/json" -Body '{"question":"Causes of CKD in cats?","species":"cat"}'
```

In Phase 0 every question returns `no_evidence`: no knowledge base is loaded yet, and the system never
makes an answer up.

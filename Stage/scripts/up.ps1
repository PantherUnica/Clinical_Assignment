# Start the whole local stack with one command: database, roles, migrations, then the API.
# The API listens on http://127.0.0.1:8000 only. Stop it with Ctrl+C; stop the database with
#   docker compose down
. "$PSScriptRoot\env.ps1"
Set-Location $StageDir

if (-not (Test-Path $EnvFile)) {
    Invoke-Step "Create the env file (outside OneDrive) with new random passwords" { & $Python scripts/make_env.py }
}
Invoke-Step "Database up" { docker compose --env-file $EnvFile up -d --wait }
Invoke-Step "Database roles" { & $Python scripts/db.py setup }
Invoke-Step "Migrations" { & $Python scripts/db.py migrate }
Invoke-Step "Audit chain check" { & $Python scripts/reconstruct.py --verify-chain }

Write-Host ""
Write-Host "Starting the API on http://127.0.0.1:8000  (docs: /docs, health: /health, ready: /ready)" -ForegroundColor Green
& $Python -m vetai.api.main

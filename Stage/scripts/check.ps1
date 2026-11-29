# Every check, in one command. Exits non-zero on the first failure.
#   .\scripts\check.ps1            all checks; starts the local database if it is not running
#   .\scripts\check.ps1 -NoDb      skip integration tests (they are reported as skipped, not passed)
param([switch]$NoDb)

. "$PSScriptRoot\env.ps1"
Set-Location $StageDir

Invoke-Step "Repo hygiene (secrets, book files, weights, large files)" { & $Python scripts/check_repo.py }
Invoke-Step "Trackers (plot.py --check)" { & $Python plot.py --check }
Invoke-Step "Requirement traceability" { & $Python scripts/check_traceability.py }
Invoke-Step "Format (ruff format --check)" { & $Python -m ruff format --check src scripts tests plot.py }
Invoke-Step "Lint (ruff check)" { & $Python -m ruff check src scripts tests plot.py }
Invoke-Step "Types (mypy --strict)" { & $Python -m mypy }

if ($NoDb) {
    Invoke-Step "Tests: unit and safety only (-NoDb)" {
        & $Python -m pytest -p no:cacheprovider -m "not integration"
    }
    Write-Host "Integration tests were NOT run (-NoDb)." -ForegroundColor Yellow
} else {
    Invoke-Step "Database up" { docker compose --env-file $EnvFile up -d --wait }
    Invoke-Step "Database roles and migrations" {
        & $Python scripts/db.py setup
        if ($LASTEXITCODE -eq 0) { & $Python scripts/db.py migrate }
    }
    $env:VETAI_REQUIRE_DB = "1"
    Invoke-Step "Tests: unit, safety and integration" { & $Python -m pytest -p no:cacheprovider }
}

Write-Host ""
Write-Host "All checks passed." -ForegroundColor Green

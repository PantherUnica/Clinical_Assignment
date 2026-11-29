# Shared environment for the Stage scripts. Dot-source it:  . "$PSScriptRoot\env.ps1"
# Keeps the virtual environment, the env file with passwords and every tool cache outside OneDrive
# (ground_rules.md section 6, security review item 5).

$ErrorActionPreference = "Stop"
$StageDir = Split-Path -Parent $PSScriptRoot
$LocalRoot = Join-Path $env:LOCALAPPDATA "vetai"

$env:UV_PROJECT_ENVIRONMENT = Join-Path $LocalRoot "venv"
$env:RUFF_CACHE_DIR = Join-Path $LocalRoot "cache\ruff"
$env:MYPY_CACHE_DIR = Join-Path $LocalRoot "cache\mypy"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONUTF8 = "1"
if (-not $env:VETAI_ENV_FILE) { $env:VETAI_ENV_FILE = Join-Path $LocalRoot ".env" }
$EnvFile = $env:VETAI_ENV_FILE

$Python = Join-Path $env:UV_PROJECT_ENVIRONMENT "Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Python environment not found at $Python. Run: uv sync  (see Stage/README.md)"
}

function Invoke-Step {
    param([string]$Name, [scriptblock]$Command)
    Write-Host ""
    Write-Host "== $Name" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FAILED: $Name (exit $LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

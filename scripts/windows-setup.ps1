$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

# Use the Python launcher default when available; otherwise use Python 3.13.
$python = Get-Command py -ErrorAction SilentlyContinue
if ($python) {
    py -3.13 -m venv .venv
} else {
    python -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
if (!(Test-Path .env)) {
    Copy-Item .env.example .env
    Write-Host "Se creó .env. Edita SECRET_KEY y BOOTSTRAP_ADMIN_PASSWORD antes de usar datos reales."
}
Write-Host "Inicia PostgreSQL con: docker compose up -d db"
Write-Host "Aplica migraciones con: .\.venv\Scripts\alembic.exe upgrade head"
Write-Host "Inicia la aplicación con: .\scripts\windows-run.ps1"

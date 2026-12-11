$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -e ".[dev]"
if (!(Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Edita .env y define SECRET_KEY y credenciales." }
Write-Host "Inicia PostgreSQL (o docker compose up -d db), luego ejecuta alembic upgrade head y uvicorn app.main:app --reload"

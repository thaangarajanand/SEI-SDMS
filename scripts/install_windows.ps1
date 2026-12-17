# SEI-SDIS Windows Installation & Setup Script
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

Write-Host "=== SAI ELITE INDIA – SEI-SDIS Windows Installer ===" -ForegroundColor Cyan

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python 3.12+ is required and must be on PATH."
}

if (-not (Test-Path ".venv")) {
    Write-Host "Creating Python virtual environment (.venv)..."
    python -m venv .venv
}

Write-Host "Installing dependencies from requirements.txt..."
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Please update SECRET_KEY and ADMIN_PASSWORD before production use." -ForegroundColor Yellow
}

if (-not (Test-Path "data\backups")) {
    New-Item -ItemType Directory -Path "data\backups" -Force | Out-Null
}

Write-Host "Running verification test suite..."
.\.venv\Scripts\python.exe -m pytest -q

Write-Host "Installation verified! Launch with: scripts\start_sei_sdis.bat" -ForegroundColor Green

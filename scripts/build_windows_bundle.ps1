# Build standalone Windows distribution bundle using PyInstaller (optional)
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

Write-Host "Checking PyInstaller..."
.\.venv\Scripts\python.exe -m pip install pyinstaller

.\.venv\Scripts\pyinstaller.exe `
  --noconfirm `
  --name "SEI-SDIS" `
  --add-data "sei_sdis\web\templates;sei_sdis\web\templates" `
  --add-data "sei_sdis\web\static;sei_sdis\web\static" `
  --add-data ".env.example;." `
  run.py

Write-Host "Bundle created at dist\SEI-SDIS\SEI-SDIS.exe" -ForegroundColor Green

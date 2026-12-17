@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Please run scripts\install_windows.ps1 first.
    exit /b 1
)
if not exist ".env" (
    copy ".env.example" ".env" >nul
)
echo Starting SAI ELITE INDIA - SMART DOCUMENT INTELLIGENCE SYSTEM...
".venv\Scripts\python.exe" run.py
endlocal

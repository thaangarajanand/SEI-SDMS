# Windows Installation & Deployment Guide

## Prerequisites
- Windows 10 / Windows 11 / Windows Server
- Python 3.12+ (64-bit)
- Optional: Tesseract OCR on PATH for scanned PDF and image OCR (`winget install UB-Mannheim.TesseractOCR`)
- Optional: Colibrì local OpenAI-compatible inference server (only if enabling AI features)

## Automated Setup
1. Open PowerShell in the project root directory.
2. Run:
   ```powershell
   .\scripts\install_windows.ps1
   ```
3. Edit `.env` to set a strong `SECRET_KEY` and `ADMIN_PASSWORD`.
4. Launch the application:
   ```bat
   scripts\start_sei_sdis.bat
   ```
5. Access the dashboard at `http://127.0.0.1:5000`.

## Standalone Bundle (Optional)
To generate a standalone Windows folder executable using PyInstaller:
```powershell
.\scripts\build_windows_bundle.ps1
```

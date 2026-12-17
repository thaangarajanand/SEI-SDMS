# SAI ELITE INDIA – SMART DOCUMENT INTELLIGENCE SYSTEM (SEI-SDIS)

SEI-SDIS is an enterprise-grade, local-first digital knowledge management platform built for **Sai Elite India**. It converts unorganized files across PC drives and external/network folders into a structured, searchable, traceable knowledge base—while strictly preserving original files in read-only mode.

## Core Capabilities
- **Whole-PC Read-Only Scanner**: Scans Windows drives (`C:\`, `D:\`, `E:\`, Desktop, Documents, Downloads, external/network folders) recursively with OS/runtime exclusions, SHA-256 hashing, incremental skipping, progress tracking, and cancellation.
- **Format & Content Extraction**: Supports PDF (PyMuPDF + scanned-page OCR fallback), DOCX, XLSX, CSV, PPTX, TXT/Code/PLC, Images (EXIF + OCR when Tesseract is installed), and STEP CAD headers. Proprietary binary formats preserve metadata and explicitly mark extraction as unsupported.
- **Enterprise Classification**:
  - Personal vs. Company separation (personal files never leak into company dashboards).
  - Business date & year extraction (2020–2030+ dynamic, `Unknown Year` when indeterminate, separate Indian Financial Year `FY YYYY-YY` & Calendar Year).
  - 9 Core Departments (`HR`, `Production`, `Accounts`, `Purchase`, `Stores`, `Marketing`, `Assembly`, `Testing & Quality`, `NPD`) + dynamic custom departments.
  - Customer Master & Aliases with `Year → Department → Customer → Project → Category → Type` hierarchy.
- **Similarity & Duplicate Detection**: Exact SHA-256 duplicates separated from TF-IDF cosine, filename, and metadata similarity percentages. Never auto-deletes files.
- **HR & NPD & Project Intelligence**: Employee master, documented-only Skill Matrix, Training history, RBAC-protected Appraisals, NPD CAD/prototype/ECO linking, and 8-status Project Tracking with verified-milestone progress and status history.
- **Advanced & Natural-Language Search**: Multi-filter and natural-language search grounded strictly in database records with direct links to open original files.
- **Optional Local AI (Colibrì)**: Configurable OpenAI-compatible local API with batch queueing, memory monitoring, timeouts, retries, and full deterministic fallback when disabled or offline.
- **Reports, Security & Backup**: Multi-sheet Excel (`.xlsx`) & ReportLab PDF exports, RBAC, immutable audit logs, SQLite online backup/restore with SHA-256 verification, and preview-before-approval file organization.

## Quick Start (Windows)
```powershell
.\scripts\install_windows.ps1
.\scripts\start_sei_sdis.bat
```
Open `http://127.0.0.1:5000` and sign in using the administrator credentials configured in `.env` (see `.env.example`).

## Documentation
- [Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE.md)
- [REST API Reference](docs/API.md)
- [Windows Installation Guide](docs/INSTALLATION.md)
- [Testing Guide](docs/TESTING.md)
- [User Manual](docs/USER_MANUAL.md)
- [Development Progress Log](docs/DEVELOPMENT_LOG.md)

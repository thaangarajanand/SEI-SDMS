# Testing Documentation

SEI-SDIS includes automated `pytest` suites covering all 12 phases:

| Suite | Scope |
|---|---|
| `tests/test_phase1_foundation.py` | DB schema, 9 core departments, RBAC roles, auth, 19 web routes |
| `tests/test_phase2_scanner.py` | Recursive scan, exclusions, SHA-256, incremental skip, proprietary metadata |
| `tests/test_phase3_extraction.py` | PDF, DOCX, XLSX, PNG metadata, unsupported CAD non-fabrication, entities |
| `tests/test_phase4_classification.py` | Year/FY detection, `Unknown Year`, personal isolation, customer aliases, verification |
| `tests/test_phase5_similarity.py` | SHA-256 exact duplicates, TF-IDF cosine similarity, non-destructive guarantee |
| `tests/test_phase6_hr.py` | HR sync, documented-only skill matrix, appraisal RBAC (`403` for standard users) |
| `tests/test_phase7_npd.py` | NPD product discovery, STEP CAD product metadata linking |
| `tests/test_phase8_projects.py` | Project identification, 8 statuses, verified milestones, overdue, status history |
| `tests/test_phase9_search.py` | Natural-language queries, structured search, original file download |
| `tests/test_phase10_ai.py` | Offline/disabled fallback, resource metrics, mocked Colibrì integration |
| `tests/test_phase11_reports.py` | Analytics DB accuracy, multi-sheet Excel & ReportLab PDF generation |
| `tests/test_phase12_security_backup_perf.py` | Online SQLite backup/restore, preview/approve file move RBAC, 100-doc performance |

Run the entire suite:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

# SEI-SDIS Database Documentation

SEI-SDIS uses SQLAlchemy 2.x ORM backed by SQLite (WAL mode with `PRAGMA foreign_keys=ON`). Large document binaries are **never** stored inside SQLite; original files remain untouched on disk and the database stores metadata, hashes, extracted text, source references, and relationships.

## Relational Tables
| Table | Model | Purpose |
|---|---|---|
| `files` | `FileRecord` | Indexed file UID, filename, extension, format, size, original path, drive, PC, timestamps, SHA-256, processing/classification status |
| `file_metadata` | `FileMetadata` | Author, title, page/word count, image dimensions, EXIF date, CAD/extra JSON |
| `document_contents` | `DocumentContent` | Extracted text, page/sheet source references JSON, entities JSON, keywords, summary, OCR flag, verification state |
| `scan_history` | `ScanHistory` | Scan runs, targets, discovered/new/updated/skipped/error counters |
| `processing_errors` | `ProcessingError` | Scan and extraction error log linked to scan/file |
| `departments` | `Department` | 9 core company departments + administrator-managed custom departments |
| `customers` / `customer_aliases` | `Customer`, `CustomerAlias` | Customer master database and alternative spellings/aliases |
| `document_classifications` | `DocumentClassification` | Scope (`COMPANY`/`PERSONAL`/`Needs Verification`), business date, year, FY, department, customer, employee, category, type, confidence, verification |
| `similarity_results` | `SimilarityResult` | Exact SHA-256 duplicates vs. similar documents (TF-IDF, filename, metadata) |
| `employees` | `Employee` | Employee master records, department, joining/exit dates |
| `skill_matrix` | `SkillRecord` | Documented technical/non-technical skills linked to supporting files |
| `training_records` | `TrainingRecord` | Training subject, date, duration, provider, certificate ref, supporting file |
| `appraisal_records` | `AppraisalRecord` | Confidential appraisals protected by `admin`/`hr` RBAC |
| `projects` | `Project` | 8-status projects, customer/dept links, deadlines, verified progress % |
| `project_milestones` | `ProjectMilestone` | Milestones with explicit `is_completed` & `is_verified` flags |
| `project_status_history` | `ProjectStatusHistory` | Full audit trail of project status changes |
| `project_document_links` | `ProjectDocumentLink` | Many-to-one document links to projects |
| `npd_products` / `npd_document_links` | `NPDProduct`, `NPDDocumentLink` | New product development records, revisions, CAD/spec/prototype/ECO links |
| `file_move_requests` | `FileMoveRequest` | Preview & administrator approval log for any approved file movement |
| `users` / `roles` | `User`, `Role` | Authentication & RBAC (`admin`, `management`, `hr`, `user`) |
| `audit_logs` | `AuditLog` | Immutable activity & security audit log |
| `app_settings` | `AppSetting` | Dynamic runtime settings (year range, Colibrì AI configuration) |
| `backup_records` | `BackupRecord` | SQLite online backup registry with SHA-256 integrity hashes |

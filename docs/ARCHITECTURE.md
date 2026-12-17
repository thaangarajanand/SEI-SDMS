# SAI ELITE INDIA – SMART DOCUMENT INTELLIGENCE SYSTEM (SEI-SDIS)
## System Architecture & Design Specification

### 1. Architectural Principles
1. **Read-Only Preservation**: Source files remain untouched at their original drive paths. No automatic deletion, moving, or overwriting ever occurs. File organization movements require an explicit preview + administrator approval record (`FileMoveRequest`) and full audit logging.
2. **Modular Separation**: UI, REST API, File Scanner, Content Extractor, Classifier, Similarity Engine, Domain Intelligence (HR, Departments, NPD, Projects), Search Engine, Optional Local AI (Colibrì), Reporting, and Security/Backup are cleanly separated packages under `sei_sdis/`.
3. **Zero-AI Baseline**: Every core workflow (scanning, hashing, extraction, rule-based classification, exact/TF-IDF similarity, HR/NPD/Project management, search, Excel/PDF reporting) operates deterministically without requiring any LLM.
4. **Confidentiality & Privacy**: Personal files are strictly isolated from company dashboards. HR appraisals and salary/evaluation records are protected by Role-Based Access Control (RBAC).
5. **Traceability & Anti-Hallucination**: Extracted facts record source references (file ID, page number, snippet offset) and carry explicit verification states (`Verified`, `AI Suggested`, `Needs Verification`, `Unknown`, `Extraction Failed`). Missing metadata is never fabricated.

### 2. Layer Diagram
```
+-------------------------------------------------------------------+
| Presentation Layer: Responsive Bootstrap 5 + Chart.js Web UI      |
| (19 Enterprise Modules, Role-Aware Navigation, Preview/Approval)  |
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| API & Security Layer: Flask Blueprints, Session Auth, RBAC, Audit |
+-------------------------------------------------------------------+
         |              |               |                |
+----------------+ +-----------+ +-------------+ +------------------+
| Scanner Engine | | Extractor | | Classifier  | | Similarity       |
| (Read-only OS, | | (PyMuPDF, | | (Year/Dept/ | | (SHA-256, Name,  |
|  SHA-256, Incr)| |  Office,  | |  Customer/  | |  Metadata,       |
|                | |  OCR, CAD)| |  Personal)  | |  TF-IDF Cosine)  |
+----------------+ +-----------+ +-------------+ +------------------+
         |              |               |                |
+-------------------------------------------------------------------+
| Domain Intelligence Layer                                         |
| - HR (Employees, Skills, Training, Appraisals)                    |
| - Departments (9 Core + Dynamic, Accounts FY/CY, Prod/Purch/Store)|
| - NPD (Products, CAD, Specs, Prototypes, ECOs, Test History)      |
| - Projects (8 Statuses, Milestones, Deadlines, Status History)    |
+-------------------------------------------------------------------+
         |                               |
+----------------------------------+ +------------------------------+
| Search & Reporting Layer         | | Optional Local AI (Colibrì)  |
| - Multi-filter + NL Intent Query | | - OpenAI-compatible Client   |
| - openpyxl Excel + ReportLab PDF | | - Batch Queue, Retry, Cancel |
+----------------------------------+ +------------------------------+
                                 |
+-------------------------------------------------------------------+
| Persistence Layer: SQLAlchemy ORM + SQLite (WAL) + Online Backups |
+-------------------------------------------------------------------+
```

### 3. Role-Based Access Control (RBAC)
- `admin`: Full access (Departments, Users, Settings, Backups, Approved File Moves, All Modules).
- `management`: Full analytics, projects, NPD, reports, department views (personal files remain hidden unless owner).
- `hr`: Employee master, skills, training, and confidential appraisals.
- `user`: Standard operational access to company documents, search, scanning, and project views (no confidential appraisals, no admin functions, no personal leakage).

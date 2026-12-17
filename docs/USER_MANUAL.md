# SEI-SDIS User & Administrator Manual

1. **Sign In**: Navigate to `http://127.0.0.1:5000` and sign in with your assigned credentials.
2. **Scanning Files (`File Scanner`)**: Click quick-select buttons for drives or `Desktop`/`Documents`/`Downloads`, or paste custom folder/network paths. Scanning is strictly read-only.
3. **Extracting Content (`Document Intelligence`)**: Click **Extract Pending Documents** to parse PDFs, Office files, text/code, images, and STEP headers. Inspect extracted entities and page/sheet source references.
4. **Classification (`Classification` & `Customers`)**: Register customers and aliases first, then run classification. Review `Needs Verification` or `AI Suggested` items and mark them `Verified`. Personal items remain hidden from company views.
5. **Duplicates (`Similar Documents`)**: Run similarity analysis to review 100% SHA-256 duplicates separately from similar documents. Files are never deleted automatically.
6. **HR, NPD & Projects**: Sync HR/NPD/Project records from classified documents, manage milestones, and track status history across all 8 project statuses.
7. **Search (`Advanced Search`)**: Use plain English queries (e.g. `"Show all NPD projects from 2025."`) or structured filters, then click **Open** to open the original file.
8. **Backup & Approved Organization (`Backup`)**: Administrators can create/restore verified SQLite backups and approve or reject previewed file-move requests.
9. **Local AI (`Settings`)**: Optionally configure Colibrì (`ai_enabled`, `ai_base_url`, `ai_model_name`). The platform operates at full capability even when AI is disabled.

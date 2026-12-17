# SEI-SDIS REST API Documentation

All `/api/*` endpoints require an authenticated session (`POST /api/auth/login`) except `/api/auth/login`, `/api/auth/me`, and `/api/admin/health`.

## Authentication & Users (`/api/auth`)
- `POST /api/auth/login` – Authenticate with `{username, password}`
- `POST /api/auth/logout` – Clear session
- `GET /api/auth/me` – Current user profile
- `GET /api/auth/users` / `POST /api/auth/users` (`admin`) – List or create RBAC users

## Dashboard & Admin (`/api/dashboard`, `/api/admin`)
- `GET /api/dashboard/summary` – Live DB metrics (file, department, year, HR, project analytics)
- `GET /api/admin/departments` / `POST /api/admin/departments` / `PUT /api/admin/departments/<id>`
- `GET /api/admin/settings` / `PUT /api/admin/settings` (`admin`)
- `GET /api/admin/audit-logs` (`admin`, `management`)
- `GET /api/admin/backups` / `POST /api/admin/backups` / `POST /api/admin/backups/<id>/restore` (`admin`)
- `POST /api/admin/file-moves/preview` / `POST /api/admin/file-moves/<id>/approve`

## Scanning & Extraction (`/api/scanner`, `/api/files`)
- `GET /api/scanner/locations` – Accessible Windows drives & special folders
- `POST /api/scanner/start` – Start read-only scan (`async: true|false`)
- `GET /api/scanner/status/<scan_uuid>` / `POST /api/scanner/cancel/<scan_uuid>` / `GET /api/scanner/history`
- `GET /api/files` – List indexed files (`?unsupported=true`, `?category=...`)
- `GET /api/files/<id>` / `GET /api/files/<id>/download` – File details & read-only download
- `POST /api/files/extract` / `POST /api/files/<id>/extract`

## Classification, Similarity & Search
- `POST /api/classification/run` / `PUT /api/classification/<file_id>/verify` / `GET /api/classification/list` / `GET /api/classification/hierarchy`
- `GET /api/classification/customers` / `POST /api/classification/customers` / `POST /api/classification/customers/<id>/aliases`
- `POST /api/similarity/run` / `GET /api/similarity`
- `POST /api/search/query` / `POST /api/search/natural-language`

## HR, NPD, Projects, AI & Reports
- `GET|POST /api/hr/employees`, `GET|POST /api/hr/skills`, `GET|POST /api/hr/trainings`, `GET|POST /api/hr/appraisals` (`admin`/`hr` only), `POST /api/hr/sync`, `GET /api/hr/department-documents`
- `GET|POST /api/npd/products`, `GET /api/npd/products/<id>`, `POST /api/npd/sync`
- `GET|POST /api/projects`, `GET /api/projects/dashboard`, `GET /api/projects/<id>`, `PUT /api/projects/<id>/status`, `POST /api/projects/<id>/milestones`, `POST /api/projects/identify`
- `GET /api/ai/status`, `POST /api/ai/summarize/<file_id>`, `POST /api/ai/classify/<file_id>`, `POST /api/ai/compare`, `POST /api/ai/batch/summarize`
- `GET /api/reports/analytics`, `GET /api/reports/export/excel`, `GET /api/reports/export/pdf?kind=management|projects`

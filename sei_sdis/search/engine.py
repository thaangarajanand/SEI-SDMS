"""Advanced multi-filter & Natural-Language Search Engine (strictly DB-grounded)."""
from __future__ import annotations

import re

from sqlalchemy import or_

from sei_sdis.models.classification import Customer, CustomerAlias, DocumentClassification
from sei_sdis.models.core import Department
from sei_sdis.models.files import DocumentContent, FileRecord
from sei_sdis.models.hr import Employee
from sei_sdis.models.projects import PROJECT_STATUSES, Project, ProjectDocumentLink

NL_STOPWORDS = {
    "show", "all", "find", "get", "list", "me", "the", "from", "related", "to", "for",
    "documents", "document", "files", "file", "records", "record", "projects", "project",
    "department", "company", "in", "of", "on", "with", "and",
}

EXTENSION_HINTS = {
    "step": [".step", ".stp"],
    "stp": [".step", ".stp"],
    "pdf": [".pdf"],
    "docx": [".docx", ".doc"],
    "excel": [".xlsx", ".xls", ".csv"],
    "xlsx": [".xlsx"],
    "cad": [".step", ".stp", ".iges", ".igs", ".dxf", ".dwg", ".prt", ".sldprt"],
    "drawing": [".step", ".stp", ".dxf", ".dwg", ".pdf"],
    "drawings": [".step", ".stp", ".dxf", ".dwg", ".pdf"],
}

DOC_TYPE_HINTS = {
    "invoice": "Invoice",
    "invoices": "Invoice",
    "quotation": "Quotation",
    "quotations": "Quotation",
    "training": "Training",
    "appraisal": "Appraisal",
    "calibration": "Calibration",
    "inspection": "Inspection",
    "bom": "BOM",
    "purchase order": "Purchase Order",
}


def parse_natural_language_query(nl_query: str) -> dict:
    """Parse a natural-language question into structured database search filters."""
    text = (nl_query or "").strip()
    lower = text.lower()
    filters: dict = {"raw_query": text}

    # Target entity mode: projects vs documents
    if "project" in lower or "projects" in lower:
        filters["target"] = "projects"
    else:
        filters["target"] = "documents"

    # Year
    yr_m = re.search(r"\b(20[0-4]\d)\b", lower)
    if yr_m:
        filters["year"] = yr_m.group(1)

    # Project status
    for st in PROJECT_STATUSES:
        if st.lower() in lower:
            filters["project_status"] = st
            break

    # Department
    for dept in Department.query.all():
        if dept.code.lower() in re.findall(r"[a-z0-9]+", lower) or dept.name.lower() in lower:
            filters["department_id"] = dept.id
            filters["department_name"] = dept.name
            break
    if "department_id" not in filters:
        if "product development" in lower or "npd" in lower:
            d = Department.query.filter_by(code="NPD").first()
            if d:
                filters["department_id"] = d.id
                filters["department_name"] = d.name
        elif "quality" in lower or "testing" in lower:
            d = Department.query.filter_by(code="QA").first()
            if d:
                filters["department_id"] = d.id
                filters["department_name"] = d.name

    # Customer (name or alias)
    for cust in Customer.query.all():
        if cust.name.lower() in lower:
            filters["customer_id"] = cust.id
            filters["customer_name"] = cust.name
            break
    if "customer_id" not in filters:
        for alias in CustomerAlias.query.all():
            if alias.alias.lower() in lower:
                filters["customer_id"] = alias.customer_id
                filters["customer_name"] = alias.customer.name
                break

    # File extensions
    tokens = re.findall(r"[a-z0-9_-]+", lower)
    exts: list[str] = []
    for tok in tokens:
        if tok in EXTENSION_HINTS:
            exts.extend(EXTENSION_HINTS[tok])
    if exts:
        filters["extensions"] = sorted(set(exts))

    # Document type hint
    for k, dtype in DOC_TYPE_HINTS.items():
        if k in lower:
            filters["document_type"] = dtype
            break

    # Remaining content keywords (only terms not consumed by structural filters)
    consumed_words = set(NL_STOPWORDS)
    if filters.get("year"):
        consumed_words.add(filters["year"])
    if filters.get("project_status"):
        consumed_words.update(filters["project_status"].lower().split())
    if filters.get("department_name"):
        consumed_words.update(re.findall(r"[a-z0-9]+", filters["department_name"].lower()))
    if filters.get("customer_name"):
        consumed_words.update(re.findall(r"[a-z0-9]+", filters["customer_name"].lower()))
    for tok in list(tokens):
        if tok in EXTENSION_HINTS or tok in DOC_TYPE_HINTS:
            consumed_words.add(tok)
    consumed_words.update({"npd", "hr", "qa", "acc", "pur", "str", "mkt", "asm", "prod", "product", "development"})

    leftover = [t for t in tokens if t not in consumed_words and len(t) >= 2]
    if leftover:
        filters["q"] = " ".join(leftover)

    return filters


def advanced_search(filters: dict, allow_personal: bool = False, limit: int = 100) -> dict:
    """Execute structured search against indexed DB records; never invents results."""
    target = filters.get("target", "documents")

    # Search projects if explicitly requested as project query
    if target == "projects":
        pq = Project.query
        if filters.get("department_id"):
            pq = pq.filter(Project.department_id == int(filters["department_id"]))
        if filters.get("customer_id"):
            pq = pq.filter(Project.customer_id == int(filters["customer_id"]))
        if filters.get("project_status"):
            pq = pq.filter(Project.status == filters["project_status"])
        if filters.get("project_code"):
            pq = pq.filter(Project.project_code.ilike(f"%{filters['project_code']}%"))
        if filters.get("year"):
            yr = str(filters["year"])
            pq = pq.filter(
                (Project.start_date.between(f"{yr}-01-01", f"{yr}-12-31"))
                | (Project.expected_completion_date.between(f"{yr}-01-01", f"{yr}-12-31"))
                | (Project.project_code.ilike(f"%{yr}%"))
                | (Project.name.ilike(f"%{yr}%"))
            )
        if filters.get("q"):
            term = f"%{filters['q']}%"
            pq = pq.filter(or_(Project.name.ilike(term), Project.project_code.ilike(term), Project.description.ilike(term)))

        projects = pq.order_by(Project.id.desc()).limit(limit).all()
        return {
            "mode": "projects",
            "applied_filters": filters,
            "projects": [p.to_dict() for p in projects],
            "documents": [],
        }

    # Document search
    dq = (
        FileRecord.query.outerjoin(DocumentContent, DocumentContent.file_id == FileRecord.id)
        .outerjoin(DocumentClassification, DocumentClassification.file_id == FileRecord.id)
    )
    if not allow_personal:
        dq = dq.filter((DocumentClassification.scope != "PERSONAL") | (DocumentClassification.id.is_(None)))
    elif filters.get("scope"):
        dq = dq.filter(DocumentClassification.scope == filters["scope"])

    if filters.get("filename"):
        dq = dq.filter(FileRecord.filename.ilike(f"%{filters['filename']}%"))
    if filters.get("q"):
        for word in str(filters["q"]).split():
            like = f"%{word}%"
            dq = dq.filter(
                or_(
                    FileRecord.filename.ilike(like),
                    DocumentContent.extracted_text.ilike(like),
                    DocumentContent.keywords.ilike(like),
                )
            )
    if filters.get("year"):
        dq = dq.filter(DocumentClassification.document_year == str(filters["year"]))
    if filters.get("department_id"):
        dq = dq.filter(DocumentClassification.department_id == int(filters["department_id"]))
    if filters.get("customer_id"):
        dq = dq.filter(DocumentClassification.customer_id == int(filters["customer_id"]))
    if filters.get("employee_id"):
        dq = dq.filter(DocumentClassification.employee_id == int(filters["employee_id"]))
    if filters.get("employee_name"):
        emp_like = f"%{filters['employee_name']}%"
        dq = dq.join(Employee, Employee.id == DocumentClassification.employee_id).filter(
            Employee.full_name.ilike(emp_like)
        )
    if filters.get("document_type"):
        dq = dq.filter(DocumentClassification.document_type.ilike(f"%{filters['document_type']}%"))
    if filters.get("extension"):
        ext = filters["extension"].lower()
        if not ext.startswith("."):
            ext = f".{ext}"
        dq = dq.filter(FileRecord.extension == ext)
    if filters.get("extensions"):
        dq = dq.filter(FileRecord.extension.in_(filters["extensions"]))
    if filters.get("source_pc"):
        dq = dq.filter(FileRecord.source_pc.ilike(f"%{filters['source_pc']}%"))
    if filters.get("project_id") or filters.get("project_status"):
        dq = dq.join(ProjectDocumentLink, ProjectDocumentLink.file_id == FileRecord.id).join(
            Project, Project.id == ProjectDocumentLink.project_id
        )
        if filters.get("project_id"):
            dq = dq.filter(Project.id == int(filters["project_id"]))
        if filters.get("project_status"):
            dq = dq.filter(Project.status == filters["project_status"])

    rows = dq.distinct().order_by(FileRecord.id.desc()).limit(limit).all()
    docs = []
    for f in rows:
        item = f.to_dict(include_content_preview=True)
        item["open_url"] = f"/api/files/{f.id}/download"
        docs.append(item)

    return {
        "mode": "documents",
        "applied_filters": filters,
        "documents": docs,
        "projects": [],
    }

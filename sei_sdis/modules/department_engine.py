"""Department-specific intelligence queries across all 9+ departments."""
from __future__ import annotations

from sei_sdis.models.classification import DocumentClassification
from sei_sdis.models.core import Department
from sei_sdis.models.files import FileRecord


def get_department_documents(
    dept_code: str | None = None,
    department_id: int | None = None,
    calendar_year: str | None = None,
    financial_year: str | None = None,
    doc_type: str | None = None,
) -> list[dict]:
    """Return company-scoped documents for a department with optional CY/FY filtering."""
    q = (
        DocumentClassification.query.join(FileRecord, FileRecord.id == DocumentClassification.file_id)
        .filter(DocumentClassification.scope != "PERSONAL")
    )
    if dept_code:
        dept = Department.query.filter_by(code=dept_code.upper()).first()
        if not dept:
            return []
        q = q.filter(DocumentClassification.department_id == dept.id)
    elif department_id:
        q = q.filter(DocumentClassification.department_id == department_id)

    if calendar_year:
        # pyrefly: ignore[unnecessary-type-conversion]
        q = q.filter(DocumentClassification.document_year == str(calendar_year))
    if financial_year:
        q = q.filter(DocumentClassification.financial_year == financial_year)
    if doc_type:
        q = q.filter(DocumentClassification.document_type.ilike(f"%{doc_type}%"))

    rows = q.order_by(DocumentClassification.id.desc()).limit(200).all()
    results = []
    for c in rows:
        item = c.to_dict()
        item["filename"] = c.file.filename if c.file else ""
        item["original_path"] = c.file.original_path if c.file else ""
        item["file_format"] = c.file.file_format if c.file else ""
        item["mime_type"] = c.file.mime_type if c.file else ""
        item["file_size"] = c.file.file_size if c.file else 0
        results.append(item)
    return results

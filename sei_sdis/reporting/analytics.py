"""Enterprise analytics queries matching live database records (personal files isolated)."""
from __future__ import annotations

from sqlalchemy import func

from sei_sdis.extensions import db
from sei_sdis.models.classification import Customer, DocumentClassification, SimilarityResult
from sei_sdis.models.core import Department
from sei_sdis.models.files import FileRecord
from sei_sdis.models.hr import Employee, SkillRecord, TrainingRecord
from sei_sdis.modules.project_engine import get_project_dashboard_metrics


def get_full_analytics(department_id: int | None = None, year: str | None = None) -> dict:
    cls_q = DocumentClassification.query.filter(DocumentClassification.scope != "PERSONAL")
    if department_id:
        cls_q = cls_q.filter(DocumentClassification.department_id == department_id)
    if year:
        cls_q = cls_q.filter(DocumentClassification.document_year == str(year))

    company_cls = cls_q.all()

    by_dept: dict[str, dict] = {}
    by_year: dict[str, int] = {}
    by_customer: dict[str, int] = {}
    by_format: dict[str, int] = {}

    for c in company_cls:
        dname = c.department.name if c.department else "Unassigned"
        if dname not in by_dept:
            by_dept[dname] = {"department": dname, "files": 0, "storage_bytes": 0}
        by_dept[dname]["files"] += 1
        by_dept[dname]["storage_bytes"] += int(c.file.file_size if c.file else 0)

        by_year[c.document_year] = by_year.get(c.document_year, 0) + 1
        cname = c.customer.name if c.customer else "Unassigned"
        by_customer[cname] = by_customer.get(cname, 0) + 1
        fmt = c.file.format_category if c.file else "Other"
        by_format[fmt] = by_format.get(fmt, 0) + 1

    total_files = db.session.query(func.count(FileRecord.id)).scalar() or 0
    total_storage = db.session.query(func.coalesce(func.sum(FileRecord.file_size), 0)).scalar() or 0
    unsupported = db.session.query(func.count(FileRecord.id)).filter(FileRecord.extraction_supported.is_(False)).scalar() or 0
    exact_dups = db.session.query(func.count(SimilarityResult.id)).filter(SimilarityResult.match_type == "exact_duplicate").scalar() or 0
    similar_docs = db.session.query(func.count(SimilarityResult.id)).filter(SimilarityResult.match_type == "similar").scalar() or 0

    return {
        "totals": {
            "total_files": int(total_files),
            "total_storage_bytes": int(total_storage),
            "company_classified_filtered": len(company_cls),
            "unsupported_files": int(unsupported),
            "exact_duplicates": int(exact_dups),
            "similar_documents": int(similar_docs),
            "employees": int(db.session.query(func.count(Employee.id)).scalar() or 0),
            "trainings": int(db.session.query(func.count(TrainingRecord.id)).scalar() or 0),
            "skills": int(db.session.query(func.count(SkillRecord.id)).scalar() or 0),
            "customers": int(db.session.query(func.count(Customer.id)).scalar() or 0),
        },
        "department_breakdown": list(by_dept.values()),
        "year_breakdown": [{"year": k, "count": v} for k, v in sorted(by_year.items())],
        "customer_breakdown": [{"customer": k, "count": v} for k, v in sorted(by_customer.items())],
        "format_breakdown": [{"format_category": k, "count": v} for k, v in sorted(by_format.items())],
        "projects": get_project_dashboard_metrics(),
    }

"""Management Dashboard API backed strictly by live database queries."""
from __future__ import annotations

from flask import Blueprint, jsonify
from sqlalchemy import func

from sei_sdis.extensions import db
from sei_sdis.models.classification import DocumentClassification, SimilarityResult
from sei_sdis.models.core import Department
from sei_sdis.models.files import FileRecord
from sei_sdis.models.hr import AppraisalRecord, Employee, SkillRecord, TrainingRecord
from sei_sdis.models.projects import Project
from sei_sdis.security.auth import can_view_confidential_hr, get_current_user, login_required

dashboard_api_bp = Blueprint("dashboard_api", __name__, url_prefix="/api/dashboard")


@dashboard_api_bp.get("/summary")
@login_required
def summary():
    user = get_current_user()
    # Never expose personal files in company dashboard metrics!
    personal_count = (
        db.session.query(func.count(DocumentClassification.id))
        .filter(DocumentClassification.scope == "PERSONAL")
        .scalar()
        or 0
    )
    company_base = (
        db.session.query(FileRecord)
        .outerjoin(DocumentClassification, DocumentClassification.file_id == FileRecord.id)
        .filter((DocumentClassification.scope != "PERSONAL") | (DocumentClassification.id.is_(None)))
    )

    total_files = db.session.query(func.count(FileRecord.id)).scalar() or 0
    total_storage_bytes = db.session.query(func.coalesce(func.sum(FileRecord.file_size), 0)).scalar() or 0
    company_files = (
        db.session.query(func.count(DocumentClassification.id))
        .filter(DocumentClassification.scope == "COMPANY")
        .scalar()
        or 0
    )
    classified_files = (
        db.session.query(func.count(FileRecord.id))
        .filter(FileRecord.classification_status != "Unclassified")
        .scalar()
        or 0
    )
    unclassified_files = max(0, total_files - classified_files)
    unsupported_files = (
        db.session.query(func.count(FileRecord.id))
        .filter(FileRecord.extraction_supported.is_(False))
        .scalar()
        or 0
    )
    exact_duplicates = (
        db.session.query(func.count(SimilarityResult.id))
        .filter(SimilarityResult.match_type == "exact_duplicate")
        .scalar()
        or 0
    )
    similar_documents = (
        db.session.query(func.count(SimilarityResult.id))
        .filter(SimilarityResult.match_type == "similar")
        .scalar()
        or 0
    )

    dept_rows = (
        db.session.query(
            Department.name,
            func.count(DocumentClassification.id),
            func.coalesce(func.sum(FileRecord.file_size), 0),
        )
        .outerjoin(
            DocumentClassification,
            (DocumentClassification.department_id == Department.id)
            & (DocumentClassification.scope != "PERSONAL"),
        )
        .outerjoin(FileRecord, FileRecord.id == DocumentClassification.file_id)
        .group_by(Department.id, Department.name)
        .order_by(Department.id)
        .all()
    )

    year_rows = (
        db.session.query(DocumentClassification.document_year, func.count(DocumentClassification.id))
        .filter(DocumentClassification.scope != "PERSONAL")
        .group_by(DocumentClassification.document_year)
        .order_by(DocumentClassification.document_year)
        .all()
    )

    total_projects = db.session.query(func.count(Project.id)).scalar() or 0
    active_projects = (
        db.session.query(func.count(Project.id))
        .filter(Project.status.in_(["Planning", "In Progress", "Under Review"]))
        .scalar()
        or 0
    )
    delayed_projects = (
        db.session.query(func.count(Project.id)).filter(Project.status == "Delayed").scalar() or 0
    )
    completed_projects = (
        db.session.query(func.count(Project.id)).filter(Project.status == "Completed").scalar() or 0
    )

    employee_count = db.session.query(func.count(Employee.id)).scalar() or 0
    training_count = db.session.query(func.count(TrainingRecord.id)).scalar() or 0
    skill_count = db.session.query(func.count(SkillRecord.id)).scalar() or 0
    appraisal_count = (
        (db.session.query(func.count(AppraisalRecord.id)).scalar() or 0)
        if can_view_confidential_hr(user)
        else None
    )

    return jsonify(
        {
            "file_analytics": {
                "total_files": total_files,
                "total_storage_bytes": int(total_storage_bytes),
                "classified_files": classified_files,
                "unclassified_files": unclassified_files,
                "personal_files": personal_count,
                "company_files": company_files,
                "duplicate_files": exact_duplicates,
                "similar_documents": similar_documents,
                "unsupported_files": unsupported_files,
            },
            "department_analytics": [
                {"department": name, "file_count": int(cnt), "storage_bytes": int(sz)}
                for name, cnt, sz in dept_rows
            ],
            "year_analytics": [{"year": yr, "file_count": int(cnt)} for yr, cnt in year_rows],
            "employee_analytics": {
                "employee_records": employee_count,
                "training_records": training_count,
                "skill_records": skill_count,
                "appraisal_records": appraisal_count,
            },
            "project_analytics": {
                "total_projects": total_projects,
                "active_projects": active_projects,
                "delayed_projects": delayed_projects,
                "completed_projects": completed_projects,
            },
        }
    )

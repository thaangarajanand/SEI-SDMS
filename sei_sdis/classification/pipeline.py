"""Classification orchestration, manual verification, and hierarchical tree builder."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timezone

from sei_sdis.classification.rules import classify_document_rules
from sei_sdis.classification.year_detector import compute_financial_year, detect_document_year
from sei_sdis.extensions import db
from sei_sdis.models.classification import DocumentClassification
from sei_sdis.models.core import Department
from sei_sdis.models.files import FileRecord
from sei_sdis.models.projects import ProjectDocumentLink


def classify_file(file_rec: FileRecord, commit: bool = True) -> DocumentClassification:
    text = file_rec.content.extracted_text if file_rec.content else ""
    exif_date = file_rec.file_meta.exif_date if file_rec.file_meta else None

    doc_date, doc_year, fy = detect_document_year(text, filename=file_rec.filename, exif_date=exif_date)
    decision = classify_document_rules(
        filename=file_rec.filename,
        original_path=file_rec.original_path,
        extracted_text=text,
        format_category=file_rec.format_category,
        extension=file_rec.extension,
    )

    dept = Department.query.filter_by(code=decision.department_code).first() if decision.department_code else None

    cls = file_rec.classification or DocumentClassification(file_id=file_rec.id)
    # Preserve manually Verified classifications unless re-run explicitly
    if cls.id and cls.verification_status == "Verified":
        return cls

    cls.scope = decision.scope
    cls.document_date = doc_date
    cls.document_year = doc_year
    cls.financial_year = fy
    cls.department_id = dept.id if dept else None
    cls.customer_id = decision.customer_id
    cls.employee_id = decision.employee_id
    cls.document_category = decision.document_category
    cls.document_type = decision.document_type
    cls.confidence = decision.confidence
    cls.verification_status = decision.verification_status
    cls.classified_by = "rule_engine"
    cls.rationale = decision.rationale

    if file_rec.classification is None:
        db.session.add(cls)
    file_rec.classification_status = (
        "Personal" if decision.scope == "PERSONAL" else ("Classified" if dept else "Needs Verification")
    )

    if commit:
        db.session.commit()
    return cls


def classify_pending_files(limit: int = 200) -> dict:
    files = (
        FileRecord.query.outerjoin(DocumentClassification, DocumentClassification.file_id == FileRecord.id)
        .filter((DocumentClassification.id.is_(None)) | (FileRecord.classification_status == "Unclassified"))
        .limit(limit)
        .all()
    )
    count = 0
    for f in files:
        classify_file(f, commit=False)
        count += 1
    db.session.commit()
    return {"classified": count}


def verify_classification(
    file_id: int,
    verified_by: str,
    scope: str | None = None,
    document_year: str | None = None,
    document_date_str: str | None = None,
    department_id: int | None = None,
    customer_id: int | None = None,
    employee_id: int | None = None,
    document_category: str | None = None,
    document_type: str | None = None,
    verification_status: str = "Verified",
) -> DocumentClassification:
    file_rec = db.session.get(FileRecord, file_id)
    if not file_rec:
        raise ValueError("File not found")

    cls = file_rec.classification or DocumentClassification(file_id=file_rec.id)
    if scope:
        cls.scope = scope
    if document_date_str:
        parsed_date = date.fromisoformat(document_date_str)
        cls.document_date = parsed_date
        cls.document_year = str(parsed_date.year)
        cls.financial_year = compute_financial_year(parsed_date, cls.document_year)
    elif document_year:
        cls.document_year = str(document_year)
        cls.financial_year = compute_financial_year(cls.document_date, cls.document_year)
    if department_id is not None:
        cls.department_id = department_id or None
    if customer_id is not None:
        cls.customer_id = customer_id or None
    if employee_id is not None:
        cls.employee_id = employee_id or None
    if document_category:
        cls.document_category = document_category
    if document_type:
        cls.document_type = document_type

    cls.verification_status = verification_status
    cls.verified_by = verified_by
    cls.verified_at = datetime.now(timezone.utc)
    cls.confidence = 1.0 if verification_status == "Verified" else cls.confidence

    if file_rec.classification is None:
        db.session.add(cls)
    file_rec.classification_status = "Personal" if cls.scope == "PERSONAL" else verification_status
    db.session.commit()
    return cls


def build_classification_hierarchy(include_personal: bool = False) -> list[dict]:
    """Return Year -> Department -> Customer -> Project -> Category -> Type -> Files tree."""
    query = DocumentClassification.query
    if not include_personal:
        query = query.filter(DocumentClassification.scope != "PERSONAL")

    rows = query.all()
    tree: dict = defaultdict(list)
    for cls in rows:
        proj_link = ProjectDocumentLink.query.filter_by(file_id=cls.file_id).first()
        proj_name = proj_link.project.name if proj_link and proj_link.project else "Unassigned Project"
        tree[cls.document_year].append(
            {
                "year": cls.document_year,
                "financial_year": cls.financial_year,
                "department": cls.department.name if cls.department else "Unassigned Department",
                "customer": cls.customer.name if cls.customer else "Unassigned Customer",
                "project": proj_name,
                "category": cls.document_category,
                "type": cls.document_type,
                "file_id": cls.file_id,
                "filename": cls.file.filename if cls.file else "",
                "scope": cls.scope,
                "verification_status": cls.verification_status,
                "confidence": cls.confidence,
            }
        )
    return [{"year": yr, "items": items} for yr, items in sorted(tree.items())]

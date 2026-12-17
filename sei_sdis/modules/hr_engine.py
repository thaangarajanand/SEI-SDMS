"""HR Document Intelligence: Employee Master, Skill Matrix, Training, and Confidential Appraisals."""
from __future__ import annotations

import re
from datetime import date

from sei_sdis.extensions import db
from sei_sdis.extraction.entity_extractor import extract_document_date
from sei_sdis.models.classification import DocumentClassification
from sei_sdis.models.core import Department
from sei_sdis.models.files import FileRecord
from sei_sdis.models.hr import AppraisalRecord, Employee, SkillRecord, TrainingRecord

KNOWN_SKILLS: dict[str, str] = {
    "plc": "Technical",
    "fx5u": "Technical",
    "cad": "Technical",
    "solidworks": "Technical",
    "autocad": "Technical",
    "python": "Technical",
    "sql": "Technical",
    "cnc": "Technical",
    "calibration": "Technical",
    "iso 9001": "Quality",
    "six sigma": "Quality",
    "lean manufacturing": "Operations",
    "project management": "Management",
    "communication": "Soft Skill",
    "leadership": "Soft Skill",
    "safety": "Compliance",
}


def _extract_field(pattern: str, text: str) -> str | None:
    m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    if not m:
        return None
    val = m.group(1).strip(" :-\t\r\n")
    return val[:160] if val else None


def sync_hr_records_from_documents() -> dict:
    """Inspect HR-classified documents and populate documented Skill/Training/Appraisal records without inventing scores."""
    hr_dept = Department.query.filter_by(code="HR").first()
    if not hr_dept:
        return {"trainings_added": 0, "skills_added": 0, "appraisals_added": 0}

    cls_rows = DocumentClassification.query.filter(
        (DocumentClassification.department_id == hr_dept.id) | (DocumentClassification.employee_id.isnot(None))
    ).filter(DocumentClassification.scope != "PERSONAL").all()

    trainings_added = 0
    skills_added = 0
    appraisals_added = 0

    for cls in cls_rows:
        file_rec: FileRecord | None = cls.file
        if not file_rec or not file_rec.content:
            continue
        text = file_rec.content.extracted_text or ""
        if not text.strip():
            continue

        emp = cls.employee
        if not emp:
            emp_name = _extract_field(r"(?:Employee\s*Name|Employee|Trainee)\s*[:\-]\s*([^\r\n,;]+)", text)
            if emp_name:
                emp = Employee.query.filter(Employee.full_name.ilike(emp_name)).first()
                if emp:
                    cls.employee_id = emp.id
        if not emp:
            continue

        lower = text.lower()
        doc_date = cls.document_date or extract_document_date(text, file_rec.filename)

        # Training detection
        if any(k in lower for k in ("training", "workshop", "course", "training certificate")):
            existing = TrainingRecord.query.filter_by(employee_id=emp.id, supporting_file_id=file_rec.id).first()
            if not existing:
                subject = (
                    _extract_field(r"(?:Training\s*Subject|Course|Subject|Topic)\s*[:\-]\s*([^\r\n]+)", text)
                    or file_rec.filename
                )
                duration = _extract_field(r"(?:Duration|Hours)\s*[:\-]\s*([^\r\n]+)", text)
                provider = _extract_field(r"(?:Provider|Trainer|Institute)\s*[:\-]\s*([^\r\n]+)", text)
                cert_ref = _extract_field(r"(?:Certificate\s*(?:No|ID|Ref))\s*[:\-]\s*([^\r\n]+)", text)
                db.session.add(
                    TrainingRecord(
                        employee_id=emp.id,
                        department_id=emp.department_id or cls.department_id,
                        subject=subject,
                        training_date=doc_date,
                        duration=duration,
                        provider=provider,
                        certificate_ref=cert_ref,
                        supporting_file_id=file_rec.id,
                        verification_status="Needs Verification",
                    )
                )
                trainings_added += 1

        # Skill detection (never invent skill_level if not explicitly documented)
        explicit_level = _extract_field(r"(?:Skill\s*Level|Proficiency|Level)\s*[:\-]\s*([^\r\n,;]+)", text)
        for skill_kw, category in KNOWN_SKILLS.items():
            if re.search(rf"\b{re.escape(skill_kw)}\b", lower):
                skill_title = skill_kw.upper() if len(skill_kw) <= 4 else skill_kw.title()
                exists = SkillRecord.query.filter_by(
                    employee_id=emp.id, skill_name=skill_title, supporting_file_id=file_rec.id
                ).first()
                if not exists:
                    db.session.add(
                        SkillRecord(
                            employee_id=emp.id,
                            skill_name=skill_title,
                            skill_category=category,
                            skill_level=explicit_level,  # None if not documented
                            certification=_extract_field(r"(?:Certification|Certificate)\s*[:\-]\s*([^\r\n]+)", text),
                            assessment_date=doc_date,
                            supporting_file_id=file_rec.id,
                            verification_status="Needs Verification",
                        )
                    )
                    skills_added += 1

        # Appraisal detection
        if any(k in lower for k in ("appraisal", "performance review", "annual evaluation")):
            exists = AppraisalRecord.query.filter_by(employee_id=emp.id, supporting_file_id=file_rec.id).first()
            if not exists:
                yr = doc_date.year if doc_date else (int(cls.document_year) if cls.document_year.isdigit() else date.today().year)
                rating = _extract_field(r"(?:Rating|Grade|Score)\s*[:\-]\s*([^\r\n]+)", text)
                summary = _extract_field(r"(?:Evaluation|Remarks|Summary)\s*[:\-]\s*([^\r\n]+)", text)
                db.session.add(
                    AppraisalRecord(
                        employee_id=emp.id,
                        department_id=emp.department_id or cls.department_id,
                        appraisal_year=yr,
                        appraisal_date=doc_date,
                        evaluation_summary=summary,
                        rating=rating,
                        is_confidential=True,
                        supporting_file_id=file_rec.id,
                        verification_status="Needs Verification",
                    )
                )
                appraisals_added += 1

    db.session.commit()
    return {
        "trainings_added": trainings_added,
        "skills_added": skills_added,
        "appraisals_added": appraisals_added,
    }

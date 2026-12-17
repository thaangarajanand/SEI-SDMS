"""HR Management & Department Intelligence REST APIs."""
from __future__ import annotations

from datetime import date
from flask import Blueprint, jsonify, request

from sei_sdis.extensions import db
from sei_sdis.models.classification import DocumentClassification
from sei_sdis.models.hr import AppraisalRecord, Employee, SkillRecord, TrainingRecord
from sei_sdis.modules.department_engine import get_department_documents
from sei_sdis.modules.hr_engine import sync_hr_records_from_documents
from sei_sdis.security.audit import record_audit
from sei_sdis.security.auth import login_required, role_required

hr_api_bp = Blueprint("hr_api", __name__, url_prefix="/api/hr")


def _parse_date(val: str | None) -> date | None:
    if not val:
        return None
    return date.fromisoformat(val.strip())


@hr_api_bp.post("/sync")
@login_required
def sync_hr():
    res = sync_hr_records_from_documents()
    record_audit("hr_sync", "Employee", details=str(res), commit=True)
    return jsonify(res)


@hr_api_bp.get("/employees")
@login_required
def list_employees():
    dept_id = request.args.get("department_id", type=int)
    q = Employee.query
    if dept_id:
        q = q.filter(Employee.department_id == dept_id)
    emps = q.order_by(Employee.full_name.asc()).all()
    return jsonify({"employees": [e.to_dict() for e in emps]})


@hr_api_bp.post("/employees")
@role_required("admin", "hr")
def create_employee():
    data = request.get_json(silent=True) or {}
    code = (data.get("employee_code") or "").strip().upper()
    name = (data.get("full_name") or "").strip()
    if not code or not name:
        return jsonify({"error": "employee_code and full_name are required"}), 400
    if Employee.query.filter_by(employee_code=code).first():
        return jsonify({"error": "Employee code already exists"}), 409

    emp = Employee(
        employee_code=code,
        full_name=name,
        department_id=data.get("department_id") or None,
        designation=(data.get("designation") or "").strip() or None,
        email=(data.get("email") or "").strip() or None,
        joining_date=_parse_date(data.get("joining_date")),
        exit_date=_parse_date(data.get("exit_date")),
        status=(data.get("status") or "Active").strip(),
    )
    db.session.add(emp)
    db.session.flush()
    record_audit("employee_created", "Employee", entity_id=emp.id, details=f"{code}: {name}")
    db.session.commit()
    return jsonify({"employee": emp.to_dict()}), 201


@hr_api_bp.get("/employees/<int:emp_id>/files")
@login_required
def employee_files(emp_id: int):
    rows = (
        DocumentClassification.query.filter(
            DocumentClassification.employee_id == emp_id,
            DocumentClassification.scope != "PERSONAL",
        )
        .order_by(DocumentClassification.id.desc())
        .all()
    )
    items = []
    for c in rows:
        d = c.to_dict()
        d["filename"] = c.file.filename if c.file else ""
        d["original_path"] = c.file.original_path if c.file else ""
        items.append(d)
    return jsonify({"files": items})


@hr_api_bp.get("/skills")
@login_required
def list_skills():
    emp_id = request.args.get("employee_id", type=int)
    q = SkillRecord.query
    if emp_id:
        q = q.filter(SkillRecord.employee_id == emp_id)
    rows = q.order_by(SkillRecord.id.desc()).all()
    return jsonify({"skills": [s.to_dict() for s in rows]})


@hr_api_bp.post("/skills")
@role_required("admin", "hr")
def create_skill():
    data = request.get_json(silent=True) or {}
    emp_id = data.get("employee_id")
    skill_name = (data.get("skill_name") or "").strip()
    if not emp_id or not skill_name:
        return jsonify({"error": "employee_id and skill_name are required"}), 400
    rec = SkillRecord(
        employee_id=int(emp_id),
        skill_name=skill_name,
        skill_category=(data.get("skill_category") or "Technical").strip(),
        skill_level=(data.get("skill_level") or "").strip() or None,
        certification=(data.get("certification") or "").strip() or None,
        assessment_date=_parse_date(data.get("assessment_date")),
        supporting_file_id=data.get("supporting_file_id") or None,
        verification_status=data.get("verification_status") or "Verified",
    )
    db.session.add(rec)
    db.session.flush()
    record_audit("skill_created", "SkillRecord", entity_id=rec.id)
    db.session.commit()
    return jsonify({"skill": rec.to_dict()}), 201


@hr_api_bp.get("/trainings")
@login_required
def list_trainings():
    emp_id = request.args.get("employee_id", type=int)
    dept_id = request.args.get("department_id", type=int)
    q = TrainingRecord.query
    if emp_id:
        q = q.filter(TrainingRecord.employee_id == emp_id)
    if dept_id:
        q = q.filter(TrainingRecord.department_id == dept_id)
    rows = q.order_by(TrainingRecord.id.desc()).all()
    return jsonify({"trainings": [t.to_dict() for t in rows]})


@hr_api_bp.post("/trainings")
@role_required("admin", "hr")
def create_training():
    data = request.get_json(silent=True) or {}
    emp_id = data.get("employee_id")
    subject = (data.get("subject") or "").strip()
    if not emp_id or not subject:
        return jsonify({"error": "employee_id and subject are required"}), 400
    rec = TrainingRecord(
        employee_id=int(emp_id),
        department_id=data.get("department_id") or None,
        subject=subject,
        training_date=_parse_date(data.get("training_date")),
        duration=(data.get("duration") or "").strip() or None,
        provider=(data.get("provider") or "").strip() or None,
        certificate_ref=(data.get("certificate_ref") or "").strip() or None,
        supporting_file_id=data.get("supporting_file_id") or None,
        verification_status=data.get("verification_status") or "Verified",
    )
    db.session.add(rec)
    db.session.flush()
    record_audit("training_created", "TrainingRecord", entity_id=rec.id)
    db.session.commit()
    return jsonify({"training": rec.to_dict()}), 201


@hr_api_bp.get("/appraisals")
@role_required("admin", "hr")
def list_appraisals():
    """Confidential appraisal data restricted strictly to Admin and HR roles."""
    emp_id = request.args.get("employee_id", type=int)
    year = request.args.get("year", type=int)
    q = AppraisalRecord.query
    if emp_id:
        q = q.filter(AppraisalRecord.employee_id == emp_id)
    if year:
        q = q.filter(AppraisalRecord.appraisal_year == year)
    rows = q.order_by(AppraisalRecord.appraisal_year.desc(), AppraisalRecord.id.desc()).all()
    return jsonify({"appraisals": [a.to_dict() for a in rows]})


@hr_api_bp.post("/appraisals")
@role_required("admin", "hr")
def create_appraisal():
    data = request.get_json(silent=True) or {}
    emp_id = data.get("employee_id")
    yr = data.get("appraisal_year")
    if not emp_id or not yr:
        return jsonify({"error": "employee_id and appraisal_year are required"}), 400
    rec = AppraisalRecord(
        employee_id=int(emp_id),
        department_id=data.get("department_id") or None,
        appraisal_year=int(yr),
        appraisal_date=_parse_date(data.get("appraisal_date")),
        evaluation_summary=(data.get("evaluation_summary") or "").strip() or None,
        rating=(data.get("rating") or "").strip() or None,
        is_confidential=True,
        supporting_file_id=data.get("supporting_file_id") or None,
        verification_status=data.get("verification_status") or "Verified",
    )
    db.session.add(rec)
    db.session.flush()
    record_audit("appraisal_created", "AppraisalRecord", entity_id=rec.id)
    db.session.commit()
    return jsonify({"appraisal": rec.to_dict()}), 201


@hr_api_bp.get("/department-documents")
@login_required
def department_documents():
    dept_code = request.args.get("department_code")
    dept_id = request.args.get("department_id", type=int)
    cy = request.args.get("calendar_year")
    fy = request.args.get("financial_year")
    doc_type = request.args.get("doc_type")
    docs = get_department_documents(
        dept_code=dept_code,
        department_id=dept_id,
        calendar_year=cy,
        financial_year=fy,
        doc_type=doc_type,
    )
    return jsonify({"documents": docs})

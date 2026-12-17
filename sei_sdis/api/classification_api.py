"""Classification, Verification, and Customer Master REST APIs."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from sei_sdis.classification import (
    build_classification_hierarchy,
    classify_file,
    classify_pending_files,
    verify_classification,
)
from sei_sdis.extensions import db
from sei_sdis.models.classification import Customer, CustomerAlias, DocumentClassification
from sei_sdis.models.files import FileRecord
from sei_sdis.security.audit import record_audit
from sei_sdis.security.auth import can_view_personal_files, get_current_user, login_required, role_required

classification_api_bp = Blueprint("classification_api", __name__, url_prefix="/api/classification")


@classification_api_bp.post("/run")
@login_required
def run_classification():
    data = request.get_json(silent=True) or {}
    limit = min(500, max(1, int(data.get("limit", 200))))
    res = classify_pending_files(limit=limit)
    record_audit("classification_batch", "DocumentClassification", details=str(res), commit=True)
    return jsonify(res)


@classification_api_bp.post("/<int:file_id>/reclassify")
@login_required
def reclassify_one(file_id: int):
    rec = db.session.get(FileRecord, file_id)
    if not rec:
        return jsonify({"error": "File not found"}), 404
    cls = classify_file(rec, commit=True)
    return jsonify({"classification": cls.to_dict()})


@classification_api_bp.put("/<int:file_id>/verify")
@login_required
def verify_one(file_id: int):
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        cls = verify_classification(
            file_id=file_id,
            verified_by=user.username if user else "user",
            scope=data.get("scope"),
            document_year=data.get("document_year"),
            document_date_str=data.get("document_date"),
            department_id=data.get("department_id"),
            customer_id=data.get("customer_id"),
            employee_id=data.get("employee_id"),
            document_category=data.get("document_category"),
            document_type=data.get("document_type"),
            verification_status=data.get("verification_status", "Verified"),
        )
        record_audit("classification_verified", "DocumentClassification", entity_id=cls.id, commit=True)
        return jsonify({"classification": cls.to_dict()})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@classification_api_bp.get("/list")
@login_required
def list_classifications():
    user = get_current_user()
    include_personal = request.args.get("include_personal") == "true" and can_view_personal_files(user)
    scope = (request.args.get("scope") or "").strip()
    year = (request.args.get("year") or "").strip()

    q = DocumentClassification.query
    if not include_personal:
        q = q.filter(DocumentClassification.scope != "PERSONAL")
    if scope:
        if scope == "PERSONAL" and not can_view_personal_files(user):
            return jsonify({"error": "Personal scope access restricted"}), 403
        q = q.filter(DocumentClassification.scope == scope)
    if year:
        q = q.filter(DocumentClassification.document_year == year)

    rows = q.order_by(DocumentClassification.id.desc()).limit(200).all()
    items = []
    for c in rows:
        d = c.to_dict()
        d["filename"] = c.file.filename if c.file else ""
        d["original_path"] = c.file.original_path if c.file else ""
        d["file_format"] = c.file.file_format if c.file else ""
        d["mime_type"] = c.file.mime_type if c.file else ""
        d["file_size"] = c.file.file_size if c.file else 0
        items.append(d)
    return jsonify({"classifications": items})


@classification_api_bp.get("/hierarchy")
@login_required
def get_hierarchy():
    user = get_current_user()
    include_personal = request.args.get("include_personal") == "true" and can_view_personal_files(user)
    return jsonify({"hierarchy": build_classification_hierarchy(include_personal=include_personal)})


@classification_api_bp.get("/customers")
@login_required
def list_customers():
    customers = Customer.query.order_by(Customer.name.asc()).all()
    return jsonify({"customers": [c.to_dict() for c in customers]})


@classification_api_bp.post("/customers")
@login_required
def create_customer():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Customer name is required"}), 400
    if Customer.query.filter_by(name=name).first():
        return jsonify({"error": "Customer already exists"}), 409

    cust = Customer(
        name=name,
        code=(data.get("code") or "").strip() or None,
        industry=(data.get("industry") or "").strip() or None,
        contact_person=(data.get("contact_person") or "").strip() or None,
        contact_email=(data.get("contact_email") or "").strip() or None,
        notes=(data.get("notes") or "").strip() or None,
    )
    db.session.add(cust)
    db.session.flush()

    for alias in data.get("aliases") or []:
        clean = str(alias).strip()
        if clean and not CustomerAlias.query.filter_by(alias=clean).first():
            db.session.add(CustomerAlias(customer_id=cust.id, alias=clean))

    record_audit("customer_created", "Customer", entity_id=cust.id, details=name)
    db.session.commit()
    return jsonify({"customer": cust.to_dict()}), 201


@classification_api_bp.post("/customers/<int:customer_id>/aliases")
@login_required
def add_customer_alias(customer_id: int):
    cust = db.session.get(Customer, customer_id)
    if not cust:
        return jsonify({"error": "Customer not found"}), 404
    data = request.get_json(silent=True) or {}
    alias = (data.get("alias") or "").strip()
    if not alias:
        return jsonify({"error": "Alias text required"}), 400
    if CustomerAlias.query.filter_by(alias=alias).first():
        return jsonify({"error": "Alias already exists"}), 409
    db.session.add(CustomerAlias(customer_id=cust.id, alias=alias))
    record_audit("customer_alias_added", "Customer", entity_id=cust.id, details=alias)
    db.session.commit()
    return jsonify({"customer": cust.to_dict()})

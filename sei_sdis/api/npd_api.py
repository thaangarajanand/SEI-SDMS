"""NPD – New Product Development REST API."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from sei_sdis.extensions import db
from sei_sdis.models.projects import NPDDocumentLink, NPDProduct
from sei_sdis.modules.npd_engine import get_npd_product_history, sync_npd_from_documents
from sei_sdis.security.audit import record_audit
from sei_sdis.security.auth import login_required

npd_api_bp = Blueprint("npd_api", __name__, url_prefix="/api/npd")


@npd_api_bp.get("/products")
@login_required
def list_products():
    prods = NPDProduct.query.order_by(NPDProduct.id.desc()).all()
    return jsonify({"products": [p.to_dict() for p in prods]})


@npd_api_bp.post("/products")
@login_required
def create_product():
    data = request.get_json(silent=True) or {}
    code = (data.get("product_code") or "").strip().upper()
    name = (data.get("product_name") or "").strip()
    if not code or not name:
        return jsonify({"error": "product_code and product_name are required"}), 400
    if NPDProduct.query.filter_by(product_code=code).first():
        return jsonify({"error": "Product code already exists"}), 409

    prod = NPDProduct(
        product_code=code,
        product_name=name,
        customer_id=data.get("customer_id") or None,
        project_id=data.get("project_id") or None,
        development_stage=(data.get("development_stage") or "Concept").strip(),
        specifications=(data.get("specifications") or "").strip() or None,
        revision=(data.get("revision") or "Rev 0").strip(),
    )
    db.session.add(prod)
    db.session.flush()
    record_audit("npd_product_created", "NPDProduct", entity_id=prod.id, details=f"{code}: {name}")
    db.session.commit()
    return jsonify({"product": prod.to_dict()}), 201


@npd_api_bp.get("/products/<int:product_id>")
@login_required
def get_product_detail(product_id: int):
    try:
        return jsonify({"product": get_npd_product_history(product_id)})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@npd_api_bp.post("/products/<int:product_id>/link-file")
@login_required
def link_file(product_id: int):
    prod = db.session.get(NPDProduct, product_id)
    if not prod:
        return jsonify({"error": "NPD product not found"}), 404
    data = request.get_json(silent=True) or {}
    file_id = data.get("file_id")
    if not file_id:
        return jsonify({"error": "file_id required"}), 400
    exists = NPDDocumentLink.query.filter_by(npd_product_id=product_id, file_id=int(file_id)).first()
    if not exists:
        db.session.add(
            NPDDocumentLink(
                npd_product_id=product_id,
                file_id=int(file_id),
                artifact_type=(data.get("artifact_type") or "Specification").strip(),
                notes=data.get("notes"),
            )
        )
        db.session.commit()
    return jsonify({"product": get_npd_product_history(product_id)})


@npd_api_bp.post("/sync")
@login_required
def sync_npd():
    res = sync_npd_from_documents()
    record_audit("npd_sync", "NPDProduct", details=str(res), commit=True)
    return jsonify(res)

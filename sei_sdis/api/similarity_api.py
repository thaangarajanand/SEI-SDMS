"""Similarity & Duplicate Detection REST API."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from sei_sdis.models.classification import DocumentClassification, SimilarityResult
from sei_sdis.security.audit import record_audit
from sei_sdis.security.auth import can_view_personal_files, get_current_user, login_required
from sei_sdis.similarity import run_similarity_analysis

similarity_api_bp = Blueprint("similarity_api", __name__, url_prefix="/api/similarity")


@similarity_api_bp.post("/run")
@login_required
def run_similarity():
    data = request.get_json(silent=True) or {}
    tfidf_thresh = float(data.get("tfidf_threshold", 0.65))
    name_thresh = float(data.get("filename_threshold", 0.78))
    summary = run_similarity_analysis(min_tfidf_threshold=tfidf_thresh, min_filename_threshold=name_thresh)
    record_audit("similarity_scan", "SimilarityResult", details=str(summary), commit=True)
    return jsonify(summary)


@similarity_api_bp.get("")
@login_required
def list_similarity():
    user = get_current_user()
    allow_personal = can_view_personal_files(user)
    rows = SimilarityResult.query.order_by(SimilarityResult.similarity_score.desc()).limit(300).all()

    exact = []
    similar = []
    for r in rows:
        if not allow_personal:
            ca = r.file_a.classification if r.file_a else None
            cb = r.file_b.classification if r.file_b else None
            if (ca and ca.scope == "PERSONAL") or (cb and cb.scope == "PERSONAL"):
                continue
        item = r.to_dict()
        if r.match_type == "exact_duplicate":
            exact.append(item)
        else:
            similar.append(item)

    return jsonify({"exact_duplicates": exact, "similar_documents": similar})

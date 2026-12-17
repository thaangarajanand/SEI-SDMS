"""Local AI (Colibrì) REST API."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from sei_sdis.extensions import get_current_app

from sei_sdis.ai import (
    ColibriClient,
    ai_classify_file,
    cancel_ai_job,
    compare_documents,
    get_ai_job_status,
    get_system_memory_status,
    load_ai_config,
    submit_ai_batch_job,
    summarize_file,
)
from sei_sdis.security.auth import login_required

ai_api_bp = Blueprint("ai_api", __name__, url_prefix="/api/ai")


@ai_api_bp.get("/status")
@login_required
def ai_status():
    client = ColibriClient()
    return jsonify({"ai": client.check_health(), "resources": get_system_memory_status()})


@ai_api_bp.post("/summarize/<int:file_id>")
@login_required
def ai_summarize(file_id: int):
    try:
        return jsonify(summarize_file(file_id))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@ai_api_bp.post("/classify/<int:file_id>")
@login_required
def ai_classify(file_id: int):
    try:
        return jsonify(ai_classify_file(file_id))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@ai_api_bp.post("/compare")
@login_required
def ai_compare():
    data = request.get_json(silent=True) or {}
    fa = data.get("file_a_id")
    fb = data.get("file_b_id")
    if not fa or not fb:
        return jsonify({"error": "file_a_id and file_b_id required"}), 400
    try:
        return jsonify(compare_documents(int(fa), int(fb)))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@ai_api_bp.post("/batch/summarize")
@login_required
def ai_batch_summarize():
    data = request.get_json(silent=True) or {}
    file_ids = [int(x) for x in (data.get("file_ids") or [])]
    if not file_ids:
        return jsonify({"error": "file_ids list required"}), 400
    cfg = load_ai_config()
    job_id = submit_ai_batch_job(
        get_current_app(),
        file_ids=file_ids,
        task_fn=summarize_file,
        batch_size=cfg.batch_size,
    )
    return jsonify({"job_id": job_id, "status": "running"}), 202


@ai_api_bp.get("/jobs/<job_id>")
@login_required
def ai_job_status(job_id: str):
    st = get_ai_job_status(job_id)
    if not st:
        return jsonify({"error": "Job not found"}), 404
    return jsonify({"job": st})


@ai_api_bp.post("/jobs/<job_id>/cancel")
@login_required
def ai_job_cancel(job_id: str):
    return jsonify({"cancel_requested": cancel_ai_job(job_id)})

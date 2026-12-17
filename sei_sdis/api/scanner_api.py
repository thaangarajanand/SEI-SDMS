"""File Scanner REST API."""
from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from sei_sdis.extensions import get_current_app
from sei_sdis.models.files import ProcessingError, ScanHistory
from sei_sdis.scanner import (
    cancel_scan,
    discover_accessible_locations,
    get_scan_progress,
    list_active_scans,
    scan_paths,
    start_background_processing,
    start_background_scan,
)
from sei_sdis.security.auth import get_current_user, login_required

scanner_api_bp = Blueprint("scanner_api", __name__, url_prefix="/api/scanner")


@scanner_api_bp.get("/locations")
@login_required
def list_locations():
    return jsonify(discover_accessible_locations())


@scanner_api_bp.post("/start")
@login_required
def start_scan():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    paths = data.get("paths") or []
    if isinstance(paths, str):
        paths = [p.strip() for p in paths.splitlines() if p.strip()]
    if not paths:
        return jsonify({"error": "At least one target drive or folder path is required"}), 400

    extra_excludes = set(data.get("excludes") or [])
    async_mode = bool(data.get("async", False))
    auto_process = bool(data.get("auto_process", False))
    username = user.username if user else "system"

    if async_mode:
        scan_uuid = start_background_scan(
            get_current_app(),
            target_paths=paths,
            started_by=username,
            extra_excludes=extra_excludes,
            auto_process=auto_process,
        )
        return jsonify({"scan_uuid": scan_uuid, "status": "running"}), 202

    scan_run = scan_paths(
        target_paths=paths,
        started_by=username,
        extra_excludes=extra_excludes,
        max_file_size_mb=int(current_app.config.get("SCAN_MAX_FILE_SIZE_MB", 250)),
        hash_chunk_size=int(current_app.config.get("SCAN_HASH_CHUNK_SIZE", 65536)),
        auto_process=auto_process,
    )
    return jsonify({"scan": scan_run.to_dict()}), 200


@scanner_api_bp.post("/process-pending")
@login_required
def process_pending():
    from sei_sdis.extraction.pipeline import extract_pending_files
    from sei_sdis.classification.pipeline import classify_pending_files
    from sei_sdis.security.audit import record_audit

    data = request.get_json(silent=True) or {}
    if data.get("async"):
        job_uuid = start_background_processing(get_current_app())
        return jsonify({"scan_uuid": job_uuid, "status": "extracting"}), 202

    ext_res = extract_pending_files(limit=5000)
    cls_res = classify_pending_files(limit=5000)
    summary = {
        "extracted": ext_res.get("processed", 0),
        "extraction_failed": ext_res.get("failed", 0),
        "classified": cls_res.get("classified", 0),
    }
    record_audit("scanner_process_pending", "FileRecord", details=str(summary), commit=True)
    return jsonify(summary)


@scanner_api_bp.get("/status/<scan_uuid>")
@login_required
def scan_status(scan_uuid: str):
    state = get_scan_progress(scan_uuid)
    if not state:
        return jsonify({"error": "Scan not found"}), 404
    return jsonify({"scan": state})


@scanner_api_bp.post("/cancel/<scan_uuid>")
@login_required
def scan_cancel(scan_uuid: str):
    ok = cancel_scan(scan_uuid)
    return jsonify({"cancel_requested": ok})


@scanner_api_bp.get("/history")
@login_required
def scan_history():
    runs = ScanHistory.query.order_by(ScanHistory.started_at.desc()).limit(50).all()
    errors = ProcessingError.query.order_by(ProcessingError.created_at.desc()).limit(50).all()
    return jsonify(
        {
            "active_scans": list_active_scans(),
            "history": [r.to_dict() for r in runs],
            "errors": [e.to_dict() for e in errors],
        }
    )

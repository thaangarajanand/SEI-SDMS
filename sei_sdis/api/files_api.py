"""Indexed Files, Secure Preview, Download, and Windows Local Open REST API."""
from __future__ import annotations

import csv
import io
import os
from pathlib import Path
from flask import Blueprint, jsonify, request, send_file

from sei_sdis.extensions import db
from sei_sdis.extraction import extract_pending_files, run_extraction_for_file
from sei_sdis.models.classification import DocumentClassification
from sei_sdis.models.files import FileRecord
from sei_sdis.scanner.formats import guess_mime_type
from sei_sdis.security.audit import record_audit
from sei_sdis.security.auth import can_view_personal_files, get_current_user, login_required

files_api_bp = Blueprint("files_api", __name__, url_prefix="/api/files")

INLINE_PDF_EXTS = {".pdf"}
INLINE_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
INLINE_TEXT_EXTS = {".txt", ".md", ".log", ".json", ".xml", ".yaml", ".yml"}
INLINE_CSV_EXTS = {".csv"}
OFFICE_EXTS = {".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"}
LOCAL_APP_SAFE_EXTS = (
    INLINE_PDF_EXTS | INLINE_IMAGE_EXTS | INLINE_TEXT_EXTS | INLINE_CSV_EXTS | OFFICE_EXTS
)
BLOCKED_EXECUTABLE_EXTS = {
    ".exe", ".bat", ".cmd", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".wsf",
    ".msi", ".scr", ".com", ".pif", ".reg", ".dll", ".sys", ".py", ".sh",
}


def _resolve_authorized_file(file_id: int) -> tuple[FileRecord | None, Path | None, tuple[dict, int] | None]:
    """Validate file ID, RBAC, absolute original path, existence, and read permissions."""
    # Reject any attempt to pass arbitrary filesystem paths via query/body parameters
    if "path" in request.args or "file_path" in request.args:
        return None, None, ({"error": "Direct filesystem paths are forbidden; use file ID only."}, 400)

    user = get_current_user()
    rec = db.session.get(FileRecord, file_id)
    if not rec:
        return None, None, ({"error": "File record not found in database."}, 404)

    if rec.classification and rec.classification.scope == "PERSONAL" and not can_view_personal_files(user):
        return None, None, ({"error": "Access restricted for personal document."}, 403)

    path = Path(rec.original_path)
    if not path.is_absolute():
        return rec, None, ({"error": "Invalid stored file path (not absolute)."}, 400)

    # Prevent traversal segments in stored path
    if ".." in path.parts:
        return rec, None, ({"error": "Path traversal segment rejected."}, 403)

    try:
        if not path.exists() or not path.is_file():
            return rec, None, ({"error": f"Original file is missing on disk: {rec.filename}"}, 404)
        # Verify actual read permission before serving
        with path.open("rb") as fh:
            fh.read(1)
    except PermissionError:
        return rec, None, ({"error": f"Permission denied: cannot read file '{rec.filename}'."}, 403)
    except OSError as exc:
        return rec, None, ({"error": f"File is inaccessible: {exc}"}, 403)

    return rec, path, None


def _determine_preview_mode(ext: str) -> str:
    ext = (ext or "").lower()
    if ext in INLINE_PDF_EXTS:
        return "pdf"
    if ext in INLINE_IMAGE_EXTS:
        return "image"
    if ext in INLINE_CSV_EXTS:
        return "csv"
    if ext in INLINE_TEXT_EXTS:
        return "text"
    if ext in OFFICE_EXTS:
        return "office"
    return "unsupported"


@files_api_bp.get("")
@login_required
def list_files():
    user = get_current_user()
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(100, max(1, int(request.args.get("per_page", 50))))
    category = (request.args.get("category") or "").strip()
    unsupported_only = request.args.get("unsupported") == "true"
    include_personal = request.args.get("include_personal") == "true" and can_view_personal_files(user)

    query = FileRecord.query.outerjoin(DocumentClassification, DocumentClassification.file_id == FileRecord.id)
    if not include_personal:
        query = query.filter((DocumentClassification.scope != "PERSONAL") | (DocumentClassification.id.is_(None)))
    if category:
        query = query.filter(FileRecord.format_category == category)
    if unsupported_only:
        query = query.filter(FileRecord.extraction_supported.is_(False))

    total = query.count()
    items = query.order_by(FileRecord.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
    return jsonify(
        {
            "total": total,
            "page": page,
            "per_page": per_page,
            "files": [f.to_dict(include_content_preview=True) for f in items],
        }
    )


@files_api_bp.get("/<int:file_id>")
@login_required
def get_file_detail(file_id: int):
    user = get_current_user()
    rec = db.session.get(FileRecord, file_id)
    if not rec:
        return jsonify({"error": "File not found"}), 404
    if rec.classification and rec.classification.scope == "PERSONAL" and not can_view_personal_files(user):
        return jsonify({"error": "Access restricted for personal document"}), 403
    data = rec.to_dict(include_content_preview=True)
    if rec.content:
        data["extracted_text"] = rec.content.extracted_text
        data["source_references_json"] = rec.content.source_references_json
        data["extracted_entities_json"] = rec.content.extracted_entities_json
        data["extraction_method"] = rec.content.extraction_method
        data["verification_state"] = rec.content.verification_state
    if rec.file_meta:
        data["metadata"] = {
            "author": rec.file_meta.author,
            "title": rec.file_meta.title,
            "page_count": rec.file_meta.page_count,
            "word_count": rec.file_meta.word_count,
            "width_px": rec.file_meta.width_px,
            "height_px": rec.file_meta.height_px,
            "exif_date": rec.file_meta.exif_date,
            "extra_json": rec.file_meta.extra_json,
        }
    return jsonify({"file": data})


@files_api_bp.get("/<int:file_id>/preview-data")
@login_required
def get_file_preview_data(file_id: int):
    rec, path, err = _resolve_authorized_file(file_id)
    if err:
        payload, code = err
        return jsonify(payload), code

    assert rec is not None and path is not None
    ext = (rec.extension or path.suffix).lower()
    mode = _determine_preview_mode(ext)
    mime = rec.mime_type or guess_mime_type(rec.filename, ext)

    result: dict = {
        "file": rec.to_dict(include_content_preview=True),
        "mime_type": mime,
        "preview_mode": mode,
        "can_open_local": (os.name == "nt") and (ext in LOCAL_APP_SAFE_EXTS) and (ext not in BLOCKED_EXECUTABLE_EXTS),
        "view_url": f"/api/files/{rec.id}/view",
        "download_url": f"/api/files/{rec.id}/download",
    }

    if mode == "text":
        raw = path.read_text(encoding="utf-8", errors="replace")[:200000]
        result["text_preview"] = raw
    elif mode == "csv":
        raw = path.read_text(encoding="utf-8", errors="replace")[:200000]
        rows = []
        for idx, row in enumerate(csv.reader(io.StringIO(raw))):
            rows.append(row)
            if idx >= 200:
                break
        result["csv_rows"] = rows
    elif mode == "office" and rec.content and rec.content.extracted_text:
        result["text_preview"] = rec.content.extracted_text[:50000]

    record_audit("file_previewed", "FileRecord", entity_id=rec.id, details=f"mode={mode}", commit=True)
    return jsonify(result)


@files_api_bp.get("/<int:file_id>/view")
@login_required
def view_inline_file(file_id: int):
    """Serve PDF, Image, or Text/CSV inline inside browser by database ID only."""
    rec, path, err = _resolve_authorized_file(file_id)
    if err:
        payload, code = err
        return jsonify(payload), code

    assert rec is not None and path is not None
    ext = (rec.extension or path.suffix).lower()
    mode = _determine_preview_mode(ext)
    if mode not in {"pdf", "image", "text", "csv"}:
        return (
            jsonify(
                {
                    "error": f"Inline browser preview is not supported for '{rec.file_format}'. Use download instead."
                }
            ),
            415,
        )

    mime = rec.mime_type or guess_mime_type(rec.filename, ext)
    if mode in {"text", "csv"}:
        mime = "text/plain; charset=utf-8"

    record_audit("file_viewed_inline", "FileRecord", entity_id=rec.id, commit=True)
    return send_file(str(path), mimetype=mime, as_attachment=False, download_name=os.path.basename(rec.original_path))


@files_api_bp.get("/<int:file_id>/download")
@login_required
def download_original_file(file_id: int):
    """Serve the original file read-only as a download attachment using database ID only."""
    rec, path, err = _resolve_authorized_file(file_id)
    if err:
        payload, code = err
        return jsonify(payload), code

    assert rec is not None and path is not None
    mime = rec.mime_type or guess_mime_type(rec.filename, rec.extension)
    record_audit("file_downloaded", "FileRecord", entity_id=rec.id, commit=True)
    return send_file(str(path), mimetype=mime, as_attachment=True, download_name=os.path.basename(rec.original_path))


@files_api_bp.post("/<int:file_id>/open-local")
@login_required
def open_in_local_app(file_id: int):
    """Windows-only explicit user action to launch a non-executable document in its local desktop app."""
    if os.name != "nt":
        return jsonify({"error": "Local desktop opening is only supported on Windows."}), 400

    data = request.get_json(silent=True) or {}
    if not data.get("confirm"):
        return jsonify({"error": "Explicit user confirmation is required to launch a local application."}), 400

    rec, path, err = _resolve_authorized_file(file_id)
    if err:
        payload, code = err
        return jsonify(payload), code

    assert rec is not None and path is not None
    ext = (rec.extension or path.suffix).lower()
    if ext in BLOCKED_EXECUTABLE_EXTS or ext not in LOCAL_APP_SAFE_EXTS:
        return jsonify({"error": f"Launching '{ext or 'unknown'}' locally is blocked for security."}), 403

    try:
        os.startfile(str(path))  # type: ignore[attr-defined]
    except OSError as exc:
        return jsonify({"error": f"Windows could not open '{rec.filename}': {exc}"}), 500

    record_audit("file_opened_local", "FileRecord", entity_id=rec.id, details=str(path), commit=True)
    return jsonify({"status": "opened", "filename": rec.filename})


@files_api_bp.post("/extract")
@login_required
def extract_batch():
    data = request.get_json(silent=True) or {}
    limit = min(500, max(1, int(data.get("limit", 100))))
    summary = extract_pending_files(limit=limit)
    record_audit("extraction_batch", "DocumentContent", details=str(summary), commit=True)
    return jsonify(summary)


@files_api_bp.post("/<int:file_id>/extract")
@login_required
def extract_single(file_id: int):
    rec = db.session.get(FileRecord, file_id)
    if not rec:
        return jsonify({"error": "File not found"}), 404
    content = run_extraction_for_file(rec, commit=True)
    return jsonify(
        {
            "file_id": rec.id,
            "processing_status": rec.processing_status,
            "verification_state": content.verification_state,
            "extraction_method": content.extraction_method,
            "ocr_used": content.ocr_used,
            "keywords": content.keywords,
        }
    )

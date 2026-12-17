"""Admin, Department management, Settings, Audit Logs, Backup & File Move Approval APIs."""
from __future__ import annotations

import os
from flask import Blueprint, current_app, jsonify, request

from sei_sdis.extensions import db
from sei_sdis.models.classification import FileMoveRequest
from sei_sdis.models.core import AppSetting, AuditLog, BackupRecord, Department
from sei_sdis.security.audit import record_audit
from sei_sdis.security.auth import get_current_user, login_required, role_required
from sei_sdis.security.backup import (
    approve_and_execute_move,
    create_backup,
    preview_file_move,
    restore_backup,
)

admin_api_bp = Blueprint("admin_api", __name__, url_prefix="/api/admin")


@admin_api_bp.get("/departments")
@login_required
def list_departments():
    depts = Department.query.order_by(Department.id.asc()).all()
    return jsonify({"departments": [d.to_dict() for d in depts]})


@admin_api_bp.post("/departments")
@role_required("admin")
def create_department():
    data = request.get_json(silent=True) or {}
    code = (data.get("code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    if not code or not name:
        return jsonify({"error": "Department code and name are required"}), 400
    if Department.query.filter((Department.code == code) | (Department.name == name)).first():
        return jsonify({"error": "Department code or name already exists"}), 409

    dept = Department(
        code=code,
        name=name,
        description=(data.get("description") or "").strip() or None,
        is_core=False,
        is_active=True,
    )
    db.session.add(dept)
    db.session.flush()
    record_audit("department_created", "Department", entity_id=dept.id, details=f"{code}: {name}")
    db.session.commit()
    return jsonify({"department": dept.to_dict()}), 201


@admin_api_bp.put("/departments/<int:dept_id>")
@role_required("admin")
def update_department(dept_id: int):
    dept = db.session.get(Department, dept_id)
    if not dept:
        return jsonify({"error": "Department not found"}), 404
    data = request.get_json(silent=True) or {}
    if "name" in data and data["name"].strip():
        dept.name = data["name"].strip()
    if "description" in data:
        dept.description = (data["description"] or "").strip() or None
    if "is_active" in data:
        dept.is_active = bool(data["is_active"])
    record_audit("department_updated", "Department", entity_id=dept.id, details=f"Updated {dept.name}")
    db.session.commit()
    return jsonify({"department": dept.to_dict()})


@admin_api_bp.get("/settings")
@role_required("admin")
def get_settings():
    settings = AppSetting.query.order_by(AppSetting.category, AppSetting.key).all()
    return jsonify(
        {
            "settings": [
                {
                    "key": s.key,
                    "value": "********" if s.is_secret else s.value,
                    "category": s.category,
                    "is_secret": s.is_secret,
                }
                for s in settings
            ]
        }
    )


@admin_api_bp.put("/settings")
@role_required("admin")
def update_settings():
    data = request.get_json(silent=True) or {}
    updates = data.get("settings") or data
    if not isinstance(updates, dict):
        return jsonify({"error": "Settings object required"}), 400

    for key, val in updates.items():
        setting = AppSetting.query.filter_by(key=str(key)).first()
        if setting:
            setting.value = str(val)
        else:
            db.session.add(AppSetting(key=str(key), value=str(val), category="custom"))
    record_audit("settings_updated", "AppSetting", details=f"Keys updated: {', '.join(updates.keys())}")
    db.session.commit()
    return jsonify({"status": "updated"})


@admin_api_bp.get("/audit-logs")
@role_required("admin", "management")
def list_audit_logs():
    limit = min(int(request.args.get("limit", 100)), 500)
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return jsonify({"logs": [l.to_dict() for l in logs]})


@admin_api_bp.get("/backups")
@role_required("admin")
def list_backups():
    backups = BackupRecord.query.order_by(BackupRecord.created_at.desc()).all()
    return jsonify({"backups": [b.to_dict() for b in backups]})


@admin_api_bp.post("/backups")
@role_required("admin")
def trigger_backup():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        rec = create_backup(created_by=user.username if user else "admin", notes=data.get("notes"))
        return jsonify({"backup": rec.to_dict()}), 201
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@admin_api_bp.post("/backups/<int:backup_id>/restore")
@role_required("admin")
def trigger_restore(backup_id: int):
    user = get_current_user()
    try:
        result = restore_backup(backup_id, restored_by=user.username if user else "admin")
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@admin_api_bp.get("/file-moves")
@role_required("admin")
def list_file_moves():
    moves = FileMoveRequest.query.order_by(FileMoveRequest.created_at.desc()).limit(200).all()
    return jsonify({"moves": [m.to_dict() for m in moves]})


@admin_api_bp.post("/file-moves/preview")
@login_required
def create_move_preview():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    file_id = data.get("file_id")
    target_dir = (data.get("target_directory") or "").strip()
    if not file_id or not target_dir:
        return jsonify({"error": "file_id and target_directory are required"}), 400
    try:
        req = preview_file_move(
            int(file_id), target_dir, requested_by=user.username if user else "user", notes=data.get("notes")
        )
        return jsonify({"move_request": req.to_dict()}), 201
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@admin_api_bp.post("/file-moves/<int:request_id>/approve")
@role_required("admin")
def approve_move(request_id: int):
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    execute = bool(data.get("execute", False))
    try:
        req = approve_and_execute_move(request_id, approved_by=user.username if user else "admin", execute=execute)
        return jsonify({"move_request": req.to_dict()})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@admin_api_bp.get("/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "app": current_app.config["APP_SHORT_NAME"],
            "pid": os.getpid(),
        }
    )

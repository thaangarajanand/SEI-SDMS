"""Project Management Intelligence REST API."""
from __future__ import annotations

from datetime import date
from flask import Blueprint, jsonify, request

from sei_sdis.extensions import db
from sei_sdis.models.projects import (
    PROJECT_STATUSES,
    Project,
    ProjectDocumentLink,
    ProjectMilestone,
    ProjectStatusHistory,
)
from sei_sdis.modules.project_engine import (
    change_project_status,
    get_project_dashboard_metrics,
    identify_projects_from_documents,
)
from sei_sdis.security.audit import record_audit
from sei_sdis.security.auth import get_current_user, login_required

projects_api_bp = Blueprint("projects_api", __name__, url_prefix="/api/projects")


def _d(val: str | None) -> date | None:
    return date.fromisoformat(val.strip()) if val and val.strip() else None


@projects_api_bp.get("")
@login_required
def list_projects():
    status = request.args.get("status")
    dept_id = request.args.get("department_id", type=int)
    cust_id = request.args.get("customer_id", type=int)
    q = Project.query
    if status:
        q = q.filter(Project.status == status)
    if dept_id:
        q = q.filter(Project.department_id == dept_id)
    if cust_id:
        q = q.filter(Project.customer_id == cust_id)
    rows = q.order_by(Project.id.desc()).all()
    return jsonify({"projects": [p.to_dict() for p in rows], "statuses": PROJECT_STATUSES})


@projects_api_bp.get("/dashboard")
@login_required
def project_dashboard():
    return jsonify(get_project_dashboard_metrics())


@projects_api_bp.post("")
@login_required
def create_project():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    code = (data.get("project_code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    status = (data.get("status") or "Planning").strip()
    if not code or not name:
        return jsonify({"error": "project_code and name are required"}), 400
    if status not in PROJECT_STATUSES:
        return jsonify({"error": f"Invalid status '{status}'"}), 400
    if Project.query.filter_by(project_code=code).first():
        return jsonify({"error": "Project code already exists"}), 409

    proj = Project(
        project_code=code,
        name=name,
        customer_id=data.get("customer_id") or None,
        department_id=data.get("department_id") or None,
        owner_name=(data.get("owner_name") or "").strip() or None,
        start_date=_d(data.get("start_date")),
        expected_completion_date=_d(data.get("expected_completion_date")),
        description=(data.get("description") or "").strip() or None,
        category=(data.get("category") or "Engineering").strip(),
        status=status,
        is_verified=bool(data.get("is_verified", True)),
    )
    db.session.add(proj)
    db.session.flush()
    db.session.add(
        ProjectStatusHistory(
            project_id=proj.id,
            old_status=None,
            new_status=status,
            changed_by=user.username if user else "system",
            reason="Project created",
        )
    )
    record_audit("project_created", "Project", entity_id=proj.id, details=f"{code}: {name}")
    db.session.commit()
    return jsonify({"project": proj.to_dict()}), 201


@projects_api_bp.get("/<int:project_id>")
@login_required
def get_project_detail(project_id: int):
    proj = db.session.get(Project, project_id)
    if not proj:
        return jsonify({"error": "Project not found"}), 404
    data = proj.to_dict()
    data["milestones"] = [m.to_dict() for m in proj.milestones]
    data["status_history"] = [
        h.to_dict() for h in sorted(proj.status_history, key=lambda x: x.changed_at, reverse=True)
    ]
    data["documents"] = [
        {
            "file_id": lnk.file_id,
            "filename": lnk.file.filename if lnk.file else "",
            "link_type": lnk.link_type,
            "is_verified": lnk.is_verified,
        }
        for lnk in proj.document_links
    ]
    return jsonify({"project": data})


@projects_api_bp.put("/<int:project_id>/status")
@login_required
def update_status(project_id: int):
    user = get_current_user()
    proj = db.session.get(Project, project_id)
    if not proj:
        return jsonify({"error": "Project not found"}), 404
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip()
    reason = (data.get("reason") or "").strip() or None
    try:
        change_project_status(proj, new_status, changed_by=user.username if user else "user", reason=reason)
        proj.is_verified = True
        record_audit("project_status_changed", "Project", entity_id=proj.id, details=f"-> {new_status}")
        db.session.commit()
        return jsonify({"project": proj.to_dict()})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@projects_api_bp.post("/<int:project_id>/milestones")
@login_required
def add_milestone(project_id: int):
    proj = db.session.get(Project, project_id)
    if not proj:
        return jsonify({"error": "Project not found"}), 404
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Milestone title required"}), 400
    ms = ProjectMilestone(
        project_id=proj.id,
        title=title,
        due_date=_d(data.get("due_date")),
        is_completed=bool(data.get("is_completed", False)),
        is_verified=bool(data.get("is_verified", False)),
        notes=data.get("notes"),
    )
    if ms.is_completed and not ms.completed_date:
        ms.completed_date = date.today()
    db.session.add(ms)
    db.session.flush()
    proj.recalculate_progress()
    db.session.commit()
    return jsonify({"milestone": ms.to_dict(), "progress_percent": proj.progress_percent}), 201


@projects_api_bp.put("/milestones/<int:milestone_id>")
@login_required
def update_milestone(milestone_id: int):
    ms = db.session.get(ProjectMilestone, milestone_id)
    if not ms:
        return jsonify({"error": "Milestone not found"}), 404
    data = request.get_json(silent=True) or {}
    if "is_completed" in data:
        ms.is_completed = bool(data["is_completed"])
        ms.completed_date = date.today() if ms.is_completed else None
    if "is_verified" in data:
        ms.is_verified = bool(data["is_verified"])
    ms.project.recalculate_progress()
    db.session.commit()
    return jsonify({"milestone": ms.to_dict(), "progress_percent": ms.project.progress_percent})


@projects_api_bp.post("/<int:project_id>/link-file")
@login_required
def link_project_file(project_id: int):
    proj = db.session.get(Project, project_id)
    if not proj:
        return jsonify({"error": "Project not found"}), 404
    data = request.get_json(silent=True) or {}
    file_id = data.get("file_id")
    if not file_id:
        return jsonify({"error": "file_id required"}), 400
    exists = ProjectDocumentLink.query.filter_by(project_id=proj.id, file_id=int(file_id)).first()
    if not exists:
        db.session.add(
            ProjectDocumentLink(
                project_id=proj.id,
                file_id=int(file_id),
                link_type=(data.get("link_type") or "related").strip(),
                is_verified=bool(data.get("is_verified", True)),
            )
        )
        db.session.commit()
    return jsonify({"status": "linked"})


@projects_api_bp.post("/identify")
@login_required
def identify_projects():
    user = get_current_user()
    res = identify_projects_from_documents(actor=user.username if user else "system")
    record_audit("projects_identified", "Project", details=str(res), commit=True)
    return jsonify(res)

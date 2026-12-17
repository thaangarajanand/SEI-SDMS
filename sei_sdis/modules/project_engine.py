"""Project Management Intelligence: Identification, 8-Status Workflow, Verified Milestones, Dashboard."""
from __future__ import annotations

import json
from datetime import date, timedelta

from sei_sdis.extensions import db
from sei_sdis.models.classification import DocumentClassification
from sei_sdis.models.projects import (
    PROJECT_STATUSES,
    Project,
    ProjectDocumentLink,
    ProjectMilestone,
    ProjectStatusHistory,
)


def change_project_status(project: Project, new_status: str, changed_by: str, reason: str | None = None) -> Project:
    if new_status not in PROJECT_STATUSES:
        raise ValueError(f"Invalid project status '{new_status}'. Allowed: {', '.join(PROJECT_STATUSES)}")
    old = project.status
    if old != new_status:
        project.status = new_status
        if new_status == "Completed" and not project.actual_completion_date:
            project.actual_completion_date = date.today()
        db.session.add(
            ProjectStatusHistory(
                project_id=project.id,
                old_status=old,
                new_status=new_status,
                changed_by=changed_by,
                reason=reason,
            )
        )
    return project


def identify_projects_from_documents(actor: str = "system") -> dict:
    """Identify and link project-related documents. Never infers Completed status from old documents."""
    created = 0
    linked = 0

    cls_rows = DocumentClassification.query.filter(DocumentClassification.scope != "PERSONAL").all()
    for cls in cls_rows:
        file_rec = cls.file
        if not file_rec or not file_rec.content:
            continue
        ents = {}
        try:
            ents = json.loads(file_rec.content.extracted_entities_json or "{}")
        except ValueError:
            ents = {}

        proj_code = (ents.get("project_number") or "").strip().upper()
        proj_name = (ents.get("project_name") or "").strip()

        matched: Project | None = None
        if proj_code:
            matched = Project.query.filter_by(project_code=proj_code).first()
        if not matched and proj_name:
            matched = Project.query.filter(Project.name.ilike(proj_name)).first()

        if not matched:
            combined = f"{file_rec.filename}\n{(file_rec.content.extracted_text or '')[:8000]}".lower()
            for p in Project.query.all():
                if p.project_code.lower() in combined or p.name.lower() in combined:
                    matched = p
                    break

        if not matched and (proj_code or proj_name):
            code = proj_code or f"PRJ-{file_rec.id}"
            name = proj_name or code
            matched = Project(
                project_code=code,
                name=name,
                customer_id=cls.customer_id,
                department_id=cls.department_id,
                start_date=cls.document_date,
                status="Planning",  # Never infer Completed from old documents
                is_verified=False,
            )
            db.session.add(matched)
            db.session.flush()
            db.session.add(
                ProjectStatusHistory(
                    project_id=matched.id,
                    old_status=None,
                    new_status="Planning",
                    changed_by=actor,
                    reason=f"Auto-identified from {file_rec.filename}",
                )
            )
            created += 1

        if matched:
            exists = ProjectDocumentLink.query.filter_by(project_id=matched.id, file_id=file_rec.id).first()
            if not exists:
                db.session.add(
                    ProjectDocumentLink(
                        project_id=matched.id,
                        file_id=file_rec.id,
                        link_type="document",
                        is_verified=False,
                    )
                )
                linked += 1

    db.session.commit()
    return {"projects_created": created, "documents_linked": linked}


def get_project_dashboard_metrics() -> dict:
    projects = Project.query.all()
    today = date.today()
    horizon = today + timedelta(days=30)

    by_status = {s: 0 for s in PROJECT_STATUSES}
    dept_dist: dict[str, int] = {}
    cust_dist: dict[str, int] = {}
    upcoming = []
    overdue = []

    for p in projects:
        by_status[p.status] = by_status.get(p.status, 0) + 1
        dname = p.department.name if p.department else "Unassigned"
        cname = p.customer.name if p.customer else "Unassigned"
        dept_dist[dname] = dept_dist.get(dname, 0) + 1
        cust_dist[cname] = cust_dist.get(cname, 0) + 1

        if p.is_overdue(today):
            overdue.append(p.to_dict())
        elif (
            p.expected_completion_date
            and p.status not in {"Completed", "Cancelled"}
            and today <= p.expected_completion_date <= horizon
        ):
            upcoming.append(p.to_dict())

    return {
        "total_projects": len(projects),
        "active_projects": by_status["Planning"] + by_status["In Progress"] + by_status["Under Review"],
        "completed_projects": by_status["Completed"],
        "delayed_projects": by_status["Delayed"],
        "on_hold_projects": by_status["On Hold"],
        "under_review_projects": by_status["Under Review"],
        "by_status": by_status,
        "overdue_projects": overdue,
        "upcoming_deadlines": upcoming,
        "department_distribution": [{"department": k, "count": v} for k, v in dept_dist.items()],
        "customer_distribution": [{"customer": k, "count": v} for k, v in cust_dist.items()],
    }

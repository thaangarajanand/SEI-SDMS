"""Web UI routes for SEI-SDIS."""
from __future__ import annotations

from flask import Blueprint, redirect, render_template, request, session, url_for

from sei_sdis.models.core import User
from sei_sdis.security.audit import record_audit
from sei_sdis.security.auth import get_current_user, login_required, verify_password

web_bp = Blueprint("web", __name__)

NAV_SECTIONS = [
    ("dashboard", "Dashboard", "bi-speedometer2", "/"),
    ("scanner", "File Scanner", "bi-hdd-network", "/scanner"),
    ("intelligence", "Document Intelligence", "bi-file-earmark-text", "/intelligence"),
    ("classification", "Classification", "bi-diagram-3", "/classification"),
    ("departments", "Departments", "bi-building", "/departments"),
    ("customers", "Customers", "bi-people", "/customers"),
    ("employees", "Employees", "bi-person-badge", "/employees"),
    ("skill_matrix", "Skill Matrix", "bi-award", "/skill-matrix"),
    ("training", "Training", "bi-journal-check", "/training"),
    ("appraisal", "Appraisal", "bi-clipboard-data", "/appraisal"),
    ("npd", "NPD Management", "bi-cpu", "/npd"),
    ("projects", "Project Management", "bi-kanban", "/projects"),
    ("similarity", "Similar Documents", "bi-files", "/similarity"),
    ("unrecognized", "Unrecognized Files", "bi-question-square", "/unrecognized"),
    ("search", "Advanced Search", "bi-search", "/search"),
    ("analytics", "Analytics", "bi-bar-chart-line", "/analytics"),
    ("reports", "Reports", "bi-file-earmark-spreadsheet", "/reports"),
    ("backup", "Backup", "bi-shield-check", "/backup"),
    ("settings", "Settings", "bi-gear", "/settings"),
]


@web_bp.app_context_processor
def inject_ui_context():
    return {"nav_sections": NAV_SECTIONS, "current_user": get_current_user()}


@web_bp.route("/login", methods=["GET", "POST"])
def login():
    if get_current_user():
        return redirect(url_for("web.dashboard"))
    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = User.query.filter_by(username=username).first()
        if user and user.is_active and verify_password(user.password_hash, password):
            session.clear()
            session["user_id"] = user.id
            record_audit("login_success", "User", entity_id=user.id, details="Web login", user=user, commit=True)
            next_url = request.args.get("next") or url_for("web.dashboard")
            return redirect(next_url)
        error = "Invalid username or password."
    return render_template("login.html", error=error)


@web_bp.post("/logout")
@login_required
def logout():
    user = get_current_user()
    record_audit("logout", "User", entity_id=user.id if user else None, user=user, commit=True)
    session.clear()
    return redirect(url_for("web.login"))


@web_bp.get("/")
@login_required
def dashboard():
    return render_template("dashboard.html", active_page="dashboard", page_title="Management Dashboard")


@web_bp.get("/scanner")
@login_required
def scanner():
    return render_template("scanner.html", active_page="scanner", page_title="Whole-PC File Scanner")


@web_bp.get("/intelligence")
@login_required
def intelligence():
    return render_template("intelligence.html", active_page="intelligence", page_title="Document Intelligence")


@web_bp.get("/classification")
@login_required
def classification():
    return render_template("classification.html", active_page="classification", page_title="Document Classification")


@web_bp.get("/departments")
@login_required
def departments():
    return render_template("departments.html", active_page="departments", page_title="Department Intelligence")


@web_bp.get("/customers")
@login_required
def customers():
    return render_template("customers.html", active_page="customers", page_title="Customer Master & Hierarchy")


@web_bp.get("/employees")
@login_required
def employees():
    return render_template("employees.html", active_page="employees", page_title="Employee Master Records")


@web_bp.get("/skill-matrix")
@login_required
def skill_matrix():
    return render_template("skill_matrix.html", active_page="skill_matrix", page_title="Employee Skill Matrix")


@web_bp.get("/training")
@login_required
def training():
    return render_template("training.html", active_page="training", page_title="Training Management")


@web_bp.get("/appraisal")
@login_required
def appraisal():
    return render_template("appraisal.html", active_page="appraisal", page_title="Confidential Appraisals")


@web_bp.get("/npd")
@login_required
def npd():
    return render_template("npd.html", active_page="npd", page_title="NPD – New Product Development")


@web_bp.get("/projects")
@login_required
def projects():
    return render_template("projects.html", active_page="projects", page_title="Project Management Intelligence")


@web_bp.get("/similarity")
@login_required
def similarity():
    return render_template("similarity.html", active_page="similarity", page_title="Similarity & Duplicate Detection")


@web_bp.get("/unrecognized")
@login_required
def unrecognized():
    return render_template("unrecognized.html", active_page="unrecognized", page_title="Unrecognized & Unsupported Files")


@web_bp.get("/search")
@login_required
def search():
    return render_template("search.html", active_page="search", page_title="Advanced & Natural-Language Search")


@web_bp.get("/analytics")
@login_required
def analytics():
    return render_template("analytics.html", active_page="analytics", page_title="Enterprise Analytics")


@web_bp.get("/reports")
@login_required
def reports():
    return render_template("reports.html", active_page="reports", page_title="Management Reports (Excel & PDF)")


@web_bp.get("/backup")
@login_required
def backup():
    return render_template("backup.html", active_page="backup", page_title="Backup, Recovery & Approved Moves")


@web_bp.get("/settings")
@login_required
def settings():
    return render_template("settings.html", active_page="settings", page_title="System & Local AI Settings")


@web_bp.get("/files/<int:file_id>/preview")
@login_required
def document_preview(file_id: int):
    return render_template(
        "document_preview.html",
        active_page="intelligence",
        page_title="Document Preview",
        file_id=file_id,
    )

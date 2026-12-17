"""Analytics & Downloadable Reports (Excel/PDF) REST API."""
from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from sei_sdis.reporting import generate_management_excel, generate_management_pdf, get_full_analytics
from sei_sdis.security.audit import record_audit
from sei_sdis.security.auth import login_required

reports_api_bp = Blueprint("reports_api", __name__, url_prefix="/api/reports")


@reports_api_bp.get("/analytics")
@login_required
def analytics_data():
    dept_id = request.args.get("department_id", type=int)
    year = request.args.get("year")
    return jsonify(get_full_analytics(department_id=dept_id, year=year))


@reports_api_bp.get("/export/excel")
@login_required
def export_excel():
    dept_id = request.args.get("department_id", type=int)
    year = request.args.get("year")
    payload = generate_management_excel(department_id=dept_id, year=year)
    record_audit("report_exported", "Report", details="Excel management workbook", commit=True)
    return Response(
        payload,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=sei_sdis_management_report.xlsx"},
    )


@reports_api_bp.get("/export/pdf")
@login_required
def export_pdf():
    kind = request.args.get("kind", "management")
    payload = generate_management_pdf(report_kind=kind)
    record_audit("report_exported", "Report", details=f"PDF report ({kind})", commit=True)
    return Response(
        payload,
        mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=sei_sdis_{kind}_report.pdf"},
    )

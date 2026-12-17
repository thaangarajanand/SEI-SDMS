"""PDF management & project report generator using ReportLab."""
from __future__ import annotations

import io
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from sei_sdis.models.projects import Project
from sei_sdis.reporting.analytics import get_full_analytics


def generate_management_pdf(report_kind: str = "management") -> bytes:
    analytics = get_full_analytics()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="SAI ELITE INDIA – SEI-SDIS Report")
    styles = getSampleStyleSheet()

    story: list[Flowable] = [
        Paragraph("SAI ELITE INDIA – SMART DOCUMENT INTELLIGENCE SYSTEM", styles["Title"]),
        Paragraph(
            f"Report Type: {report_kind.title()} Intelligence Report | Generated: "
            f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]

    if report_kind == "projects":
        p_metrics = analytics["projects"]
        story.append(Paragraph("Project Portfolio Summary", styles["Heading2"]))
        summary_rows = [
            ["Metric", "Count"],
            ["Total Projects", str(p_metrics["total_projects"])],
            ["Active Projects", str(p_metrics["active_projects"])],
            ["Completed Projects", str(p_metrics["completed_projects"])],
            ["Delayed Projects", str(p_metrics["delayed_projects"])],
            ["On Hold", str(p_metrics["on_hold_projects"])],
            ["Under Review", str(p_metrics["under_review_projects"])],
        ]
        t = Table(summary_rows, colWidths=[240, 120])
        t.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2537")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ])
        )
        story.extend([t, Spacer(1, 14), Paragraph("Projects Register", styles["Heading2"])])
        proj_rows = [["Code", "Name", "Status", "Progress %", "Overdue"]]
        for p in Project.query.order_by(Project.id.asc()).all():
            d = p.to_dict()
            proj_rows.append([
                d["project_code"],
                d["name"][:38],
                d["status"],
                f"{d['progress_percent']}%",
                "Yes" if d["is_overdue"] else "No",
            ])
        pt = Table(proj_rows, colWidths=[90, 175, 90, 65, 55])
        pt.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16324a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ])
        )
        story.append(pt)
    else:
        totals = analytics["totals"]
        story.append(Paragraph("Enterprise Knowledge Overview", styles["Heading2"]))
        kpi_rows = [["Metric", "Value"]] + [
            [k.replace("_", " ").title(), str(v)] for k, v in totals.items()
        ]
        t = Table(kpi_rows, colWidths=[260, 140])
        t.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2537")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ])
        )
        story.extend([t, Spacer(1, 14), Paragraph("Department Breakdown (Company Scope Only)", styles["Heading2"])])
        dept_rows = [["Department", "Files", "Storage (Bytes)"]] + [
            [r["department"], str(r["files"]), str(r["storage_bytes"])] for r in analytics["department_breakdown"]
        ]
        if len(dept_rows) == 1:
            dept_rows.append(["No classified company files yet", "0", "0"])
        dt = Table(dept_rows, colWidths=[220, 90, 130])
        dt.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16324a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ])
        )
        story.append(dt)

    doc.build(story)
    return buf.getvalue()

"""Excel (.xlsx) report generator using openpyxl."""
from __future__ import annotations

import io
import openpyxl
from openpyxl.styles import Font, PatternFill

from sei_sdis.models.classification import DocumentClassification
from sei_sdis.models.projects import Project
from sei_sdis.reporting.analytics import get_full_analytics


def _style_header(ws, row_idx: int = 1) -> None:
    fill = PatternFill(start_color="0F2537", end_color="0F2537", fill_type="solid")
    font = Font(color="FFFFFF", bold=True)
    for cell in ws[row_idx]:
        cell.fill = fill
        cell.font = font


def generate_management_excel(department_id: int | None = None, year: str | None = None) -> bytes:
    analytics = get_full_analytics(department_id=department_id, year=year)
    wb = openpyxl.Workbook()

    # Sheet 1: Management Summary
    ws_sum = wb.active
    assert ws_sum is not None
    ws_sum.title = "Management Summary"
    ws_sum.append(["SAI ELITE INDIA – SMART DOCUMENT INTELLIGENCE SYSTEM", "Value"])
    _style_header(ws_sum, 1)
    for k, v in analytics["totals"].items():
        ws_sum.append([k.replace("_", " ").title(), v])

    # Sheet 2: Department Analytics
    ws_dept = wb.create_sheet("Department Analytics")
    ws_dept.append(["Department", "Company File Count", "Storage (Bytes)"])
    _style_header(ws_dept, 1)
    for row in analytics["department_breakdown"]:
        ws_dept.append([row["department"], row["files"], row["storage_bytes"]])

    # Sheet 3: Projects
    ws_proj = wb.create_sheet("Projects")
    ws_proj.append(["Project Code", "Name", "Department", "Customer", "Status", "Progress %", "Expected Completion", "Overdue"])
    _style_header(ws_proj, 1)
    for p in Project.query.order_by(Project.id.asc()).all():
        d = p.to_dict()
        ws_proj.append([
            d["project_code"],
            d["name"],
            d["department_name"] or "-",
            d["customer_name"] or "-",
            d["status"],
            d["progress_percent"],
            d["expected_completion_date"] or "-",
            "Yes" if d["is_overdue"] else "No",
        ])

    # Sheet 4: Company Document Index (excludes PERSONAL)
    ws_docs = wb.create_sheet("Company Documents")
    ws_docs.append(["File ID", "Filename", "Year", "Financial Year", "Department", "Customer", "Type", "Verification"])
    _style_header(ws_docs, 1)
    q = DocumentClassification.query.filter(DocumentClassification.scope != "PERSONAL")
    if department_id:
        q = q.filter(DocumentClassification.department_id == department_id)
    if year:
        q = q.filter(DocumentClassification.document_year == str(year))
    for c in q.limit(5000).all():
        ws_docs.append([
            c.file.file_uid if c.file else "",
            c.file.filename if c.file else "",
            c.document_year,
            c.financial_year or "-",
            c.department.name if c.department else "-",
            c.customer.name if c.customer else "-",
            c.document_type,
            c.verification_status,
        ])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()

"""Phase 11 tests: Analytics accuracy, Excel export, and PDF report generation."""
from __future__ import annotations

import io
import openpyxl


def test_analytics_and_excel_pdf_exports(admin_client, tmp_path):
    rdir = tmp_path / "rep_docs"
    rdir.mkdir()
    (rdir / "prod_report_2025.txt").write_text(
        "Production Report\nDate: 2025-07-01\nWork Instruction SOP verified.\n",
        encoding="utf-8",
    )
    (rdir / "personal_trip.txt").write_text(
        "Personal vacation holiday photo notes.\n",
        encoding="utf-8",
    )

    admin_client.post("/api/scanner/start", json={"paths": [str(rdir)], "async": False})
    admin_client.post("/api/files/extract", json={"limit": 50})
    admin_client.post("/api/classification/run", json={"limit": 50})
    admin_client.post("/api/projects", json={"project_code": "PRJ-REP-1", "name": "Report Test Project", "status": "In Progress"})

    # Analytics matches DB records and excludes PERSONAL from company breakdown
    an = admin_client.get("/api/reports/analytics").get_json()
    assert an["totals"]["total_files"] == 2
    assert an["totals"]["company_classified_filtered"] == 1
    assert an["projects"]["total_projects"] == 1

    # Excel export returns valid multi-sheet .xlsx excluding PERSONAL files
    xl = admin_client.get("/api/reports/export/excel")
    assert xl.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(xl.data))
    assert {"Management Summary", "Department Analytics", "Projects", "Company Documents"} <= set(wb.sheetnames)
    docs_rows = list(wb["Company Documents"].iter_rows(values_only=True))
    filenames = [r[1] for r in docs_rows[1:]]
    assert "prod_report_2025.txt" in filenames
    assert "personal_trip.txt" not in filenames

    # PDF exports return valid PDF header
    pdf_m = admin_client.get("/api/reports/export/pdf?kind=management")
    assert pdf_m.status_code == 200
    assert pdf_m.data.startswith(b"%PDF")

    pdf_p = admin_client.get("/api/reports/export/pdf?kind=projects")
    assert pdf_p.status_code == 200
    assert pdf_p.data.startswith(b"%PDF")

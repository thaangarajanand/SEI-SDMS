"""Phase 3 tests: PDF, DOCX, XLSX, CSV, Image metadata, STEP CAD, and entity extraction."""
from __future__ import annotations

import json
import fitz
from docx import Document as DocxDocument
import openpyxl
from PIL import Image


def test_multi_format_extraction_and_entities(admin_client, tmp_path):
    docs_dir = tmp_path / "extract_docs"
    docs_dir.mkdir()

    # 1. PDF with business date, customer, invoice number
    pdf_path = docs_dir / "INV_ABC_2025.pdf"
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text(
        (50, 72),
        "SAI ELITE INDIA\nCustomer: ABC Engineering Ltd\nInvoice No: INV-2025-0089\nDate: 2025-04-18\nAmount: INR 45,000.00\n",
    )
    pdf.save(str(pdf_path))
    pdf.close()

    # 2. DOCX with project & employee
    docx_path = docs_dir / "NPD_FX5U_Spec.docx"
    d = DocxDocument()
    d.add_heading("FX5U Automation Controller Specification", level=1)
    d.add_paragraph("Project Name: FX5U Line Automation\nProject No: PRJ-NPD-2025-01")
    d.add_paragraph("Employee Name: Rajesh Kumar\nDate: 12 Mar 2025")
    d.save(str(docx_path))

    # 3. XLSX BOM
    xlsx_path = docs_dir / "Assembly_BOM.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "BOM"
    ws.append(["Part No", "Description", "Qty"])
    ws.append(["SEI-101", "Aluminum Bracket", 4])
    wb.save(str(xlsx_path))
    wb.close()

    # 4. PNG image metadata (no fabricated OCR text if Tesseract absent)
    img_path = docs_dir / "fixture_photo.png"
    Image.new("RGB", (120, 80), color=(30, 80, 140)).save(str(img_path))

    # 5. Unsupported proprietary CAD
    prt_path = docs_dir / "housing.prt"
    prt_path.write_bytes(b"\x01\x02\x03PROPRIETARY_CAD")

    scan_res = admin_client.post("/api/scanner/start", json={"paths": [str(docs_dir)], "async": False})
    assert scan_res.status_code == 200

    ext_res = admin_client.post("/api/files/extract", json={"limit": 50})
    assert ext_res.status_code == 200
    assert ext_res.get_json()["processed"] == 5

    files_res = admin_client.get("/api/files?per_page=50").get_json()["files"]
    by_name = {f["filename"]: f for f in files_res}

    # Check PDF details & entities
    pdf_detail = admin_client.get(f"/api/files/{by_name['INV_ABC_2025.pdf']['id']}").get_json()["file"]
    ents = json.loads(pdf_detail["extracted_entities_json"])
    assert ents["customer_name"] == "ABC Engineering Ltd"
    assert ents["invoice_number"] == "INV-2025-0089"
    assert ents["document_date"] == "2025-04-18"
    assert "Page 1" in pdf_detail["source_references_json"]

    # Check DOCX details
    docx_detail = admin_client.get(f"/api/files/{by_name['NPD_FX5U_Spec.docx']['id']}").get_json()["file"]
    d_ents = json.loads(docx_detail["extracted_entities_json"])
    assert d_ents["project_number"] == "PRJ-NPD-2025-01"
    assert d_ents["employee_name"] == "Rajesh Kumar"

    # Check XLSX
    xlsx_detail = admin_client.get(f"/api/files/{by_name['Assembly_BOM.xlsx']['id']}").get_json()["file"]
    assert "Aluminum Bracket" in xlsx_detail["extracted_text"]

    # Check Image dimensions recorded
    img_detail = admin_client.get(f"/api/files/{by_name['fixture_photo.png']['id']}").get_json()["file"]
    assert img_detail["metadata"]["width_px"] == 120
    assert img_detail["metadata"]["height_px"] == 80

    # Check Unsupported CAD never fabricates content
    prt_detail = admin_client.get(f"/api/files/{by_name['housing.prt']['id']}").get_json()["file"]
    assert prt_detail["extracted_text"] == ""
    assert prt_detail["verification_state"] == "Unknown"

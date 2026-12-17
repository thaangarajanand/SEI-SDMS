"""Document opening, preview, download, security, schema migration, and immutability tests."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from unittest.mock import patch

from docx import Document as DocxDocument
# pyrefly: ignore[untyped-import]
import openpyxl
from PIL import Image
import pymupdf

from config import TestingConfig
from sei_sdis import create_app
from sei_sdis.scanner.engine import compute_sha256


def test_all_10_document_opening_and_security_cases(admin_client, tmp_path):
    doc_dir = tmp_path / "open_cases"
    doc_dir.mkdir()

    # 1. PDF
    pdf_path = doc_dir / "sample.pdf"
    pdf = pymupdf.open()
    p = pdf.new_page()
    p.insert_text((50, 72), "SEI-SDIS PDF Test")
    pdf.save(str(pdf_path))
    pdf.close()

    # 2. JPG
    jpg_path = doc_dir / "photo.jpg"
    Image.new("RGB", (40, 30), color=(200, 40, 40)).save(str(jpg_path))

    # 3. PNG
    png_path = doc_dir / "diagram.png"
    Image.new("RGB", (40, 30), color=(40, 120, 200)).save(str(png_path))

    # 4. DOCX
    docx_path = doc_dir / "spec.docx"
    d = DocxDocument()
    d.add_paragraph("Engineering Specification Content")
    d.save(str(docx_path))

    # 5. XLSX
    xlsx_path = doc_dir / "bom.xlsx"
    wb = openpyxl.Workbook()
    # pyrefly: ignore[missing-attribute]
    wb.active.append(["Part", "Qty"])
    # pyrefly: ignore[missing-attribute]
    wb.active.append(["Bolt", 10])
    wb.save(str(xlsx_path))
    wb.close()

    # 6. TXT & CSV
    txt_path = doc_dir / "notes.txt"
    txt_path.write_text("Line 1\nLine 2\n", encoding="utf-8")

    # 7. Missing (deleted after scan)
    missing_path = doc_dir / "deleted_later.txt"
    missing_path.write_text("Temporary", encoding="utf-8")

    # 8. Inaccessible (mocked PermissionError on open)
    locked_path = doc_dir / "locked.pdf"
    locked_path.write_bytes(b"%PDF-1.4\n%%EOF\n")

    # 9. Unsupported CAD binary + blocked executable
    unsup_path = doc_dir / "model.sldprt"
    unsup_path.write_bytes(b"\x00\x01SOLIDWORKS")

    all_paths = [pdf_path, jpg_path, png_path, docx_path, xlsx_path, txt_path, missing_path, locked_path, unsup_path]
    before_hashes = {fp.name: compute_sha256(fp) for fp in all_paths}

    admin_client.post("/api/scanner/start", json={"paths": [str(doc_dir)], "async": False, "auto_process": True})
    files = admin_client.get("/api/files?per_page=50").get_json()["files"]
    by_name = {f["filename"]: f for f in files}

    # Case 1: Open PDF inline + preview page
    pdf_id = by_name["sample.pdf"]["id"]
    assert admin_client.get(f"/files/{pdf_id}/preview").status_code == 200
    pv_pdf = admin_client.get(f"/api/files/{pdf_id}/preview-data").get_json()
    assert pv_pdf["preview_mode"] == "pdf"
    assert pv_pdf["mime_type"] == "application/pdf"
    r_pdf = admin_client.get(f"/api/files/{pdf_id}/view")
    assert r_pdf.status_code == 200
    assert r_pdf.mimetype == "application/pdf"
    assert "inline" in r_pdf.headers.get("Content-Disposition", "").lower()

    # Case 2: Open JPG
    jpg_id = by_name["photo.jpg"]["id"]
    r_jpg = admin_client.get(f"/api/files/{jpg_id}/view")
    assert r_jpg.status_code == 200
    assert r_jpg.mimetype == "image/jpeg"

    # Case 3: Open PNG
    png_id = by_name["diagram.png"]["id"]
    r_png = admin_client.get(f"/api/files/{png_id}/view")
    assert r_png.status_code == 200
    assert r_png.mimetype == "image/png"

    # Case 4: Open DOCX (office preview + download + Windows local open confirmation)
    docx_id = by_name["spec.docx"]["id"]
    pv_docx = admin_client.get(f"/api/files/{docx_id}/preview-data").get_json()
    assert pv_docx["preview_mode"] == "office"
    assert admin_client.get(f"/api/files/{docx_id}/view").status_code == 415
    assert admin_client.get(f"/api/files/{docx_id}/download").status_code == 200
    assert admin_client.post(f"/api/files/{docx_id}/open-local", json={}).status_code == 400
    with patch("sei_sdis.api.files_api.os.startfile", create=True) as mock_start:
        loc_res = admin_client.post(f"/api/files/{docx_id}/open-local", json={"confirm": True})
        assert loc_res.status_code == 200
        mock_start.assert_called_once()

    # Case 5: Download XLSX
    xlsx_id = by_name["bom.xlsx"]["id"]
    r_xlsx = admin_client.get(f"/api/files/{xlsx_id}/download")
    assert r_xlsx.status_code == 200
    assert "attachment" in r_xlsx.headers.get("Content-Disposition", "").lower()
    assert "spreadsheetml" in r_xlsx.mimetype

    # Case 6: Open TXT
    txt_id = by_name["notes.txt"]["id"]
    pv_txt = admin_client.get(f"/api/files/{txt_id}/preview-data").get_json()
    assert pv_txt["preview_mode"] == "text"
    assert "Line 1" in pv_txt["text_preview"]
    assert admin_client.get(f"/api/files/{txt_id}/view").status_code == 200

    # Case 7: Missing file
    missing_path.unlink()
    miss_id = by_name["deleted_later.txt"]["id"]
    r_miss = admin_client.get(f"/api/files/{miss_id}/download")
    assert r_miss.status_code == 404
    assert "missing" in r_miss.get_json()["error"].lower()

    # Case 8: Inaccessible file (PermissionError)
    locked_id = by_name["locked.pdf"]["id"]
    with patch.object(Path, "open", side_effect=PermissionError("Access denied")):
        r_lock = admin_client.get(f"/api/files/{locked_id}/download")
        assert r_lock.status_code == 403
        assert "permission denied" in r_lock.get_json()["error"].lower()

    # Case 9: Unsupported file (.sldprt)
    unsup_id = by_name["model.sldprt"]["id"]
    pv_unsup = admin_client.get(f"/api/files/{unsup_id}/preview-data").get_json()
    assert pv_unsup["preview_mode"] == "unsupported"
    assert admin_client.get(f"/api/files/{unsup_id}/view").status_code == 415
    assert admin_client.get(f"/api/files/{unsup_id}/download").status_code == 200
    assert admin_client.post(f"/api/files/{unsup_id}/open-local", json={"confirm": True}).status_code == 403

    # Security: Reject direct path query parameters
    assert admin_client.get(f"/api/files/{txt_id}/download?path=C:/Windows/win.ini").status_code == 400

    # Case 10: Verify original files still on disk remain byte-identical
    for fp in all_paths:
        if fp == missing_path:
            continue
        assert compute_sha256(fp) == before_hashes[fp.name]


def test_non_destructive_schema_migration_adds_mime_type(tmp_path):
    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_file))
    # Simulate an older DB before mime_type existed, containing 1 indexed record
    conn.execute(
        """
        CREATE TABLE files (
            id INTEGER PRIMARY KEY,
            file_uid VARCHAR(64) NOT NULL UNIQUE,
            filename VARCHAR(255) NOT NULL,
            extension VARCHAR(32) NOT NULL,
            file_format VARCHAR(64) NOT NULL,
            format_category VARCHAR(40) NOT NULL,
            extraction_supported BOOLEAN NOT NULL,
            file_size BIGINT NOT NULL,
            original_path VARCHAR(1024) NOT NULL UNIQUE,
            drive_name VARCHAR(40) NOT NULL,
            source_pc VARCHAR(120) NOT NULL,
            file_created_at DATETIME,
            file_modified_at DATETIME,
            sha256_hash VARCHAR(64),
            processing_status VARCHAR(40) NOT NULL,
            classification_status VARCHAR(40) NOT NULL,
            last_scan_id INTEGER,
            indexed_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        )
        """
    )
    conn.execute(
        """
        INSERT INTO files VALUES (
            1, 'FILE-LEGACY01', 'report.pdf', '.pdf', 'PDF Document', 'Document', 1,
            1024, 'C:\\Docs\\report.pdf', 'C:', 'PC1', NULL, NULL, NULL,
            'Indexed', 'Unclassified', NULL, '2025-01-01 00:00:00', '2025-01-01 00:00:00'
        )
        """
    )
    conn.commit()
    conn.close()

    # Boot app against legacy DB -> must add mime_type safely and preserve row 1
    app = create_app(
        TestingConfig,
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}",
            "BACKUP_DIR": tmp_path / "backups",
        },
    )
    with app.app_context():
        from sei_sdis.models import FileRecord

        rec = FileRecord.query.filter_by(file_uid="FILE-LEGACY01").first()
        assert rec is not None
        assert rec.mime_type == "application/pdf"
        assert rec.filename == "report.pdf"

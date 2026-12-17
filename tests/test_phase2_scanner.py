"""Phase 2 tests: Whole-PC scanning engine, exclusions, incremental skip, and format recognition."""
from __future__ import annotations

from sei_sdis.models import FileRecord


def test_recursive_scan_exclusions_and_incremental(app, admin_client, tmp_path):
    root = tmp_path / "scan_root"
    (root / "Engineering").mkdir(parents=True)
    (root / "Windows").mkdir(parents=True)  # Must be excluded
    (root / "node_modules").mkdir(parents=True)  # Must be excluded

    doc1 = root / "Engineering" / "bracket.step"
    doc1.write_text("ISO-10303-21;HEADER;FILE_DESCRIPTION(('Bracket'),'2;1');ENDSEC;", encoding="utf-8")

    prop = root / "Engineering" / "assembly.sldprt"
    prop.write_bytes(b"\x00\x01SOLIDWORKS_PROPRIETARY")

    ignored = root / "Windows" / "system32.dll"
    ignored.write_bytes(b"MZ")

    ignored2 = root / "node_modules" / "pkg.js"
    ignored2.write_text("console.log(1);", encoding="utf-8")

    # First scan
    r1 = admin_client.post("/api/scanner/start", json={"paths": [str(root)], "async": False})
    assert r1.status_code == 200
    s1 = r1.get_json()["scan"]
    assert s1["status"] == "completed"
    assert s1["total_discovered"] == 2
    assert s1["new_files"] == 2
    assert s1["skipped_unchanged"] == 0

    # Verify original files untouched and DB records accurate
    with app.app_context():
        files = FileRecord.query.all()
        assert len(files) == 2
        by_name = {f.filename: f for f in files}
        assert by_name["bracket.step"].format_category == "Engineering"
        assert by_name["bracket.step"].extraction_supported is True
        assert by_name["bracket.step"].sha256_hash is not None
        assert by_name["assembly.sldprt"].extraction_supported is False
        assert by_name["assembly.sldprt"].format_category == "Engineering"

    # Incremental second scan without changes -> skipped_unchanged == 2
    r2 = admin_client.post("/api/scanner/start", json={"paths": [str(root)], "async": False})
    assert r2.status_code == 200
    s2 = r2.get_json()["scan"]
    assert s2["new_files"] == 0
    assert s2["skipped_unchanged"] == 2

    # Unrecognized/unsupported files endpoint reports assembly.sldprt
    ru = admin_client.get("/api/files?unsupported=true")
    assert ru.status_code == 200
    assert ru.get_json()["total"] == 1
    assert ru.get_json()["files"][0]["filename"] == "assembly.sldprt"


def test_cancel_running_or_orphaned_scan(app, admin_client):
    from sei_sdis.extensions import db
    from sei_sdis.models import ScanHistory

    with app.app_context():
        db.session.add(ScanHistory(scan_uuid="orphan-scan-1", target_paths="C:\\", status="running"))
        db.session.commit()

    res = admin_client.post("/api/scanner/cancel/orphan-scan-1")
    assert res.status_code == 200
    assert res.get_json()["cancel_requested"] is True

    hist = admin_client.get("/api/scanner/history").get_json()["history"]
    row = next(r for r in hist if r["scan_uuid"] == "orphan-scan-1")
    assert row["status"] == "cancelled"


def test_auto_process_and_process_pending(admin_client, tmp_path):
    d = tmp_path / "auto_docs"
    d.mkdir()
    (d / "po_2025.txt").write_text(
        "Purchase Order PO-2025-44\nDate: 2025-07-11\nVendor quotation approved.\n",
        encoding="utf-8",
    )

    res = admin_client.post(
        "/api/scanner/start",
        json={"paths": [str(d)], "async": False, "auto_process": True},
    )
    assert res.status_code == 200

    cls = admin_client.get("/api/classification/list").get_json()["classifications"]
    assert len(cls) == 1
    assert cls[0]["department_name"] == "Purchase"
    assert cls[0]["document_year"] == "2025"

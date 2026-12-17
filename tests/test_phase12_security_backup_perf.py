"""Phase 12 tests: Security, Preview/Approved Move, Backup & Recovery, Performance, and End-to-End."""
from __future__ import annotations

import time
from sei_sdis.models import Department


def test_backup_restore_and_approved_file_move_security(app, admin_client, tmp_path):
    src_dir = tmp_path / "src_files"
    dst_dir = tmp_path / "organized"
    src_dir.mkdir()
    dst_dir.mkdir()

    f = src_dir / "qc_report.txt"
    f.write_text("Quality Inspection Report Date: 2025-08-01", encoding="utf-8")

    admin_client.post("/api/scanner/start", json={"paths": [str(src_dir)], "async": False})
    file_id = admin_client.get("/api/files").get_json()["files"][0]["id"]

    # Create backup BEFORE adding a temporary department
    b_res = admin_client.post("/api/admin/backups", json={"notes": "Pre-change snapshot"})
    assert b_res.status_code == 201
    backup_id = b_res.get_json()["backup"]["id"]

    # Mutate DB (add department)
    admin_client.post("/api/admin/departments", json={"code": "TEMP", "name": "Temp Dept"})
    with app.app_context():
        assert Department.query.filter_by(code="TEMP").first() is not None

    # Restore backup -> TEMP dept disappears
    r_res = admin_client.post(f"/api/admin/backups/{backup_id}/restore")
    assert r_res.status_code == 200
    with app.app_context():
        assert Department.query.filter_by(code="TEMP").first() is None

    # Create standard user -> cannot trigger backup, restore, or approve moves
    admin_client.post(
        "/api/auth/users",
        json={"username": "ops", "full_name": "Ops User", "password": "OpsPass@2026", "role": "user"},
    )
    u_client = app.test_client()
    u_client.post("/api/auth/login", json={"username": "ops", "password": "OpsPass@2026"})
    assert u_client.post("/api/admin/backups", json={}).status_code == 403

    # Preview move (does NOT move file yet!)
    prev = u_client.post(
        "/api/admin/file-moves/preview",
        json={"file_id": file_id, "target_directory": str(dst_dir), "notes": "Organize QA"},
    )
    assert prev.status_code == 201
    move_id = prev.get_json()["move_request"]["id"]
    assert f.exists()  # Still untouched!
    assert u_client.post(f"/api/admin/file-moves/{move_id}/approve", json={"execute": True}).status_code == 403

    # Admin approves and executes move
    app_res = admin_client.post(f"/api/admin/file-moves/{move_id}/approve", json={"execute": True})
    assert app_res.status_code == 200
    assert not f.exists()
    assert (dst_dir / "qc_report.txt").exists()


def test_bulk_scan_extract_classify_performance(admin_client, tmp_path):
    bulk_dir = tmp_path / "bulk_100"
    bulk_dir.mkdir()
    for idx in range(100):
        (bulk_dir / f"doc_{idx:03d}.txt").write_text(
            f"Production Work Instruction #{idx}\nDate: 2025-09-{(idx % 28) + 1:02d}\nBatch CNC assembly.",
            encoding="utf-8",
        )

    t0 = time.perf_counter()
    s_res = admin_client.post("/api/scanner/start", json={"paths": [str(bulk_dir)], "async": False})
    assert s_res.status_code == 200
    assert s_res.get_json()["scan"]["new_files"] == 100

    e_res = admin_client.post("/api/files/extract", json={"limit": 150})
    assert e_res.status_code == 200
    assert e_res.get_json()["processed"] == 100

    c_res = admin_client.post("/api/classification/run", json={"limit": 150})
    assert c_res.status_code == 200
    assert c_res.get_json()["classified"] == 100
    elapsed = time.perf_counter() - t0
    assert elapsed < 20.0

    # Dashboard figures match database records
    dash = admin_client.get("/api/dashboard/summary").get_json()
    assert dash["file_analytics"]["total_files"] == 100
    assert dash["file_analytics"]["company_files"] == 100

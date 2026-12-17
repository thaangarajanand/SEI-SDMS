"""Phase 9 tests: Advanced multi-filter & Natural-Language Search."""
from __future__ import annotations


def test_advanced_and_natural_language_search(admin_client, tmp_path):
    # Setup customer, departments, projects, and documents
    admin_client.post(
        "/api/classification/customers",
        json={"name": "ABC Company", "aliases": ["ABC Co"]},
    )
    depts = admin_client.get("/api/admin/departments").get_json()["departments"]
    npd_dept = next(d for d in depts if d["code"] == "NPD")
    prod_dept = next(d for d in depts if d["code"] == "PROD")

    admin_client.post(
        "/api/projects",
        json={
            "project_code": "PRJ-NPD-2025-10",
            "name": "NextGen Valve 2025",
            "department_id": npd_dept["id"],
            "status": "In Progress",
            "start_date": "2025-02-01",
        },
    )
    admin_client.post(
        "/api/projects",
        json={
            "project_code": "PRJ-PROD-DELAY",
            "name": "Conveyor Assembly",
            "department_id": prod_dept["id"],
            "status": "Delayed",
        },
    )

    sdir = tmp_path / "search_docs"
    sdir.mkdir()
    (sdir / "abc_invoice_2025.txt").write_text(
        "Tax Invoice\nCustomer: ABC Company\nInvoice No: INV-2025-99\nDate: 2025-05-01\n",
        encoding="utf-8",
    )
    (sdir / "fx5u_controller.txt").write_text(
        "FX5U automation ladder logic and wiring specification for production.",
        encoding="utf-8",
    )
    (sdir / "motor_mount.step").write_text(
        "ISO-10303-21;\nHEADER;FILE_DESCRIPTION(('Motor Mount'),'2;1');ENDSEC;",
        encoding="utf-8",
    )

    admin_client.post("/api/scanner/start", json={"paths": [str(sdir)], "async": False})
    admin_client.post("/api/files/extract", json={"limit": 50})
    admin_client.post("/api/classification/run", json={"limit": 50})

    # 1. "Show all NPD projects from 2025."
    r1 = admin_client.post("/api/search/natural-language", json={"query": "Show all NPD projects from 2025."}).get_json()
    assert r1["mode"] == "projects"
    assert len(r1["projects"]) == 1
    assert r1["projects"][0]["project_code"] == "PRJ-NPD-2025-10"

    # 2. "Show all delayed production projects."
    r2 = admin_client.post("/api/search/natural-language", json={"query": "Show all delayed production projects."}).get_json()
    assert r2["mode"] == "projects"
    assert len(r2["projects"]) == 1
    assert r2["projects"][0]["project_code"] == "PRJ-PROD-DELAY"

    # 3. "Find ABC Company invoices."
    r3 = admin_client.post("/api/search/natural-language", json={"query": "Find ABC Company invoices."}).get_json()
    assert r3["mode"] == "documents"
    assert any(d["filename"] == "abc_invoice_2025.txt" for d in r3["documents"])

    # 4. "Show all STEP files."
    r4 = admin_client.post("/api/search/natural-language", json={"query": "Show all STEP files."}).get_json()
    assert len(r4["documents"]) == 1
    assert r4["documents"][0]["filename"] == "motor_mount.step"

    # 5. "Find all documents related to FX5U automation."
    r5 = admin_client.post(
        "/api/search/natural-language",
        json={"query": "Find all documents related to FX5U automation."},
    ).get_json()
    assert any(d["filename"] == "fx5u_controller.txt" for d in r5["documents"])

    # 6. Original document download reference works
    open_url = r5["documents"][0]["open_url"]
    dl = admin_client.get(open_url)
    assert dl.status_code == 200
    assert b"FX5U automation" in dl.data

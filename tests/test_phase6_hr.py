"""Phase 6 tests: HR Intelligence (Employees, Skills, Training, Appraisals RBAC) & Dept FY/CY filtering."""
from __future__ import annotations


def test_hr_sync_skill_no_fabrication_and_appraisal_rbac(app, admin_client, tmp_path):
    # Create employee
    depts = admin_client.get("/api/admin/departments").get_json()["departments"]
    hr_dept = next(d for d in depts if d["code"] == "HR")
    re_emp = admin_client.post(
        "/api/hr/employees",
        json={
            "employee_code": "SEI-101",
            "full_name": "Anita Sharma",
            "department_id": hr_dept["id"],
            "designation": "Automation Engineer",
        },
    )
    assert re_emp.status_code == 201

    hr_dir = tmp_path / "hr_docs"
    hr_dir.mkdir()

    # Training doc with skills but NO explicit skill level -> skill_level must stay None
    tr = hr_dir / "anita_training_2025.txt"
    tr.write_text(
        "Training Certificate\nEmployee Name: Anita Sharma\n"
        "Training Subject: FX5U PLC Programming Workshop\n"
        "Duration: 16 Hours\nProvider: Mitsubishi Electric India\nDate: 2025-05-10\n",
        encoding="utf-8",
    )

    # Appraisal doc -> confidential
    ap = hr_dir / "anita_appraisal_2025.txt"
    ap.write_text(
        "Annual Performance Review & Appraisal\nEmployee Name: Anita Sharma\n"
        "Date: 2025-06-01\nRating: Exceeds Expectations\n"
        "Evaluation: Led PLC standardization.\n",
        encoding="utf-8",
    )

    admin_client.post("/api/scanner/start", json={"paths": [str(hr_dir)], "async": False})
    admin_client.post("/api/files/extract", json={"limit": 50})
    admin_client.post("/api/classification/run", json={"limit": 50})
    sync_res = admin_client.post("/api/hr/sync").get_json()
    assert sync_res["trainings_added"] == 1
    assert sync_res["skills_added"] >= 1
    assert sync_res["appraisals_added"] == 1

    # Verify skill level was NOT invented
    skills = admin_client.get("/api/hr/skills").get_json()["skills"]
    plc_skill = next(s for s in skills if s["skill_name"] in {"PLC", "FX5U"})
    assert plc_skill["skill_level"] is None

    # Create standard user and verify confidential appraisals return 403
    admin_client.post(
        "/api/auth/users",
        json={"username": "stduser", "full_name": "Standard User", "password": "StdUser@2026", "role": "user"},
    )
    u_client = app.test_client()
    u_client.post("/api/auth/login", json={"username": "stduser", "password": "StdUser@2026"})
    assert u_client.get("/api/hr/appraisals").status_code == 403
    assert admin_client.get("/api/hr/appraisals").status_code == 200

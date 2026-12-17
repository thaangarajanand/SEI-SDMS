"""Phase 8 tests: Project identification, 8-status workflow, verified milestones, status history."""
from __future__ import annotations

from datetime import date, timedelta


def test_project_identification_status_history_and_milestones(admin_client, tmp_path):
    pdir = tmp_path / "proj_docs"
    pdir.mkdir()
    doc = pdir / "PRJ_OLD_2021_Kickoff.txt"
    doc.write_text(
        "Project Name: Conveyor Line Retrofit\nProject No: PRJ-2021-99\n"
        "Date: 2021-07-10\nDepartment: Production\n",
        encoding="utf-8",
    )

    admin_client.post("/api/scanner/start", json={"paths": [str(pdir)], "async": False})
    admin_client.post("/api/files/extract", json={"limit": 50})
    admin_client.post("/api/classification/run", json={"limit": 50})

    id_res = admin_client.post("/api/projects/identify").get_json()
    assert id_res["projects_created"] == 1
    assert id_res["documents_linked"] == 1

    projs = admin_client.get("/api/projects").get_json()["projects"]
    p = projs[0]
    # Must NEVER infer Completed from an old 2021 document
    assert p["status"] == "Planning"
    assert p["project_code"] == "PRJ-2021-99"

    # Add two milestones: 1 completed+verified, 1 completed+unverified -> progress must be 50%
    m1 = admin_client.post(
        f"/api/projects/{p['id']}/milestones",
        json={"title": "Design Freeze", "is_completed": True, "is_verified": True},
    )
    assert m1.status_code == 201
    m2 = admin_client.post(
        f"/api/projects/{p['id']}/milestones",
        json={"title": "FAT Testing", "is_completed": True, "is_verified": False},
    )
    assert m2.status_code == 201
    assert m2.get_json()["progress_percent"] == 50.0

    # Invalid status rejected
    bad = admin_client.put(f"/api/projects/{p['id']}/status", json={"status": "Imaginary"})
    assert bad.status_code == 400

    # Valid status transition records status history
    s1 = admin_client.put(
        f"/api/projects/{p['id']}/status",
        json={"status": "Delayed", "reason": "Vendor material delay"},
    )
    assert s1.status_code == 200
    detail = admin_client.get(f"/api/projects/{p['id']}").get_json()["project"]
    assert len(detail["status_history"]) == 2
    assert detail["status_history"][0]["new_status"] == "Delayed"

    # Overdue project detection with past expected_completion_date
    yesterday = (date.today() - timedelta(days=2)).isoformat()
    op = admin_client.post(
        "/api/projects",
        json={
            "project_code": "PRJ-OVERDUE-1",
            "name": "Overdue Assembly",
            "status": "In Progress",
            "expected_completion_date": yesterday,
        },
    ).get_json()["project"]
    assert op["is_overdue"] is True

    dash = admin_client.get("/api/projects/dashboard").get_json()
    assert dash["total_projects"] == 2
    assert dash["delayed_projects"] == 1
    assert len(dash["overdue_projects"]) == 2

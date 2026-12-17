"""Phase 1 tests: Foundation, DB schema, 9 departments, auth, RBAC, and basic dashboard."""
from __future__ import annotations

from sei_sdis.models import Department, Role, User


def test_seed_departments_and_roles(app):
    with app.app_context():
        depts = Department.query.all()
        assert len(depts) == 9
        names = {d.name for d in depts}
        assert "HR – Human Resources" in names
        assert "NPD – New Product Development" in names
        assert "Testing & Quality" in names

        roles = {r.name for r in Role.query.all()}
        assert {"admin", "management", "hr", "user"} <= roles
        assert User.query.filter_by(username="admin").first() is not None


def test_auth_and_dashboard_routes(client, admin_client):
    # Unauthenticated API returns 401
    r = client.get("/api/dashboard/summary")
    assert r.status_code == 401

    # Authenticated admin reaches dashboard API & all 19 nav routes
    r2 = admin_client.get("/api/dashboard/summary")
    assert r2.status_code == 200
    data = r2.get_json()
    assert data["file_analytics"]["total_files"] == 0
    assert len(data["department_analytics"]) == 9

    for route in [
        "/", "/scanner", "/intelligence", "/classification", "/departments",
        "/customers", "/employees", "/skill-matrix", "/training", "/appraisal",
        "/npd", "/projects", "/similarity", "/unrecognized", "/search",
        "/analytics", "/reports", "/backup", "/settings",
    ]:
        resp = admin_client.get(route)
        assert resp.status_code == 200, f"Route failed: {route}"


def test_admin_can_create_department_and_user(admin_client, client):
    r = admin_client.post(
        "/api/admin/departments",
        json={"code": "MAINT", "name": "Maintenance", "description": "Plant maintenance"},
    )
    assert r.status_code == 201
    assert r.get_json()["department"]["code"] == "MAINT"

    # Create standard user and verify RBAC blocks admin endpoints
    ru = admin_client.post(
        "/api/auth/users",
        json={"username": "jdoe", "full_name": "John Doe", "password": "UserPass@2026", "role": "user"},
    )
    assert ru.status_code == 201

    client.post("/api/auth/logout")
    login_u = client.post("/api/auth/login", json={"username": "jdoe", "password": "UserPass@2026"})
    assert login_u.status_code == 200
    forbidden = client.post("/api/admin/departments", json={"code": "X", "name": "Blocked"})
    assert forbidden.status_code == 403

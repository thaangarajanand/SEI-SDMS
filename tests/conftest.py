"""Pytest fixtures for SEI-SDIS."""
from __future__ import annotations

import pytest

from config import TestingConfig
from sei_sdis import create_app
from sei_sdis.extensions import db


@pytest.fixture()
def app(tmp_path):
    db_file = tmp_path / "test_sei_sdis.db"
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    application = create_app(
        TestingConfig,
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}",
            "BACKUP_DIR": backup_dir,
            "ADMIN_USERNAME": "admin",
            "ADMIN_PASSWORD": "AdminTestPassword@2026",
        },
    )
    yield application
    with application.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_client(app):
    c = app.test_client()
    res = c.post(
        "/api/auth/login",
        json={"username": "admin", "password": "AdminTestPassword@2026"},
    )
    assert res.status_code == 200
    return c

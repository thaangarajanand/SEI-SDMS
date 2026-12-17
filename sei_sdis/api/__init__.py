"""Blueprint registration for REST APIs."""
from __future__ import annotations

from flask import Flask


def register_api_blueprints(app: Flask) -> None:
    from sei_sdis.api.auth_api import auth_api_bp
    from sei_sdis.api.admin_api import admin_api_bp
    from sei_sdis.api.dashboard_api import dashboard_api_bp
    from sei_sdis.api.scanner_api import scanner_api_bp
    from sei_sdis.api.files_api import files_api_bp
    from sei_sdis.api.classification_api import classification_api_bp
    from sei_sdis.api.similarity_api import similarity_api_bp
    from sei_sdis.api.hr_api import hr_api_bp
    from sei_sdis.api.npd_api import npd_api_bp
    from sei_sdis.api.projects_api import projects_api_bp
    from sei_sdis.api.search_api import search_api_bp
    from sei_sdis.api.ai_api import ai_api_bp
    from sei_sdis.api.reports_api import reports_api_bp

    app.register_blueprint(auth_api_bp)
    app.register_blueprint(admin_api_bp)
    app.register_blueprint(dashboard_api_bp)
    app.register_blueprint(scanner_api_bp)
    app.register_blueprint(files_api_bp)
    app.register_blueprint(classification_api_bp)
    app.register_blueprint(similarity_api_bp)
    app.register_blueprint(hr_api_bp)
    app.register_blueprint(npd_api_bp)
    app.register_blueprint(projects_api_bp)
    app.register_blueprint(search_api_bp)
    app.register_blueprint(ai_api_bp)
    app.register_blueprint(reports_api_bp)

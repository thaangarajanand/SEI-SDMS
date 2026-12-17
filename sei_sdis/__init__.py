"""Flask application factory for SEI-SDIS."""
from __future__ import annotations

from flask import Flask

from config import Config
from sei_sdis.api import register_api_blueprints
from sei_sdis.extensions import db
from sei_sdis.seed import seed_initial_data
from sei_sdis.web import web_bp


def create_app(config_class: type[Config] | None = None, config_overrides: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder="web/templates",
        static_folder="web/static",
    )
    app.config.from_object(config_class or Config)
    if config_overrides:
        app.config.update(config_overrides)

    db.init_app(app)

    # Import all models so SQLAlchemy metadata is complete before create_all
    import sei_sdis.models  # noqa: F401

    with app.app_context():
        db.create_all()
        from sei_sdis.schema_upgrade import apply_safe_schema_upgrades

        apply_safe_schema_upgrades()
        seed_initial_data()

    register_api_blueprints(app)
    app.register_blueprint(web_bp)

    return app

"""Database seeding for core departments, roles, initial admin user, and default settings."""
from __future__ import annotations

from flask import current_app

from sei_sdis.extensions import db
from sei_sdis.models.core import AppSetting, Department, Role, User
from sei_sdis.security.auth import hash_password

CORE_DEPARTMENTS = [
    ("HR", "HR – Human Resources", "Employee master records, training, appraisals, skill matrix, HR policies"),
    ("PROD", "Production", "Production reports, work instructions, manufacturing & planning records"),
    ("ACC", "Accounts", "Invoices, receipts, financial statements, tax & expense records"),
    ("PUR", "Purchase", "Purchase orders, supplier quotations, vendor & procurement documents"),
    ("STR", "Stores", "Inventory records, material receipts, stock & material issue records"),
    ("MKT", "Marketing", "Customer enquiries, quotations, presentations, sales & market research"),
    ("ASM", "Assembly", "Assembly drawings, BOMs, work instructions, assembly inspection reports"),
    ("QA", "Testing & Quality", "Inspection reports, test reports, calibration certificates, NCR, CAPA, ISO"),
    ("NPD", "NPD – New Product Development", "New product specs, CAD drawings, prototypes, ECOs, R&D reports"),
]

CORE_ROLES = [
    ("admin", "Full system administrator access"),
    ("management", "Executive & management analytics, projects, NPD, and company reports"),
    ("hr", "Human Resources access including confidential appraisals and employee records"),
    ("user", "Standard company document, search, scan, and project operational access"),
]


def seed_initial_data() -> None:
    """Idempotently populate core departments, roles, default settings, and initial admin user."""
    for code, name, desc in CORE_DEPARTMENTS:
        dept = Department.query.filter_by(code=code).first()
        if not dept:
            db.session.add(Department(code=code, name=name, description=desc, is_core=True, is_active=True))

    role_map: dict[str, Role] = {}
    for role_name, desc in CORE_ROLES:
        role = Role.query.filter_by(name=role_name).first()
        if not role:
            role = Role(name=role_name, description=desc)
            db.session.add(role)
            db.session.flush()
        role_map[role_name] = role

    if not User.query.first():
        admin_user = User(
            username=current_app.config["ADMIN_USERNAME"],
            full_name=current_app.config["ADMIN_FULL_NAME"],
            password_hash=hash_password(current_app.config["ADMIN_PASSWORD"]),
            role_id=role_map["admin"].id,
            is_active=True,
        )
        db.session.add(admin_user)

    default_settings = {
        "year_range_start": (str(current_app.config["INITIAL_YEAR_START"]), "classification", False),
        "year_range_end": (str(current_app.config["INITIAL_YEAR_END"]), "classification", False),
        "ai_enabled": (str(current_app.config["AI_ENABLED"]).lower(), "ai", False),
        "ai_base_url": (current_app.config["AI_BASE_URL"], "ai", False),
        "ai_model_name": (current_app.config["AI_MODEL_NAME"], "ai", False),
        "ai_timeout_seconds": (str(current_app.config["AI_TIMEOUT_SECONDS"]), "ai", False),
        "ai_max_context_length": (str(current_app.config["AI_MAX_CONTEXT_LENGTH"]), "ai", False),
        "ai_batch_size": (str(current_app.config["AI_BATCH_SIZE"]), "ai", False),
        "ai_concurrency": (str(current_app.config["AI_CONCURRENCY"]), "ai", False),
        "ai_confidence_threshold": (str(current_app.config["AI_CONFIDENCE_THRESHOLD"]), "ai", False),
        "ai_max_retries": (str(current_app.config["AI_MAX_RETRIES"]), "ai", False),
    }
    for key, (val, cat, is_secret) in default_settings.items():
        if not AppSetting.query.filter_by(key=key).first():
            db.session.add(AppSetting(key=key, value=val, category=cat, is_secret=is_secret))

    db.session.commit()

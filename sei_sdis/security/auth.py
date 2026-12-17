"""Authentication and Role-Based Access Control (RBAC) for SEI-SDIS."""
from __future__ import annotations

from functools import wraps
from typing import Callable

from flask import g, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from sei_sdis.extensions import db
from sei_sdis.models.core import User


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256:600000")


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def get_current_user() -> User | None:
    if hasattr(g, "_cached_current_user"):
        return g._cached_current_user
    user_id = session.get("user_id")
    user = db.session.get(User, user_id) if user_id else None
    if user and not user.is_active:
        session.clear()
        user = None
    g._cached_current_user = user
    return user


def is_api_request() -> bool:
    return request.path.startswith("/api/") or request.accept_mimetypes.best == "application/json"


def login_required(fn: Callable) -> Callable:
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if user is None:
            if is_api_request():
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("web.login", next=request.path))
        return fn(*args, **kwargs)

    return wrapper


def role_required(*allowed_roles: str) -> Callable:
    allowed = {r.lower() for r in allowed_roles}

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if user is None:
                if is_api_request():
                    return jsonify({"error": "Authentication required"}), 401
                return redirect(url_for("web.login", next=request.path))
            if user.role_name.lower() not in allowed:
                if is_api_request():
                    return jsonify({"error": "Insufficient permissions for this action"}), 403
                return (
                    "<h2>403 Forbidden</h2><p>You do not have permission to access this resource.</p>",
                    403,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def can_view_confidential_hr(user: User | None) -> bool:
    return bool(user and user.role_name.lower() in {"admin", "hr"})


def can_view_personal_files(user: User | None) -> bool:
    """Personal files are never exposed in company dashboards; only admin/owner explicit Personal view."""
    return bool(user and user.role_name.lower() == "admin")

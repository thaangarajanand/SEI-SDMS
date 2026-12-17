"""Phase 1 Auth & User API endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
from flask import Blueprint, jsonify, request, session

from sei_sdis.extensions import db
from sei_sdis.models.core import Role, User
from sei_sdis.security.audit import record_audit
from sei_sdis.security.auth import (
    get_current_user,
    hash_password,
    login_required,
    role_required,
    verify_password,
)

auth_api_bp = Blueprint("auth_api", __name__, url_prefix="/api/auth")


@auth_api_bp.post("/login")
def api_login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    user = User.query.filter_by(username=username).first()
    if not user or not user.is_active or not verify_password(user.password_hash, password):
        record_audit("login_failed", "User", details=f"Failed login attempt for username={username}")
        db.session.commit()
        return jsonify({"error": "Invalid username or password"}), 401

    session.clear()
    session["user_id"] = user.id
    user.last_login_at = datetime.now(timezone.utc)
    record_audit("login_success", "User", entity_id=user.id, details=f"User {user.username} logged in", user=user)
    db.session.commit()
    return jsonify({"user": user.to_dict()})


@auth_api_bp.post("/logout")
@login_required
def api_logout():
    user = get_current_user()
    record_audit("logout", "User", entity_id=user.id if user else None, user=user, commit=True)
    session.clear()
    return jsonify({"status": "logged_out"})


@auth_api_bp.get("/me")
def api_me():
    user = get_current_user()
    if not user:
        return jsonify({"authenticated": False, "user": None}), 200
    return jsonify({"authenticated": True, "user": user.to_dict()})


@auth_api_bp.get("/users")
@role_required("admin")
def list_users():
    users = User.query.order_by(User.id.asc()).all()
    roles = Role.query.order_by(Role.id.asc()).all()
    return jsonify({"users": [u.to_dict() for u in users], "roles": [r.to_dict() for r in roles]})


@auth_api_bp.post("/users")
@role_required("admin")
def create_user():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    full_name = (data.get("full_name") or "").strip()
    password = data.get("password") or ""
    role_name = (data.get("role") or "user").strip().lower()

    if not username or not full_name or len(password) < 8:
        return jsonify({"error": "Username, full_name, and password (min 8 chars) are required"}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists"}), 409
    role = Role.query.filter_by(name=role_name).first()
    if not role:
        return jsonify({"error": f"Unknown role: {role_name}"}), 400

    user = User(
        username=username,
        full_name=full_name,
        email=(data.get("email") or "").strip() or None,
        password_hash=hash_password(password),
        role_id=role.id,
        department_id=data.get("department_id"),
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(user)
    db.session.flush()
    record_audit("user_created", "User", entity_id=user.id, details=f"Created {username} ({role_name})")
    db.session.commit()
    return jsonify({"user": user.to_dict()}), 201

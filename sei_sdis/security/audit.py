"""Immutable audit trail helper."""
from __future__ import annotations

from flask import has_request_context, request

from sei_sdis.extensions import db
from sei_sdis.models.core import AuditLog, User
from sei_sdis.security.auth import get_current_user


def record_audit(
    action: str,
    entity_type: str,
    entity_id: str | int | None = None,
    details: str | None = None,
    user: User | None = None,
    commit: bool = False,
) -> AuditLog:
    actor = user or (get_current_user() if has_request_context() else None)
    ip_addr = request.remote_addr if has_request_context() else "local"
    entry = AuditLog(
        user_id=actor.id if actor else None,
        username=actor.username if actor else "system",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details,
        ip_address=ip_addr,
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry

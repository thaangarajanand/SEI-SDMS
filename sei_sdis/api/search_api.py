"""Advanced & Natural-Language Search REST API."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from sei_sdis.search import advanced_search, parse_natural_language_query
from sei_sdis.security.auth import can_view_personal_files, get_current_user, login_required

search_api_bp = Blueprint("search_api", __name__, url_prefix="/api/search")


@search_api_bp.post("/query")
@login_required
def run_advanced_search():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    allow_personal = bool(data.get("include_personal", False)) and can_view_personal_files(user)
    res = advanced_search(data, allow_personal=allow_personal)
    return jsonify(res)


@search_api_bp.post("/natural-language")
@login_required
def run_nl_search():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    nl = (data.get("query") or "").strip()
    if not nl:
        return jsonify({"error": "query is required"}), 400
    parsed = parse_natural_language_query(nl)
    allow_personal = can_view_personal_files(user) and bool(data.get("include_personal", False))
    res = advanced_search(parsed, allow_personal=allow_personal)
    return jsonify(res)

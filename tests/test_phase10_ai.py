"""Phase 10 tests: Optional Colibrì local AI integration, graceful offline fallback, and mocked API."""
from __future__ import annotations

from unittest.mock import MagicMock, patch


def test_ai_disabled_and_offline_fallback_and_mocked_colibri(admin_client, tmp_path):
    ai_dir = tmp_path / "ai_docs"
    ai_dir.mkdir()
    doc = ai_dir / "qa_audit_2025.txt"
    doc.write_text(
        "ISO 9001 Quality Audit Report. Tolerance checks passed for all batches. "
        "Calibration certificates verified. Zero non-conformance defects found.",
        encoding="utf-8",
    )
    doc2 = ai_dir / "qa_audit_copy.txt"
    doc2.write_text(
        "ISO 9001 Quality Audit Report. Calibration certificates verified and stored.",
        encoding="utf-8",
    )

    admin_client.post("/api/scanner/start", json={"paths": [str(ai_dir)], "async": False})
    admin_client.post("/api/files/extract", json={"limit": 50})
    files = admin_client.get("/api/files").get_json()["files"]
    f1 = next(f for f in files if f["filename"] == "qa_audit_2025.txt")
    f2 = next(f for f in files if f["filename"] == "qa_audit_copy.txt")

    # 1. With AI disabled, status reports disabled + memory metrics, and summarize/compare use deterministic fallback
    st = admin_client.get("/api/ai/status").get_json()
    assert st["ai"]["enabled"] is False
    assert st["resources"]["process_rss_mb"] > 0

    s_fb = admin_client.post(f"/api/ai/summarize/{f1['id']}").get_json()
    assert s_fb["source"] == "extractive_fallback"
    assert "ISO 9001" in s_fb["summary"]

    cmp_fb = admin_client.post("/api/ai/compare", json={"file_a_id": f1["id"], "file_b_id": f2["id"]}).get_json()
    assert cmp_fb["source"] == "deterministic_fallback"

    # 2. Enable AI + configure model, verify graceful fallback when Colibrì is offline
    admin_client.put(
        "/api/admin/settings",
        json={"settings": {"ai_enabled": "true", "ai_model_name": "colibri-7b", "ai_max_retries": "0"}},
    )
    s_off = admin_client.post(f"/api/ai/summarize/{f1['id']}").get_json()
    assert s_off["source"] == "extractive_fallback"

    # 3. Mock Colibrì OpenAI-compatible responses -> AI classification & summarization work
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": '{"department": "Testing & Quality", "document_type": "Audit Report", "keywords": ["ISO 9001", "audit"], "confidence": 0.91}'
                }
            }
        ]
    }
    with patch("sei_sdis.ai.client.requests.post", return_value=mock_resp):
        ai_cls = admin_client.post(f"/api/ai/classify/{f1['id']}").get_json()
        assert ai_cls["status"] == "ai_classified"
        detail = admin_client.get(f"/api/files/{f1['id']}").get_json()["file"]
        assert detail["classification"]["verification_status"] == "AI Suggested"
        assert detail["classification"]["department_name"] == "Testing & Quality"

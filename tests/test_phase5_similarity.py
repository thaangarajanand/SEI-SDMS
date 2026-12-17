"""Phase 5 tests: SHA-256 exact duplicates, TF-IDF cosine similarity, and non-destructive guarantees."""
from __future__ import annotations


def test_exact_duplicates_and_tfidf_similarity(admin_client, tmp_path):
    sim_dir = tmp_path / "sim_docs"
    sim_dir.mkdir()

    # Exact duplicate pair (identical bytes, different filenames)
    f1 = sim_dir / "quotation_v1.txt"
    f2 = sim_dir / "quotation_copy.txt"
    payload = "Sai Elite India Quotation for FX5U PLC Control Panel Assembly and Calibration."
    f1.write_text(payload, encoding="utf-8")
    f2.write_text(payload, encoding="utf-8")

    # Near-similar content (high TF-IDF overlap, distinct SHA-256)
    f3 = sim_dir / "quotation_v2_revised.txt"
    f3.write_text(
        "Sai Elite India Quotation for FX5U PLC Control Panel Assembly, Calibration, and Commissioning Support.",
        encoding="utf-8",
    )

    # Unrelated file
    f4 = sim_dir / "canteen_menu.txt"
    f4.write_text("Monday lunch menu includes rice, dal, vegetables, and chapati.", encoding="utf-8")

    admin_client.post("/api/scanner/start", json={"paths": [str(sim_dir)], "async": False})
    admin_client.post("/api/files/extract", json={"limit": 50})
    r = admin_client.post("/api/similarity/run", json={"tfidf_threshold": 0.55})
    assert r.status_code == 200
    summary = r.get_json()
    assert summary["exact_duplicates"] == 1
    assert summary["similar_documents"] >= 1

    res = admin_client.get("/api/similarity").get_json()
    assert len(res["exact_duplicates"]) == 1
    assert res["exact_duplicates"][0]["similarity_percent"] == 100.0
    assert res["exact_duplicates"][0]["method"] == "sha256"

    sim_pairs = {(s["file_a_name"], s["file_b_name"]) for s in res["similar_documents"]}
    assert any("quotation_v2_revised.txt" in pair for pair in sim_pairs)

    # All original files remain untouched on disk
    assert f1.exists() and f2.exists() and f3.exists() and f4.exists()

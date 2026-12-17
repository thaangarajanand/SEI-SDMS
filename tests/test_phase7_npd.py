"""Phase 7 tests: NPD Product tracking, CAD metadata linking, and development history."""
from __future__ import annotations


def test_npd_sync_and_cad_metadata_linking(admin_client, tmp_path):
    npd_dir = tmp_path / "npd_docs"
    npd_dir.mkdir()

    spec = npd_dir / "NPD-500_Sensor_Spec.txt"
    spec.write_text(
        "New Product Development Specification\nProduct Code: NPD-500\n"
        "Product Name: Smart Torque Sensor\nPrototype test tolerance +/- 0.02mm.\n",
        encoding="utf-8",
    )

    cad = npd_dir / "NPD-500_housing.step"
    cad.write_text(
        "ISO-10303-21;\nHEADER;FILE_DESCRIPTION(('Smart Torque Sensor Housing'),'2;1');ENDSEC;\n"
        "DATA;#10=PRODUCT('NPD-500-HOUSING','Smart Torque Sensor Housing','',(#2));ENDSEC;\n",
        encoding="utf-8",
    )

    admin_client.post("/api/scanner/start", json={"paths": [str(npd_dir)], "async": False})
    admin_client.post("/api/files/extract", json={"limit": 50})
    admin_client.post("/api/classification/run", json={"limit": 50})

    sync_res = admin_client.post("/api/npd/sync")
    assert sync_res.status_code == 200
    sdata = sync_res.get_json()
    assert sdata["products_created"] == 1
    assert sdata["documents_linked"] == 2

    prods = admin_client.get("/api/npd/products").get_json()["products"]
    assert len(prods) == 1
    detail = admin_client.get(f"/api/npd/products/{prods[0]['id']}").get_json()["product"]
    assert detail["product_code"] == "NPD-500"
    assert len(detail["documents"]) == 2
    cad_doc = next(d for d in detail["documents"] if d["filename"] == "NPD-500_housing.step")
    assert any("NPD-500-HOUSING" in x for x in cad_doc["cad_products"])

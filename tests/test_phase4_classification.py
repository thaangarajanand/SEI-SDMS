"""Phase 4 tests: Year/FY detection, Personal/Company isolation, 9-Dept & Customer alias classification."""
from __future__ import annotations


def test_classification_personal_isolation_year_and_customer_alias(admin_client, tmp_path):
    # Register customer with alias
    rc = admin_client.post(
        "/api/classification/customers",
        json={"name": "ABC Motors Pvt Ltd", "code": "CUST-ABC", "aliases": ["ABC Motors", "ABCM"]},
    )
    assert rc.status_code == 201

    folder = tmp_path / "cls_docs"
    folder.mkdir()

    # 1. Company Invoice mentioning customer alias & date in March 2025 -> FY 2024-25, Accounts
    inv = folder / "tax_inv_88.txt"
    inv.write_text(
        "TAX INVOICE\nBill To: ABCM\nInvoice No: INV-88\nDate: 2025-03-15\nGST Total: INR 12,500\n",
        encoding="utf-8",
    )

    # 2. QA Calibration certificate without any year -> Unknown Year, Testing & Quality
    cal = folder / "micrometer_calibration.txt"
    cal.write_text(
        "Calibration Certificate\nQuality Assurance Inspection Report for ISO 9001 audit.\n",
        encoding="utf-8",
    )

    # 3. Personal Aadhaar record -> PERSONAL, must never leak into company listings
    pers = folder / "personal_aadhaar_scan.txt"
    pers.write_text("Personal Document\nAadhaar Card Copy\nFamily record\n", encoding="utf-8")

    admin_client.post("/api/scanner/start", json={"paths": [str(folder)], "async": False})
    admin_client.post("/api/files/extract", json={"limit": 50})
    cls_res = admin_client.post("/api/classification/run", json={"limit": 50})
    assert cls_res.status_code == 200
    assert cls_res.get_json()["classified"] == 3

    # Company list excludes PERSONAL!
    list_res = admin_client.get("/api/classification/list").get_json()["classifications"]
    filenames = {item["filename"] for item in list_res}
    assert "personal_aadhaar_scan.txt" not in filenames
    assert "tax_inv_88.txt" in filenames
    assert "micrometer_calibration.txt" in filenames

    by_name = {item["filename"]: item for item in list_res}
    assert by_name["tax_inv_88.txt"]["department_name"] == "Accounts"
    assert by_name["tax_inv_88.txt"]["customer_name"] == "ABC Motors Pvt Ltd"
    assert by_name["tax_inv_88.txt"]["document_year"] == "2025"
    assert by_name["tax_inv_88.txt"]["financial_year"] == "FY 2024-25"

    assert by_name["micrometer_calibration.txt"]["department_name"] == "Testing & Quality"
    assert by_name["micrometer_calibration.txt"]["document_year"] == "Unknown Year"

    # Manual verification
    fid = by_name["micrometer_calibration.txt"]["file_id"]
    ver = admin_client.put(
        f"/api/classification/{fid}/verify",
        json={"document_year": "2026", "verification_status": "Verified"},
    )
    assert ver.status_code == 200
    assert ver.get_json()["classification"]["verification_status"] == "Verified"
    assert ver.get_json()["classification"]["document_year"] == "2026"

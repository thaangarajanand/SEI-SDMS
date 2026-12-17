"""Rule-based Personal/Company, 9-Department, Customer, Employee, and Category classifier."""
from __future__ import annotations

import re
from dataclasses import dataclass

from sei_sdis.models.classification import Customer, CustomerAlias
from sei_sdis.models.core import Department
from sei_sdis.models.hr import Employee

PERSONAL_KEYWORDS = {
    "aadhaar", "aadhar", "pan card", "passport", "driving license", "voter id",
    "wedding", "family", "birthday", "vacation", "holiday", "personal", "horoscope",
    "marriage", "medical prescription", "bank passbook", "home loan",
}

COMPANY_STRONG_SIGNALS = {
    "sai elite", "invoice", "purchase order", "quotation", "customer", "vendor",
    "supplier", "project", "calibration", "inspection", "ncr", "capa", "iso 9001",
    "bom", "bill of material", "work instruction", "appraisal", "training",
    "production", "stores", "inventory", "npd", "prototype", "engineering change",
    "drawing", "plc", "fx5u", "gst", "tds", "tax invoice",
}

DEPARTMENT_RULES: dict[str, dict] = {
    "NPD": {
        "keywords": [
            "npd", "new product development", "prototype", "engineering change", "eco",
            "ecn", "r&d", "research and development", "product specification", "cad",
            "solidworks", "step", "fx5u", "design drawing", "feasibility",
        ],
        "category": "New Product Development",
        "types": [
            ("prototype", "Prototype Record"),
            ("eco", "Engineering Change Order"),
            ("ecn", "Engineering Change Notice"),
            ("specification", "Product Specification"),
            ("step", "CAD Drawing"),
            ("cad", "CAD Drawing"),
        ],
        "default_type": "NPD Technical Document",
    },
    "HR": {
        "keywords": [
            "human resources", "employee", "appraisal", "performance review", "training",
            "skill matrix", "competency", "joining", "relieving", "resignation",
            "offer letter", "appointment letter", "attendance", "leave", "hr policy",
            "certificate", "induction",
        ],
        "category": "Human Resources",
        "types": [
            ("appraisal", "Employee Appraisal"),
            ("performance review", "Employee Appraisal"),
            ("training", "Training Record"),
            ("skill matrix", "Skill Matrix"),
            ("offer letter", "Joining Document"),
            ("appointment", "Joining Document"),
            ("relieving", "Exit Document"),
            ("resignation", "Exit Document"),
            ("certificate", "Employee Certificate"),
        ],
        "default_type": "HR Record",
    },
    "ACC": {
        "keywords": [
            "invoice", "tax invoice", "gst", "receipt", "payment", "balance sheet",
            "profit and loss", "financial statement", "ledger", "tds", "expense",
            "accounts", "voucher", "credit note", "debit note", "remittance", "inr",
        ],
        "category": "Financial",
        "types": [
            ("tax invoice", "Tax Invoice"),
            ("invoice", "Invoice"),
            ("receipt", "Receipt"),
            ("payment", "Payment Record"),
            ("expense", "Expense Report"),
            ("balance sheet", "Financial Statement"),
            ("gst", "Tax Document"),
        ],
        "default_type": "Financial Document",
    },
    "PUR": {
        "keywords": [
            "purchase order", "po no", "po-", "supplier quotation", "vendor",
            "procurement", "rfq", "request for quotation", "supplier", "purchase report",
        ],
        "category": "Procurement",
        "types": [
            ("purchase order", "Purchase Order"),
            ("po ", "Purchase Order"),
            ("supplier quotation", "Supplier Quotation"),
            ("rfq", "Request for Quotation"),
            ("vendor", "Vendor Document"),
        ],
        "default_type": "Purchase Document",
    },
    "STR": {
        "keywords": [
            "stores", "inventory", "stock report", "material receipt", "grn",
            "goods receipt", "material issue", "bin card", "warehouse", "dispatch",
        ],
        "category": "Inventory & Stores",
        "types": [
            ("grn", "Material Receipt"),
            ("material receipt", "Material Receipt"),
            ("material issue", "Material Issue Record"),
            ("stock", "Stock Report"),
            ("inventory", "Inventory Record"),
        ],
        "default_type": "Store Document",
    },
    "QA": {
        "keywords": [
            "quality", "inspection report", "test report", "calibration", "ncr",
            "non-conformance", "non conformance", "capa", "corrective action",
            "audit report", "iso", "qc", "quality assurance", "testing",
        ],
        "category": "Quality & Testing",
        "types": [
            ("calibration", "Calibration Certificate"),
            ("ncr", "Non-Conformance Report"),
            ("non-conformance", "Non-Conformance Report"),
            ("capa", "Corrective Action Record"),
            ("corrective action", "Corrective Action Record"),
            ("audit", "Audit Report"),
            ("inspection", "Inspection Report"),
            ("test report", "Test Report"),
            ("iso", "ISO Documentation"),
        ],
        "default_type": "Quality Record",
    },
    "ASM": {
        "keywords": [
            "assembly", "bom", "bill of material", "assembly drawing",
            "assembly instruction", "sub-assembly", "component list", "torque",
        ],
        "category": "Assembly",
        "types": [
            ("bom", "Bill of Materials (BOM)"),
            ("bill of material", "Bill of Materials (BOM)"),
            ("assembly drawing", "Assembly Drawing"),
            ("assembly instruction", "Assembly Instruction"),
            ("inspection", "Assembly Inspection"),
        ],
        "default_type": "Assembly Document",
    },
    "PROD": {
        "keywords": [
            "production", "work instruction", "sop", "manufacturing", "shift report",
            "production plan", "machining", "cnc", "plc", "cycle time", "shop floor",
        ],
        "category": "Production",
        "types": [
            ("work instruction", "Work Instruction"),
            ("production report", "Production Report"),
            ("production plan", "Production Planning"),
            ("shift report", "Production Report"),
            ("sop", "Process Document"),
        ],
        "default_type": "Production Record",
    },
    "MKT": {
        "keywords": [
            "marketing", "customer enquiry", "inquiry", "quotation", "brochure",
            "presentation", "sales report", "market research", "proposal", "offer",
        ],
        "category": "Marketing & Sales",
        "types": [
            ("enquiry", "Customer Enquiry"),
            ("inquiry", "Customer Enquiry"),
            ("quotation", "Customer Quotation"),
            ("sales report", "Sales Report"),
            ("market research", "Market Research"),
            ("presentation", "Marketing Presentation"),
        ],
        "default_type": "Marketing Document",
    },
}


@dataclass
class ClassificationDecision:
    scope: str  # COMPANY | PERSONAL | Needs Verification
    department_code: str | None
    customer_id: int | None
    employee_id: int | None
    document_category: str
    document_type: str
    confidence: float
    verification_status: str
    rationale: str


def match_customer_from_text(combined_text: str) -> Customer | None:
    lower = combined_text.lower()
    for alias in CustomerAlias.query.all():
        if re.search(rf"\b{re.escape(alias.alias.lower())}\b", lower):
            return alias.customer
    for cust in Customer.query.all():
        if re.search(rf"\b{re.escape(cust.name.lower())}\b", lower):
            return cust
    return None


def match_employee_from_text(combined_text: str) -> Employee | None:
    lower = combined_text.lower()
    for emp in Employee.query.all():
        if emp.employee_code and emp.employee_code.lower() in lower:
            return emp
        if emp.full_name and len(emp.full_name) >= 3 and re.search(rf"\b{re.escape(emp.full_name.lower())}\b", lower):
            return emp
    return None


def classify_document_rules(
    filename: str,
    original_path: str,
    extracted_text: str,
    format_category: str,
    extension: str,
) -> ClassificationDecision:
    combined = f"{filename}\n{original_path}\n{extracted_text[:25000]}"
    lower = combined.lower()
    reasons: list[str] = []

    # 1. Personal vs Company separation
    personal_hits = [k for k in PERSONAL_KEYWORDS if k in lower]
    company_hits = [k for k in COMPANY_STRONG_SIGNALS if k in lower]
    customer = match_customer_from_text(combined)
    employee = match_employee_from_text(combined)

    if customer:
        company_hits.append(f"customer:{customer.name}")
    if employee:
        company_hits.append(f"employee:{employee.full_name}")

    is_media_personal_hint = format_category in {"Image", "Audio/Video"} and any(
        p in lower for p in ("personal", "family", "wedding", "dcim", "whatsapp", "trip", "selfie")
    )

    if (personal_hits or is_media_personal_hint) and not company_hits:
        scope = "PERSONAL"
        reasons.append(f"Personal cues: {', '.join(personal_hits) or 'personal media path'}")
        return ClassificationDecision(
            scope=scope,
            department_code=None,
            customer_id=None,
            employee_id=None,
            document_category="Personal",
            document_type="Personal Media" if format_category in {"Image", "Audio/Video"} else "Personal Record",
            confidence=0.82 if personal_hits else 0.72,
            verification_status="Needs Verification",
            rationale="; ".join(reasons),
        )

    # 2. Score all departments (including dynamically created ones by name/code)
    scores: dict[str, int] = {}
    matched_terms: dict[str, list[str]] = {}
    for code, cfg in DEPARTMENT_RULES.items():
        hits = [kw for kw in cfg["keywords"] if kw in lower]
        if hits:
            scores[code] = len(hits)
            matched_terms[code] = hits

    # CAD / Engineering files boost NPD or Assembly
    if format_category == "Engineering" and extension in {".step", ".stp", ".iges", ".igs", ".prt", ".sldprt"}:
        scores["NPD"] = scores.get("NPD", 0) + 1
        matched_terms.setdefault("NPD", []).append("engineering_cad")

    # Check custom/non-rule departments in DB
    for dept in Department.query.filter_by(is_active=True).all():
        if dept.code not in DEPARTMENT_RULES:
            if dept.name.lower() in lower or dept.code.lower() in lower:
                scores[dept.code] = scores.get(dept.code, 0) + 2
                matched_terms.setdefault(dept.code, []).append(dept.name)

    best_dept: str | None = None
    best_score = 0
    if scores:
        best_dept = max(scores, key=lambda k: scores[k])
        best_score = scores[best_dept]

    if company_hits or best_score >= 1:
        scope = "COMPANY"
        reasons.append(f"Company signals: {len(company_hits) + best_score}")
    else:
        scope = "Needs Verification"
        reasons.append("Insufficient company/personal evidence")

    doc_category = "General"
    doc_type = "Document"
    if best_dept and best_dept in DEPARTMENT_RULES:
        cfg = DEPARTMENT_RULES[best_dept]
        doc_category = cfg["category"]
        doc_type = cfg["default_type"]
        for needle, dtype in cfg["types"]:
            if needle in lower:
                doc_type = dtype
                break
        reasons.append(f"Dept {best_dept} matched: {', '.join(matched_terms[best_dept][:4])}")
    elif best_dept:
        doc_category = best_dept
        doc_type = "Department Document"

    if format_category == "Engineering" and doc_type == "Document":
        doc_category = "Engineering"
        doc_type = "CAD / Technical Drawing"
    elif format_category == "Software" and doc_type == "Document":
        doc_category = "Software & PLC"
        doc_type = "Source / PLC Program"

    confidence = min(0.95, 0.35 + (best_score * 0.14) + (0.15 if customer else 0.0) + (0.1 if company_hits else 0.0))
    if scope == "Needs Verification":
        confidence = min(confidence, 0.49)

    ver_status = "Needs Verification" if (extracted_text or best_score > 0) else "Unknown"

    return ClassificationDecision(
        scope=scope,
        department_code=best_dept,
        customer_id=customer.id if customer else None,
        employee_id=employee.id if employee else None,
        document_category=doc_category,
        document_type=doc_type,
        confidence=round(confidence, 3),
        verification_status=ver_status,
        rationale="; ".join(reasons),
    )

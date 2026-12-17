"""NPD – New Product Development Intelligence Engine."""
from __future__ import annotations

import json
import re

from sei_sdis.extensions import db
from sei_sdis.models.classification import DocumentClassification
from sei_sdis.models.core import Department
from sei_sdis.models.files import FileRecord
from sei_sdis.models.projects import NPDDocumentLink, NPDProduct

NPD_ARTIFACT_RULES = [
    ("prototype", "Prototype"),
    ("eco", "Engineering Change"),
    ("ecn", "Engineering Change"),
    ("change", "Engineering Change"),
    ("test", "Product Testing"),
    ("spec", "Product Specification"),
    ("research", "Research Document"),
    ("improvement", "Product Improvement"),
]


def _detect_artifact_type(file_rec: FileRecord, text: str) -> str:
    if file_rec.format_category == "Engineering":
        return "CAD / Design Drawing"
    combined = f"{file_rec.filename} {text[:4000]}".lower()
    for needle, label in NPD_ARTIFACT_RULES:
        if needle in combined:
            return label
    return "Technical Report"


def sync_npd_from_documents() -> dict:
    """Link NPD-classified & Engineering CAD documents to NPD products based on explicit product codes/names."""
    npd_dept = Department.query.filter_by(code="NPD").first()
    linked = 0
    created_products = 0

    cls_rows = DocumentClassification.query.filter(DocumentClassification.scope != "PERSONAL").all()
    candidates: list[tuple[DocumentClassification, FileRecord, str]] = []
    for cls in cls_rows:
        file_rec = cls.file
        if not file_rec:
            continue
        is_npd = (npd_dept and cls.department_id == npd_dept.id) or file_rec.format_category == "Engineering"
        if not is_npd:
            continue
        text = file_rec.content.extracted_text if file_rec.content else ""
        candidates.append((cls, file_rec, text))

    # Pass 1: discover explicit NPDProduct definitions first so file ordering never matters
    for cls, file_rec, text in candidates:
        m_code = re.search(r"(?:Product\s*(?:Code|ID|No)|NPD\s*(?:ID|Code))\s*[:\-]\s*([A-Z0-9_-]{3,40})", text, re.I)
        if m_code:
            code = m_code.group(1).upper()
            if not NPDProduct.query.filter_by(product_code=code).first():
                m_name = re.search(r"(?:Product\s*Name)\s*[:\-]\s*([^\r\n]+)", text, re.I)
                pname = m_name.group(1).strip()[:160] if m_name else code
                db.session.add(
                    NPDProduct(
                        product_code=code,
                        product_name=pname,
                        customer_id=cls.customer_id,
                        development_stage="Design & CAD" if file_rec.format_category == "Engineering" else "Concept",
                    )
                )
                db.session.flush()
                created_products += 1

    # Pass 2: link all matching NPD / CAD documents to discovered or existing NPD products
    all_products = NPDProduct.query.all()
    for _cls, file_rec, text in candidates:
        combined_lower = f"{file_rec.filename}\n{text[:10000]}".lower()
        for prod in all_products:
            if prod.product_code.lower() in combined_lower or prod.product_name.lower() in combined_lower:
                exists = NPDDocumentLink.query.filter_by(
                    npd_product_id=prod.id, file_id=file_rec.id
                ).first()
                if not exists:
                    db.session.add(
                        NPDDocumentLink(
                            npd_product_id=prod.id,
                            file_id=file_rec.id,
                            artifact_type=_detect_artifact_type(file_rec, text),
                        )
                    )
                    linked += 1
                break

    db.session.commit()
    return {"products_created": created_products, "documents_linked": linked}


def get_npd_product_history(product_id: int) -> dict:
    prod = db.session.get(NPDProduct, product_id)
    if not prod:
        raise ValueError("NPD product not found")

    links = []
    for lnk in sorted(prod.document_links, key=lambda x: x.linked_at):
        f = lnk.file
        cad_meta = {}
        if f and f.file_meta and f.file_meta.extra_json:
            try:
                cad_meta = json.loads(f.file_meta.extra_json)
            except ValueError:
                cad_meta = {}
        links.append(
            {
                "link_id": lnk.id,
                "file_id": lnk.file_id,
                "filename": f.filename if f else "",
                "file_format": f.file_format if f else "",
                "artifact_type": lnk.artifact_type,
                "cad_products": cad_meta.get("cad_products", []),
                "linked_at": lnk.linked_at.isoformat() if lnk.linked_at else None,
            }
        )
    data = prod.to_dict()
    data["documents"] = links
    return data

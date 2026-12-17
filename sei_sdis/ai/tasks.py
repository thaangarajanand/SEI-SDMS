"""AI-assisted tasks with deterministic fallback when Colibrì is disabled or offline."""
from __future__ import annotations

import json
import re

from sei_sdis.ai.client import ColibriClient, load_ai_config
from sei_sdis.extensions import db
from sei_sdis.models.classification import Customer, DocumentClassification
from sei_sdis.models.core import Department
from sei_sdis.models.files import FileRecord


def _extract_json_block(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except ValueError:
        return {}


def summarize_file(file_id: int) -> dict:
    file_rec = db.session.get(FileRecord, file_id)
    if not file_rec or not file_rec.content:
        raise ValueError("Extracted document content not found")
    text = (file_rec.content.extracted_text or "").strip()
    if not text:
        return {"file_id": file_id, "summary": "No extractable text available.", "source": "fallback"}

    cfg = load_ai_config()
    if cfg.enabled:
        try:
            client = ColibriClient(cfg)
            summary = client.chat_completion(
                "Summarize this company document factually in 3 concise sentences. Do not invent facts.",
                text,
            )
            file_rec.content.summary = summary
            db.session.commit()
            return {"file_id": file_id, "summary": summary, "source": "colibri_ai"}
        except Exception:
            pass

    # Deterministic extractive fallback when Colibrì is disabled or offline
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 15]
    fallback_summary = " ".join(sentences[:3])[:450] or text[:300]
    file_rec.content.summary = fallback_summary
    db.session.commit()
    return {"file_id": file_id, "summary": fallback_summary, "source": "extractive_fallback"}


def ai_classify_file(file_id: int) -> dict:
    """Ask Colibrì to suggest department/customer/type/keywords; falls back cleanly if unavailable."""
    file_rec = db.session.get(FileRecord, file_id)
    if not file_rec:
        raise ValueError("File not found")

    cfg = load_ai_config()
    text = file_rec.content.extracted_text if file_rec.content else ""
    if not cfg.enabled or not text.strip():
        return {"file_id": file_id, "status": "fallback_rule_engine"}

    depts = [d.name for d in Department.query.filter_by(is_active=True).all()]
    custs = [c.name for c in Customer.query.all()]
    prompt = (
        f"Filename: {file_rec.filename}\n"
        f"Departments: {', '.join(depts)}\n"
        f"Known Customers: {', '.join(custs)}\n"
        f"Document excerpt:\n{text[:4000]}\n\n"
        "Return strict JSON with keys: department, customer, document_type, keywords (array), confidence (0-1)."
    )
    try:
        client = ColibriClient(cfg)
        raw = client.chat_completion(
            "You classify enterprise documents. Never fabricate missing customer or project facts.",
            prompt,
        )
        parsed = _extract_json_block(raw)
        conf = float(parsed.get("confidence", 0.0))
        cls = file_rec.classification or DocumentClassification(file_id=file_rec.id)
        if cls.verification_status != "Verified" and conf >= cfg.confidence_threshold:
            if parsed.get("department"):
                d = Department.query.filter(Department.name.ilike(f"%{parsed['department']}%")).first()
                if d:
                    cls.department_id = d.id
            if parsed.get("customer"):
                c = Customer.query.filter(Customer.name.ilike(f"%{parsed['customer']}%")).first()
                if c:
                    cls.customer_id = c.id
            if parsed.get("document_type"):
                cls.document_type = str(parsed["document_type"])[:80]
            cls.confidence = round(min(0.99, conf), 3)
            cls.verification_status = "AI Suggested"
            cls.classified_by = "colibri_ai"
            if file_rec.classification is None:
                db.session.add(cls)
        if parsed.get("keywords") and file_rec.content:
            file_rec.content.keywords = ", ".join(str(k) for k in parsed["keywords"][:12])
        db.session.commit()
        return {"file_id": file_id, "status": "ai_classified", "parsed": parsed}
    except Exception as exc:
        return {"file_id": file_id, "status": "fallback_rule_engine", "reason": str(exc)}


def compare_documents(file_a_id: int, file_b_id: int) -> dict:
    a = db.session.get(FileRecord, file_a_id)
    b = db.session.get(FileRecord, file_b_id)
    if not a or not b:
        raise ValueError("One or both files not found")
    txt_a = a.content.extracted_text if a.content else ""
    txt_b = b.content.extracted_text if b.content else ""

    cfg = load_ai_config()
    if cfg.enabled and txt_a and txt_b:
        try:
            client = ColibriClient(cfg)
            comparison = client.chat_completion(
                "Compare these two company documents concisely: highlight similarities and key differences.",
                f"Document A ({a.filename}):\n{txt_a[:2500]}\n\nDocument B ({b.filename}):\n{txt_b[:2500]}",
            )
            return {"file_a": a.filename, "file_b": b.filename, "comparison": comparison, "source": "colibri_ai"}
        except Exception:
            pass

    words_a = set(re.findall(r"\b\w+\b", txt_a.lower()))
    words_b = set(re.findall(r"\b\w+\b", txt_b.lower()))
    overlap = len(words_a & words_b) / max(1, len(words_a | words_b))
    return {
        "file_a": a.filename,
        "file_b": b.filename,
        "comparison": f"Lexical Jaccard overlap: {round(overlap * 100, 1)}% ({len(words_a & words_b)} shared unique tokens).",
        "source": "deterministic_fallback",
    }

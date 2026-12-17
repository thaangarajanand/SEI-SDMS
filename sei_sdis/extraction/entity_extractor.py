"""Deterministic entity, reference-number, and keyword extraction from document text."""
from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have",
    "has", "had", "not", "but", "you", "your", "our", "all", "any", "can", "will", "page",
    "date", "sheet", "slide", "file", "document", "name", "number", "total", "status",
    "company", "india", "sai", "elite", "ltd", "pvt", "private", "limited", "per", "into",
}

_DATE_PATTERNS = [
    # YYYY-MM-DD or YYYY/MM/DD
    (re.compile(r"\b(20\d{2})[-/](0?[1-9]|1[0-2])[-/](0?[1-9]|[12]\d|3[01])\b"), "%Y-%m-%d"),
    # DD-MM-YYYY or DD/MM/YYYY
    (re.compile(r"\b(0?[1-9]|[12]\d|3[01])[-/](0?[1-9]|1[0-2])[-/](20\d{2})\b"), "%d-%m-%Y"),
    # DD Mon YYYY e.g. 15 Jan 2025 or 15 January 2025
    (re.compile(r"\b(0?[1-9]|[12]\d|3[01])\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s,]+(20\d{2})\b", re.I), "%d %b %Y"),
]


def extract_document_date(text: str, filename: str = "") -> date | None:
    """Extract an explicit business date from document content (never Windows file ctime)."""
    combined = f"{text[:15000]}\n{filename}"
    for pattern, fmt in _DATE_PATTERNS:
        m = pattern.search(combined)
        if not m:
            continue
        try:
            if fmt == "%Y-%m-%d":
                return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            if fmt == "%d-%m-%Y":
                return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            if fmt == "%d %b %Y":
                dt = datetime.strptime(f"{int(m.group(1)):02d} {m.group(2)[:3].title()} {m.group(3)}", "%d %b %Y")
                return dt.date()
        except ValueError:
            continue
    return None


def _first_group(pattern: str, text: str) -> str | None:
    m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    if m:
        val = m.group(1).strip(" :-\t\r\n")
        return val[:120] if val else None
    return None


def extract_keywords(text: str, limit: int = 12) -> list[str]:
    tokens = re.findall(r"\b[A-Za-z][A-Za-z0-9_-]{2,}\b", text)
    counts = Counter(t.lower() for t in tokens if t.lower() not in STOPWORDS and len(t) <= 32)
    return [word for word, _ in counts.most_common(limit)]


def extract_entities(text: str, filename: str = "", title_hint: str | None = None) -> dict:
    """Extract structured references without inventing missing fields."""
    doc_date = extract_document_date(text, filename=filename)
    title = title_hint or _first_group(r"^(?:Title|Subject)\s*:\s*(.+)$", text)
    if not title:
        for line in text.splitlines():
            clean = line.strip()
            if clean and not clean.startswith("[Page ") and not clean.startswith("[Sheet:") and len(clean) >= 4:
                title = clean[:140]
                break

    entities: dict = {
        "document_title": title,
        "document_date": doc_date.isoformat() if doc_date else None,
        "customer_name": _first_group(r"(?:Customer|Client|Prepared\s+For|Bill\s+To)\s*[:\-]\s*([^\r\n,;]+)", text),
        "employee_name": _first_group(r"(?:Employee\s*Name|Employee|Trainee|Staff\s*Name)\s*[:\-]\s*([^\r\n,;]+)", text),
        "project_name": _first_group(r"(?:Project\s*Name|Project\s*Title)\s*[:\-]\s*([^\r\n]+)", text),
        "project_number": _first_group(r"(?:Project\s*(?:No|Number|ID|Code)|PRJ)\s*[:\-#]?\s*([A-Z0-9_-]{3,40})", text),
        "invoice_number": _first_group(r"(?:Invoice\s*(?:No|Number)|INV)\s*[:\-#]?\s*([A-Z0-9/_-]{3,40})", text),
        "po_number": _first_group(r"(?:Purchase\s*Order\s*(?:No|Number)?|PO\s*(?:No|Number)?)\s*[:\-#]?\s*([A-Z0-9/_-]{3,40})", text),
        "contract_number": _first_group(r"(?:Contract\s*(?:No|Number|ID))\s*[:\-#]?\s*([A-Z0-9/_-]{3,40})", text),
        "keywords": extract_keywords(text),
    }

    # Domain-specific signal flags (only when observed in text)
    lower = text.lower()
    financial_hits = re.findall(r"(?:INR|Rs\.?|USD|\$)\s*[0-9,]+(?:\.[0-9]{1,2})?", text, re.IGNORECASE)
    if financial_hits:
        entities["financial_amounts"] = financial_hits[:10]
    if any(k in lower for k in ("training", "workshop", "course", "certificate", "duration")):
        entities["training_info_present"] = True
    if any(k in lower for k in ("appraisal", "performance review", "kpi", "evaluation")):
        entities["appraisal_info_present"] = True
    if any(k in lower for k in ("tolerance", "specification", "cad", "bom", "drawing", "plc", "fx5u")):
        entities["technical_specs_present"] = True

    return {k: v for k, v in entities.items() if v is not None and v != []}

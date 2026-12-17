"""Business year & financial year detection strictly from document content/EXIF/filename."""
from __future__ import annotations

import re
from datetime import date

from sei_sdis.extraction.entity_extractor import extract_document_date


def compute_financial_year(doc_date: date | None, doc_year: str) -> str | None:
    """Compute Indian Financial Year (April-March) when a full date or explicit FY exists."""
    if doc_date:
        if doc_date.month >= 4:
            return f"FY {doc_date.year}-{str(doc_date.year + 1)[-2:]}"
        return f"FY {doc_date.year - 1}-{str(doc_date.year)[-2:]}"
    if doc_year.isdigit():
        return f"CY {doc_year}"
    return None


def detect_document_year(text: str, filename: str = "", exif_date: str | None = None) -> tuple[date | None, str, str | None]:
    """Return (document_date, document_year, financial_year). Never uses OS file ctime."""
    doc_date = extract_document_date(text, filename=filename)
    if doc_date:
        yr = str(doc_date.year)
        return doc_date, yr, compute_financial_year(doc_date, yr)

    if exif_date:
        m_exif = re.match(r"^(20\d{2}|19\d{2})[:\-](\d{2})[:\-](\d{2})", exif_date.strip())
        if m_exif:
            try:
                d = date(int(m_exif.group(1)), int(m_exif.group(2)), int(m_exif.group(3)))
                yr = str(d.year)
                return d, yr, compute_financial_year(d, yr)
            except ValueError:
                pass

    # Look for explicit FY 2024-25 or FY2025
    fy_match = re.search(r"\bFY\s*(20\d{2})\s*[-/]\s*(\d{2,4})\b", f"{text[:10000]} {filename}", re.IGNORECASE)
    if fy_match:
        yr = fy_match.group(1)
        suf = fy_match.group(2)[-2:]
        return None, yr, f"FY {yr}-{suf}"

    # Look for standalone 4-digit business year in document text or filename (2000-2049)
    year_match = re.search(r"\b(20[0-4]\d)\b", f"{text[:8000]} {filename}")
    if year_match:
        yr = year_match.group(1)
        return None, yr, compute_financial_year(None, yr)

    return None, "Unknown Year", None

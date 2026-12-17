"""Office, spreadsheet, presentation, and plain-text document extractors."""
from __future__ import annotations

import csv
from pathlib import Path

from docx import Document as DocxDocument
import openpyxl
from pptx import Presentation

from sei_sdis.extraction.base import ExtractionResult, SourceReference


def extract_docx(path: Path) -> ExtractionResult:
    result = ExtractionResult(method="python_docx")
    doc = DocxDocument(str(path))
    props = doc.core_properties
    result.title = (props.title or "").strip() or None
    result.author = (props.author or "").strip() or None

    parts: list[str] = []
    for idx, p in enumerate(doc.paragraphs, start=1):
        txt = p.text.strip()
        if txt:
            parts.append(txt)
            if len(result.source_references) < 25:
                result.source_references.append(SourceReference(f"Paragraph {idx}", txt[:220]))

    for t_idx, table in enumerate(doc.tables, start=1):
        rows_txt = []
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                rows_txt.append(" | ".join(cells))
        if rows_txt:
            joined = "\n".join(rows_txt)
            parts.append(joined)
            result.source_references.append(SourceReference(f"Table {t_idx}", joined[:220]))

    result.text = "\n".join(parts)
    result.verification_state = "Needs Verification" if result.text else "Unknown"
    return result


def extract_xlsx(path: Path) -> ExtractionResult:
    result = ExtractionResult(method="openpyxl")
    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    try:
        parts: list[str] = []
        result.extra_meta["sheets"] = list(wb.sheetnames)
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            sheet_lines: list[str] = []
            for row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
                vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
                if vals:
                    sheet_lines.append(" | ".join(vals))
                if row_idx >= 2000:
                    break
            if sheet_lines:
                block = f"[Sheet: {sheet_name}]\n" + "\n".join(sheet_lines)
                parts.append(block)
                result.source_references.append(SourceReference(f"Sheet {sheet_name}", "\n".join(sheet_lines[:5])[:240]))
        result.text = "\n\n".join(parts)
        result.verification_state = "Needs Verification" if result.text else "Unknown"
    finally:
        wb.close()
    return result


def extract_csv(path: Path) -> ExtractionResult:
    result = ExtractionResult(method="csv_reader")
    lines: list[str] = []
    with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.reader(fh)
        for idx, row in enumerate(reader, start=1):
            cleaned = [c.strip() for c in row if c.strip()]
            if cleaned:
                lines.append(" | ".join(cleaned))
            if idx >= 5000:
                break
    result.text = "\n".join(lines)
    if lines:
        result.source_references.append(SourceReference("Rows 1-10", "\n".join(lines[:10])[:240]))
    result.verification_state = "Needs Verification" if result.text else "Unknown"
    return result


def extract_pptx(path: Path) -> ExtractionResult:
    result = ExtractionResult(method="python_pptx")
    prs = Presentation(str(path))
    parts: list[str] = []
    result.page_count = len(prs.slides)
    for idx, slide in enumerate(prs.slides, start=1):
        slide_texts: list[str] = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                tf = getattr(shape, "text_frame", None)
                t = tf.text.strip() if tf else ""
                if t:
                    slide_texts.append(t)
        if slide_texts:
            joined = "\n".join(slide_texts)
            parts.append(f"[Slide {idx}]\n{joined}")
            result.source_references.append(SourceReference(f"Slide {idx}", joined[:220]))
    result.text = "\n\n".join(parts)
    result.verification_state = "Needs Verification" if result.text else "Unknown"
    return result


def extract_plain_text(path: Path, method: str = "text_reader") -> ExtractionResult:
    result = ExtractionResult(method=method)
    raw = path.read_text(encoding="utf-8", errors="replace")
    # Limit stored extracted text to 500k chars to keep SQLite responsive
    result.text = raw[:500000]
    if result.text.strip():
        result.source_references.append(SourceReference("Lines 1-20", "\n".join(result.text.splitlines()[:20])[:240]))
    result.verification_state = "Needs Verification" if result.text.strip() else "Unknown"
    return result

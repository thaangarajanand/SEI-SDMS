"""PDF extraction using PyMuPDF with scanned-page OCR fallback."""
from __future__ import annotations

from pathlib import Path
import io
import pymupdf
from PIL import Image

from sei_sdis.extraction.base import ExtractionResult, SourceReference
from sei_sdis.extraction.image_ocr import is_tesseract_available, ocr_pil_image


def extract_pdf(path: Path) -> ExtractionResult:
    result = ExtractionResult(method="pymupdf")
    doc = pymupdf.open(path)
    try:
        meta = doc.metadata or {}
        result.title = (meta.get("title") or "").strip() or None
        result.author = (meta.get("author") or "").strip() or None
        result.page_count = doc.page_count
        if meta.get("creationDate"):
            result.extra_meta["pdf_creation_date"] = meta["creationDate"]

        page_texts: list[str] = []
        for idx in range(1, doc.page_count + 1):
            page = doc.load_page(idx - 1)
            txt = str(page.get_text("text") or "").strip()
            if not txt and is_tesseract_available():
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_txt, ran = ocr_pil_image(img)
                if ran and ocr_txt:
                    txt = ocr_txt
                    result.ocr_used = True
                    result.method = "pymupdf_ocr"
            if txt:
                page_texts.append(f"[Page {idx}]\n{txt}")
                result.source_references.append(SourceReference(f"Page {idx}", txt[:260]))

        result.text = "\n\n".join(page_texts)
        result.verification_state = "Needs Verification" if result.text else "Unknown"
    finally:
        doc.close()
    return result

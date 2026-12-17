"""Image metadata extraction and OCR support (Tesseract when available)."""
from __future__ import annotations

import shutil
from pathlib import Path
from PIL import ExifTags, Image
import pytesseract

from sei_sdis.extraction.base import ExtractionResult, SourceReference


def is_tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def ocr_pil_image(img: Image.Image) -> tuple[str, bool]:
    """Run OCR on a PIL Image if Tesseract is installed; otherwise return ('', False)."""
    if not is_tesseract_available():
        return "", False
    text = str(pytesseract.image_to_string(img) or "")
    return text.strip(), True


def extract_image(path: Path) -> ExtractionResult:
    result = ExtractionResult(method="pillow_metadata")
    with Image.open(path) as img:
        result.width_px, result.height_px = img.size
        result.extra_meta["format"] = img.format
        result.extra_meta["mode"] = img.mode

        exif = img.getexif()
        if exif:
            for tag_id, val in exif.items():
                tag = ExifTags.TAGS.get(tag_id, str(tag_id))
                if tag in {"DateTimeOriginal", "DateTime", "DateTimeDigitized"} and not result.exif_date:
                    result.exif_date = str(val)
                elif tag in {"Make", "Model", "Software"}:
                    result.extra_meta[tag] = str(val)

        text, ocr_ran = ocr_pil_image(img)
        if ocr_ran:
            result.ocr_used = True
            result.method = "pillow_tesseract_ocr"
            result.text = text
            result.verification_state = "Needs Verification" if text else "Unknown"
            if text:
                result.source_references.append(SourceReference("Image OCR", text[:240]))
        else:
            result.extra_meta["ocr_status"] = "tesseract_not_installed"
            result.verification_state = "Unknown"
    return result

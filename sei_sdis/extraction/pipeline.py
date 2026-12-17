"""Document extraction pipeline orchestrating extractors and persisting results."""
from __future__ import annotations

import json
from pathlib import Path

from sei_sdis.extensions import db
from sei_sdis.models.files import DocumentContent, FileMetadata, FileRecord, ProcessingError
from sei_sdis.extraction.base import ExtractionResult
from sei_sdis.extraction.engineering import extract_engineering_or_code
from sei_sdis.extraction.entity_extractor import extract_entities
from sei_sdis.extraction.image_ocr import extract_image
from sei_sdis.extraction.office_extractor import (
    extract_csv,
    extract_docx,
    extract_plain_text,
    extract_pptx,
    extract_xlsx,
)
from sei_sdis.extraction.pdf_extractor import extract_pdf


def run_extraction_for_file(file_rec: FileRecord, commit: bool = True) -> DocumentContent:
    path = Path(file_rec.original_path)
    ext = (file_rec.extension or "").lower()

    if not path.exists():
        file_rec.processing_status = "Extraction Failed"
        db.session.add(
            ProcessingError(
                file_id=file_rec.id,
                file_path=file_rec.original_path,
                stage="extraction",
                error_type="FileNotFoundError",
                error_message="Original file not found on disk",
            )
        )
        content = _upsert_content(
            file_rec,
            ExtractionResult(
                method="missing",
                verification_state="Extraction Failed",
                error="File not found on disk",
            ),
            {},
        )
        if commit:
            db.session.commit()
        return content

    try:
        if not file_rec.extraction_supported:
            result = ExtractionResult(
                text="",
                method="unsupported_metadata_only",
                verification_state="Unknown",
                extra_meta={"note": f"Format {file_rec.file_format} does not support content extraction."},
            )
        elif ext == ".pdf":
            result = extract_pdf(path)
        elif ext == ".docx":
            result = extract_docx(path)
        elif ext in {".xlsx", ".xls"}:
            result = extract_xlsx(path) if ext == ".xlsx" else ExtractionResult(
                method="legacy_xls_metadata",
                verification_state="Unknown",
                extra_meta={"note": "Legacy .xls binary requires conversion or Excel COM; metadata preserved."},
            )
        elif ext == ".csv":
            result = extract_csv(path)
        elif ext == ".pptx":
            result = extract_pptx(path)
        elif ext in {".txt", ".md", ".log"}:
            result = extract_plain_text(path, method="plain_text")
        elif ext in {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}:
            result = extract_image(path)
        elif file_rec.format_category in {"Engineering", "Software"}:
            result = extract_engineering_or_code(path, ext, file_rec.extraction_supported)
        else:
            result = ExtractionResult(method="unsupported_metadata_only", verification_state="Unknown")

        entities = extract_entities(result.text, filename=file_rec.filename, title_hint=result.title)
        _upsert_metadata(file_rec, result)
        content = _upsert_content(file_rec, result, entities)
        file_rec.processing_status = (
            "Extracted" if result.text else ("MetadataOnly" if not file_rec.extraction_supported else "NoTextFound")
        )
    except Exception as exc:
        file_rec.processing_status = "Extraction Failed"
        db.session.add(
            ProcessingError(
                file_id=file_rec.id,
                file_path=file_rec.original_path,
                stage="extraction",
                error_type=type(exc).__name__,
                error_message=str(exc),
            )
        )
        content = _upsert_content(
            file_rec,
            ExtractionResult(method="failed", verification_state="Extraction Failed", error=str(exc)),
            {},
        )

    if commit:
        db.session.commit()
    return content


def _upsert_metadata(file_rec: FileRecord, result: ExtractionResult) -> None:
    meta = file_rec.file_meta or FileMetadata(file_id=file_rec.id)
    meta.author = result.author
    meta.title = result.title
    meta.page_count = result.page_count
    meta.word_count = result.word_count
    meta.width_px = result.width_px
    meta.height_px = result.height_px
    meta.exif_date = result.exif_date
    meta.extra_json = json.dumps(result.extra_meta, ensure_ascii=False)
    if file_rec.file_meta is None:
        db.session.add(meta)


def _upsert_content(file_rec: FileRecord, result: ExtractionResult, entities: dict) -> DocumentContent:
    content = file_rec.content or DocumentContent(file_id=file_rec.id)
    content.extracted_text = result.text
    content.source_references_json = json.dumps(
        [{"location": r.location, "snippet": r.snippet} for r in result.source_references],
        ensure_ascii=False,
    )
    content.extracted_entities_json = json.dumps(entities, ensure_ascii=False)
    content.keywords = ", ".join(entities.get("keywords", []))
    content.ocr_used = result.ocr_used
    content.extraction_method = result.method
    content.verification_state = result.verification_state
    if file_rec.content is None:
        db.session.add(content)
    return content


def extract_pending_files(limit: int = 100) -> dict:
    pending = (
        FileRecord.query.filter(FileRecord.processing_status.in_(["Indexed", "Pending"]))
        .order_by(FileRecord.id.asc())
        .limit(limit)
        .all()
    )
    processed = 0
    failed = 0
    for rec in pending:
        c = run_extraction_for_file(rec, commit=False)
        processed += 1
        if c.verification_state == "Extraction Failed":
            failed += 1
    db.session.commit()
    return {"processed": processed, "failed": failed}

"""File scanning, metadata, extracted text, and error models."""
from __future__ import annotations

from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, BigInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sei_sdis.extensions import db
from sei_sdis.models.core import utcnow


class ScanHistory(db.Model):
    __tablename__ = "scan_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scan_uuid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    target_paths: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    total_discovered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_unchanged: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_by: Mapped[str] = mapped_column(String(80), default="system", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    files = relationship("FileRecord", back_populates="scan_run")
    errors = relationship("ProcessingError", back_populates="scan_run")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "scan_uuid": self.scan_uuid,
            "target_paths": self.target_paths,
            "status": self.status,
            "total_discovered": self.total_discovered,
            "new_files": self.new_files,
            "updated_files": self.updated_files,
            "skipped_unchanged": self.skipped_unchanged,
            "error_count": self.error_count,
            "started_by": self.started_by,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "notes": self.notes,
        }


class FileRecord(db.Model):
    __tablename__ = "files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    extension: Mapped[str] = mapped_column(String(32), default="", nullable=False, index=True)
    mime_type: Mapped[str] = mapped_column(String(160), default="application/octet-stream", nullable=False)
    file_format: Mapped[str] = mapped_column(String(64), default="unknown", nullable=False, index=True)
    format_category: Mapped[str] = mapped_column(String(40), default="other", nullable=False, index=True)
    extraction_supported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    original_path: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False)
    drive_name: Mapped[str] = mapped_column(String(40), default="", nullable=False, index=True)
    source_pc: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    file_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    file_modified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sha256_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    processing_status: Mapped[str] = mapped_column(String(40), default="Pending", nullable=False, index=True)
    classification_status: Mapped[str] = mapped_column(String(40), default="Unclassified", nullable=False, index=True)
    last_scan_id: Mapped[int | None] = mapped_column(ForeignKey("scan_history.id"), nullable=True)
    indexed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    scan_run = relationship("ScanHistory", back_populates="files")
    file_meta = relationship("FileMetadata", back_populates="file", uselist=False, cascade="all, delete-orphan")
    content = relationship("DocumentContent", back_populates="file", uselist=False, cascade="all, delete-orphan")
    classification = relationship(
        "DocumentClassification", back_populates="file", uselist=False, cascade="all, delete-orphan"
    )
    errors = relationship("ProcessingError", back_populates="file", cascade="all, delete-orphan")

    def to_dict(self, include_content_preview: bool = False) -> dict:
        data = {
            "id": self.id,
            "file_uid": self.file_uid,
            "filename": self.filename,
            "extension": self.extension,
            "mime_type": self.mime_type or "application/octet-stream",
            "file_format": self.file_format,
            "format_category": self.format_category,
            "extraction_supported": self.extraction_supported,
            "file_size": self.file_size,
            "original_path": self.original_path,
            "drive_name": self.drive_name,
            "source_pc": self.source_pc,
            "file_created_at": self.file_created_at.isoformat() if self.file_created_at else None,
            "file_modified_at": self.file_modified_at.isoformat() if self.file_modified_at else None,
            "sha256_hash": self.sha256_hash,
            "processing_status": self.processing_status,
            "classification_status": self.classification_status,
            "indexed_at": self.indexed_at.isoformat() if self.indexed_at else None,
        }
        if self.classification:
            data["classification"] = self.classification.to_dict()
        if include_content_preview and self.content:
            data["content_preview"] = (self.content.extracted_text or "")[:400]
            data["summary"] = self.content.summary
            data["keywords"] = self.content.keywords
        return data


class FileMetadata(db.Model):
    __tablename__ = "file_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), unique=True, nullable=False)
    author: Mapped[str | None] = mapped_column(String(200), nullable=True)
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    word_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    width_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    exif_date: Mapped[str | None] = mapped_column(String(64), nullable=True)
    extra_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    file = relationship("FileRecord", back_populates="file_meta")


class DocumentContent(db.Model):
    __tablename__ = "document_contents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), unique=True, nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_references_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    extracted_entities_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    keywords: Mapped[str] = mapped_column(Text, default="", nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(64), default="none", nullable=False)
    verification_state: Mapped[str] = mapped_column(String(40), default="Unknown", nullable=False)
    extracted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    file = relationship("FileRecord", back_populates="content")


class ProcessingError(db.Model):
    __tablename__ = "processing_errors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scan_id: Mapped[int | None] = mapped_column(ForeignKey("scan_history.id"), nullable=True)
    file_id: Mapped[int | None] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), nullable=True)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    stage: Mapped[str] = mapped_column(String(40), nullable=False)
    error_type: Mapped[str] = mapped_column(String(120), nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    scan_run = relationship("ScanHistory", back_populates="errors")
    file = relationship("FileRecord", back_populates="errors")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "scan_id": self.scan_id,
            "file_id": self.file_id,
            "file_path": self.file_path,
            "stage": self.stage,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

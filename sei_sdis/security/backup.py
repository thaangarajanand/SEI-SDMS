"""Database backup/recovery and preview-approved file movement services."""
from __future__ import annotations

import hashlib
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app

from sei_sdis.extensions import db
from sei_sdis.models.classification import FileMoveRequest
from sei_sdis.models.core import BackupRecord
from sei_sdis.models.files import FileRecord
from sei_sdis.security.audit import record_audit


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _sqlite_db_path() -> Path:
    uri = current_app.config["SQLALCHEMY_DATABASE_URI"]
    if not uri.startswith("sqlite:///") or uri == "sqlite:///:memory:":
        raise ValueError("Online SQLite backup requires a file-backed SQLite database.")
    raw = uri[len("sqlite:///"):]
    return Path(raw).resolve()


def create_backup(created_by: str = "system", notes: str | None = None) -> BackupRecord:
    db.session.commit()
    src_path = _sqlite_db_path()
    backup_dir = Path(current_app.config["BACKUP_DIR"])
    backup_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    filename = f"sei_sdis_backup_{stamp}.db"
    dst_path = (backup_dir / filename).resolve()

    src_conn = sqlite3.connect(str(src_path))
    dst_conn = sqlite3.connect(str(dst_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    digest = _sha256_file(dst_path)
    size_bytes = dst_path.stat().st_size

    rec = BackupRecord(
        filename=filename,
        file_path=str(dst_path),
        size_bytes=size_bytes,
        sha256_hash=digest,
        created_by=created_by,
        notes=notes,
    )
    db.session.add(rec)
    record_audit("backup_created", "BackupRecord", details=f"Created backup {filename} ({size_bytes} bytes)")
    db.session.commit()
    return rec


def restore_backup(backup_id: int, restored_by: str = "admin") -> dict:
    rec = db.session.get(BackupRecord, backup_id)
    if not rec:
        raise ValueError("Backup record not found.")
    backup_path = Path(rec.file_path)
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file missing on disk: {backup_path}")

    actual_hash = _sha256_file(backup_path)
    if rec.sha256_hash and actual_hash != rec.sha256_hash:
        raise ValueError("Backup integrity check failed: SHA-256 mismatch.")

    # Extract plain string values before detaching SQLAlchemy session
    backup_filename = rec.filename

    # Create a pre-restore safety snapshot
    safety = create_backup(created_by=restored_by, notes=f"Pre-restore snapshot before restoring #{backup_id}")
    safety_filename = safety.filename

    target_path = _sqlite_db_path()
    from flask import g, has_request_context
    if has_request_context() and hasattr(g, "_cached_current_user"):
        delattr(g, "_cached_current_user")

    db.session.remove()
    db.engine.dispose()

    src_conn = sqlite3.connect(str(backup_path))
    dst_conn = sqlite3.connect(str(target_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    record_audit(
        "backup_restored",
        "BackupRecord",
        entity_id=backup_id,
        details=f"Restored DB from {backup_filename}; safety snapshot={safety_filename}",
        commit=True,
    )
    return {"restored_from": backup_filename, "safety_snapshot": safety_filename}


def preview_file_move(file_id: int, target_directory: str, requested_by: str, notes: str | None = None) -> FileMoveRequest:
    """Create a pending preview request for moving a file without touching disk."""
    file_rec = db.session.get(FileRecord, file_id)
    if not file_rec:
        raise ValueError("File record not found.")
    src = Path(file_rec.original_path)
    target_dir = Path(target_directory)
    proposed = target_dir / src.name
    req = FileMoveRequest(
        file_id=file_rec.id,
        source_path=str(src),
        proposed_path=str(proposed),
        status="Pending Approval",
        requested_by=requested_by,
        notes=notes,
    )
    db.session.add(req)
    record_audit("file_move_requested", "FileMoveRequest", details=f"{src} -> {proposed}")
    db.session.commit()
    return req


def approve_and_execute_move(request_id: int, approved_by: str, execute: bool = False) -> FileMoveRequest:
    """Approve a pending file move; only executes when explicitly approved & requested, never overwriting."""
    req = db.session.get(FileMoveRequest, request_id)
    if not req:
        raise ValueError("File move request not found.")
    if req.status not in {"Pending Approval", "Approved"}:
        raise ValueError(f"Cannot process move request in status '{req.status}'.")

    req.approved_by = approved_by
    req.status = "Approved"

    if execute:
        src = Path(req.source_path)
        dst = Path(req.proposed_path)
        if not src.exists():
            raise FileNotFoundError(f"Source file no longer exists: {src}")
        if dst.exists():
            raise FileExistsError(f"Destination already exists; overwrite is forbidden: {dst}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        req.status = "Executed"
        req.executed_at = datetime.now(timezone.utc)
        file_rec = db.session.get(FileRecord, req.file_id)
        if file_rec:
            file_rec.original_path = str(dst.resolve())
        record_audit(
            "file_move_executed",
            "FileMoveRequest",
            entity_id=req.id,
            details=f"Moved {src} -> {dst}",
        )
    else:
        record_audit(
            "file_move_approved",
            "FileMoveRequest",
            entity_id=req.id,
            details=f"Approved {req.source_path} -> {req.proposed_path}",
        )
    db.session.commit()
    return req

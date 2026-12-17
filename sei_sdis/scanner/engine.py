"""Whole-PC recursive read-only file scanning engine with incremental hashing & cancellation."""
from __future__ import annotations

import hashlib
import os
import platform
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from flask import Flask
from sqlalchemy.exc import SQLAlchemyError

from sei_sdis.extensions import db
from sei_sdis.models.files import FileRecord, ProcessingError, ScanHistory
from sei_sdis.scanner.drives import should_exclude_directory, should_exclude_file
from sei_sdis.scanner.formats import guess_mime_type, recognize_format
from sei_sdis.security.audit import record_audit

_ACTIVE_SCANS: dict[str, dict] = {}
_SCAN_LOCK = threading.Lock()


def _safe_resolve(path: Path) -> str:
    """Resolve Windows/POSIX paths safely without crashing on reparse points."""
    try:
        return str(path.resolve())
    except OSError:
        return os.path.abspath(str(path))


def compute_sha256(path: Path, chunk_size: int = 65536) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def _dt_from_timestamp(ts: float | None) -> datetime | None:
    if ts is None:
        return None
    try:
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    except (OSError, OverflowError, ValueError):
        return None


def _normalize_dt(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_scan_progress(scan_uuid: str) -> dict | None:
    with _SCAN_LOCK:
        state = _ACTIVE_SCANS.get(scan_uuid)
        if state:
            return dict(state)
    rec = ScanHistory.query.filter_by(scan_uuid=scan_uuid).first()
    return rec.to_dict() if rec else None


def list_active_scans() -> list[dict]:
    with _SCAN_LOCK:
        return [
            dict(v)
            for v in _ACTIVE_SCANS.values()
            if v.get("status") in {"running", "extracting", "classifying"}
        ]


def cancel_scan(scan_uuid: str) -> bool:
    with _SCAN_LOCK:
        state = _ACTIVE_SCANS.get(scan_uuid)
        if state and state.get("status") == "running":
            state["cancel_requested"] = True
            return True
    # Handle orphaned DB scan rows left in 'running' state after a server restart
    rec = ScanHistory.query.filter_by(scan_uuid=scan_uuid, status="running").first()
    if rec:
        rec.status = "cancelled"
        rec.finished_at = datetime.now(timezone.utc)
        db.session.commit()
        return True
    return False


def scan_paths(
    target_paths: list[str],
    started_by: str = "system",
    extra_excludes: set[str] | None = None,
    max_file_size_mb: int = 250,
    hash_chunk_size: int = 65536,
    scan_uuid: str | None = None,
    auto_process: bool = False,
) -> ScanHistory:
    """Recursively scan accessible folders in strictly read-only mode."""
    uid = scan_uuid or str(uuid.uuid4())
    device_name = platform.node() or "LOCAL-PC"
    resolved_targets = [_safe_resolve(Path(p)) for p in target_paths if p and p.strip()]
    if not resolved_targets:
        raise ValueError("No valid target paths provided for scanning.")

    scan_run = ScanHistory(
        scan_uuid=uid,
        target_paths="; ".join(resolved_targets),
        status="running",
        started_by=started_by,
    )
    db.session.add(scan_run)
    db.session.commit()

    with _SCAN_LOCK:
        _ACTIVE_SCANS[uid] = {
            "scan_uuid": uid,
            "status": "running",
            "total_discovered": 0,
            "new_files": 0,
            "updated_files": 0,
            "skipped_unchanged": 0,
            "error_count": 0,
            "extracted_count": 0,
            "classified_count": 0,
            "current_path": "",
            "cancel_requested": False,
        }

    max_bytes = max_file_size_mb * 1024 * 1024

    def _is_cancelled() -> bool:
        with _SCAN_LOCK:
            return bool(_ACTIVE_SCANS.get(uid, {}).get("cancel_requested"))

    def _update_live(**kwargs) -> None:
        with _SCAN_LOCK:
            if uid in _ACTIVE_SCANS:
                _ACTIVE_SCANS[uid].update(kwargs)

    try:
        for root_str in resolved_targets:
            root = Path(root_str)
            if not root.exists():
                err = ProcessingError(
                    scan_id=scan_run.id,
                    file_path=root_str,
                    stage="scan",
                    error_type="PathNotFound",
                    error_message=f"Target path does not exist or is inaccessible: {root_str}",
                )
                db.session.add(err)
                scan_run.error_count += 1
                continue

            if root.is_file():
                _process_single_file(
                    root, scan_run, device_name, max_bytes, hash_chunk_size, _update_live
                )
                continue

            for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
                if _is_cancelled():
                    scan_run.status = "cancelled"
                    break

                current_dir = Path(dirpath)
                # Filter excluded directories in-place so os.walk never descends into them
                dirnames[:] = [
                    d for d in dirnames if not should_exclude_directory(current_dir / d, extra_excludes)
                ]

                for fname in filenames:
                    if _is_cancelled():
                        scan_run.status = "cancelled"
                        break
                    fpath = current_dir / fname
                    if fpath.is_symlink() or should_exclude_file(fpath):
                        continue
                    _process_single_file(
                        fpath, scan_run, device_name, max_bytes, hash_chunk_size, _update_live
                    )
                    if scan_run.total_discovered % 100 == 0:
                        db.session.commit()

                db.session.commit()

            if scan_run.status == "cancelled":
                break

        if scan_run.status == "running":
            scan_run.status = "completed"
    except Exception as exc:
        if isinstance(exc, SQLAlchemyError):
            db.session.rollback()
        scan_run.status = "failed"
        scan_run.notes = str(exc)
        db.session.add(
            ProcessingError(
                scan_id=scan_run.id,
                file_path="; ".join(resolved_targets),
                stage="scan",
                error_type=type(exc).__name__,
                error_message=str(exc),
            )
        )
        scan_run.error_count += 1
    finally:
        scan_run.finished_at = datetime.now(timezone.utc)
        db.session.commit()

        extracted_count = 0
        classified_count = 0
        if auto_process and scan_run.status in {"completed", "cancelled"}:
            try:
                from sei_sdis.extraction.pipeline import extract_pending_files
                from sei_sdis.classification.pipeline import classify_pending_files

                _update_live(status="extracting", current_path="Extracting document contents...")
                ext_res = extract_pending_files(limit=5000)
                extracted_count = ext_res.get("processed", 0)

                _update_live(
                    status="classifying",
                    extracted_count=extracted_count,
                    current_path="Classifying departments, years & customers...",
                )
                cls_res = classify_pending_files(limit=5000)
                classified_count = cls_res.get("classified", 0)
            except Exception as proc_exc:
                db.session.add(
                    ProcessingError(
                        scan_id=scan_run.id,
                        file_path="; ".join(resolved_targets),
                        stage="auto_process",
                        error_type=type(proc_exc).__name__,
                        error_message=str(proc_exc),
                    )
                )
                scan_run.error_count += 1

        record_audit(
            "scan_finished",
            "ScanHistory",
            entity_id=scan_run.id,
            details=(
                f"status={scan_run.status}, discovered={scan_run.total_discovered}, "
                f"new={scan_run.new_files}, updated={scan_run.updated_files}, "
                f"skipped={scan_run.skipped_unchanged}, errors={scan_run.error_count}, "
                f"extracted={extracted_count}, classified={classified_count}"
            ),
        )
        db.session.commit()
        _update_live(
            status=scan_run.status,
            total_discovered=scan_run.total_discovered,
            new_files=scan_run.new_files,
            updated_files=scan_run.updated_files,
            skipped_unchanged=scan_run.skipped_unchanged,
            error_count=scan_run.error_count,
            extracted_count=extracted_count,
            classified_count=classified_count,
        )

    return scan_run


def _process_single_file(
    fpath: Path,
    scan_run: ScanHistory,
    device_name: str,
    max_bytes: int,
    hash_chunk_size: int,
    update_live,
) -> None:
    scan_run.total_discovered += 1
    resolved = _safe_resolve(fpath)
    update_live(current_path=resolved, total_discovered=scan_run.total_discovered)

    try:
        st = fpath.stat()
        # pyrefly: ignore[unnecessary-type-conversion]
        file_size = int(st.st_size)
        created_dt = _dt_from_timestamp(getattr(st, "st_ctime", None))
        modified_dt = _dt_from_timestamp(st.st_mtime)

        existing = FileRecord.query.filter_by(original_path=resolved).first()
        if existing:
            existing_mod = _normalize_dt(existing.file_modified_at)
            current_mod = _normalize_dt(modified_dt)
            same_mtime = (
                existing_mod is not None
                and current_mod is not None
                and abs((existing_mod - current_mod).total_seconds()) < 1.0
            )
            if existing.file_size == file_size and same_mtime and existing.sha256_hash:
                existing.last_scan_id = scan_run.id
                scan_run.skipped_unchanged += 1
                update_live(skipped_unchanged=scan_run.skipped_unchanged)
                return

        ext = fpath.suffix.lower()
        fmt = recognize_format(ext)
        mime_type = guess_mime_type(fpath.name, ext)
        drive_name = fpath.drive or (fpath.parts[0] if fpath.parts else "")

        sha256: str | None = None
        proc_status = "Indexed"
        if file_size <= max_bytes:
            sha256 = compute_sha256(fpath, chunk_size=hash_chunk_size)
        else:
            proc_status = "SkippedHashSizeLimit"

        if existing:
            existing.filename = fpath.name
            existing.extension = ext
            existing.mime_type = mime_type
            existing.file_format = fmt.file_format
            existing.format_category = fmt.category
            existing.extraction_supported = fmt.extraction_supported
            existing.file_size = file_size
            existing.drive_name = drive_name
            existing.source_pc = device_name
            existing.file_created_at = created_dt
            existing.file_modified_at = modified_dt
            existing.sha256_hash = sha256
            existing.processing_status = proc_status
            existing.last_scan_id = scan_run.id
            scan_run.updated_files += 1
            update_live(updated_files=scan_run.updated_files)
        else:
            rec = FileRecord(
                file_uid=f"FILE-{uuid.uuid4().hex[:12].upper()}",
                filename=fpath.name,
                extension=ext,
                mime_type=mime_type,
                file_format=fmt.file_format,
                format_category=fmt.category,
                extraction_supported=fmt.extraction_supported,
                file_size=file_size,
                original_path=resolved,
                drive_name=drive_name,
                source_pc=device_name,
                file_created_at=created_dt,
                file_modified_at=modified_dt,
                sha256_hash=sha256,
                processing_status=proc_status,
                classification_status="Unclassified",
                last_scan_id=scan_run.id,
            )
            db.session.add(rec)
            scan_run.new_files += 1
            update_live(new_files=scan_run.new_files)
    except Exception as exc:
        if isinstance(exc, SQLAlchemyError):
            db.session.rollback()
        scan_run.error_count += 1
        db.session.add(
            ProcessingError(
                scan_id=scan_run.id,
                file_path=resolved,
                stage="scan",
                error_type=type(exc).__name__,
                error_message=str(exc),
            )
        )
        update_live(error_count=scan_run.error_count)


def start_background_scan(
    app: Flask,
    target_paths: list[str],
    started_by: str,
    extra_excludes: set[str] | None = None,
    auto_process: bool = False,
) -> str:
    scan_uuid = str(uuid.uuid4())
    max_mb = int(app.config.get("SCAN_MAX_FILE_SIZE_MB", 250))
    chunk = int(app.config.get("SCAN_HASH_CHUNK_SIZE", 65536))

    def _runner():
        with app.app_context():
            scan_paths(
                target_paths=target_paths,
                started_by=started_by,
                extra_excludes=extra_excludes,
                max_file_size_mb=max_mb,
                hash_chunk_size=chunk,
                scan_uuid=scan_uuid,
                auto_process=auto_process,
            )

    t = threading.Thread(target=_runner, daemon=True, name=f"sei-scan-{scan_uuid[:8]}")
    t.start()
    return scan_uuid


def start_background_processing(app: Flask, batch_size: int = 250) -> str:
    """Extract and classify all pending/unclassified indexed files in a background thread."""
    job_uuid = f"proc-{uuid.uuid4().hex[:12]}"
    with _SCAN_LOCK:
        _ACTIVE_SCANS[job_uuid] = {
            "scan_uuid": job_uuid,
            "status": "extracting",
            "total_discovered": 0,
            "new_files": 0,
            "updated_files": 0,
            "skipped_unchanged": 0,
            "error_count": 0,
            "extracted_count": 0,
            "classified_count": 0,
            "current_path": "Extracting indexed files...",
            "cancel_requested": False,
        }

    def _runner():
        with app.app_context():
            from sei_sdis.classification.pipeline import classify_pending_files
            from sei_sdis.extraction.pipeline import extract_pending_files

            extracted_total = 0
            classified_total = 0
            failed_total = 0
            try:
                while True:
                    with _SCAN_LOCK:
                        if _ACTIVE_SCANS[job_uuid]["cancel_requested"]:
                            _ACTIVE_SCANS[job_uuid]["status"] = "cancelled"
                            return
                    res = extract_pending_files(limit=batch_size)
                    processed = res.get("processed", 0)
                    extracted_total += processed
                    failed_total += res.get("failed", 0)
                    with _SCAN_LOCK:
                        _ACTIVE_SCANS[job_uuid]["extracted_count"] = extracted_total
                        _ACTIVE_SCANS[job_uuid]["error_count"] = failed_total
                    if processed < batch_size:
                        break

                with _SCAN_LOCK:
                    _ACTIVE_SCANS[job_uuid]["status"] = "classifying"
                    _ACTIVE_SCANS[job_uuid]["current_path"] = "Classifying extracted files..."

                while True:
                    with _SCAN_LOCK:
                        if _ACTIVE_SCANS[job_uuid]["cancel_requested"]:
                            _ACTIVE_SCANS[job_uuid]["status"] = "cancelled"
                            return
                    cres = classify_pending_files(limit=batch_size)
                    cnt = cres.get("classified", 0)
                    classified_total += cnt
                    with _SCAN_LOCK:
                        _ACTIVE_SCANS[job_uuid]["classified_count"] = classified_total
                    if cnt < batch_size:
                        break

                with _SCAN_LOCK:
                    _ACTIVE_SCANS[job_uuid]["status"] = "completed"
            except Exception as exc:
                with _SCAN_LOCK:
                    _ACTIVE_SCANS[job_uuid]["status"] = "failed"
                    _ACTIVE_SCANS[job_uuid]["current_path"] = str(exc)

    threading.Thread(target=_runner, daemon=True, name=f"sei-proc-{job_uuid[:10]}").start()
    return job_uuid


if __name__ == "__main__":
    from sei_sdis.scanner.drives import discover_accessible_locations

    print("SEI-SDIS File Scanner Module (run 'python run.py' to start the web server).")
    print("Accessible locations:", discover_accessible_locations())

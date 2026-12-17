"""Non-destructive SQLite schema upgrade helper (preserves all existing records)."""
from __future__ import annotations

from sqlalchemy import inspect, text

from sei_sdis.extensions import db
from sei_sdis.scanner.formats import guess_mime_type


def apply_safe_schema_upgrades() -> None:
    """Safely add any newly introduced columns to existing SQLite tables without losing data."""
    inspector = inspect(db.engine)
    if "files" not in inspector.get_table_names():
        return

    existing_cols = {col["name"] for col in inspector.get_columns("files")}
    if "mime_type" not in existing_cols:
        with db.engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE files ADD COLUMN mime_type VARCHAR(160) "
                    "NOT NULL DEFAULT 'application/octet-stream'"
                )
            )
            # Backfill MIME types for existing indexed rows based on filename & extension
            rows = conn.execute(text("SELECT id, filename, extension FROM files")).fetchall()
            for row_id, fname, ext in rows:
                mime = guess_mime_type(fname or "", ext or "")
                conn.execute(
                    text("UPDATE files SET mime_type = :mime WHERE id = :id"),
                    {"mime": mime, "id": row_id},
                )

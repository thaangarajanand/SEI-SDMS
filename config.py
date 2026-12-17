"""Application configuration for SEI-SDIS."""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _resolve_sqlite_uri(raw_url: str | None) -> str:
    if not raw_url:
        db_path = (BASE_DIR / "data" / "sei_sdis.db").resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{db_path.as_posix()}"
    if raw_url.startswith("sqlite:///") and not raw_url.startswith("sqlite:////"):
        rel = raw_url[len("sqlite:///"):]
        # Handle Windows relative paths cleanly
        p = Path(rel)
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{p.as_posix()}"
    return raw_url


class Config:
    """Base configuration."""

    APP_NAME = "SAI ELITE INDIA – SMART DOCUMENT INTELLIGENCE SYSTEM"
    APP_SHORT_NAME = "SEI-SDIS"
    SECRET_KEY = os.environ.get("SECRET_KEY", "sei-sdis-dev-secret-change-in-production")
    SQLALCHEMY_DATABASE_URI = _resolve_sqlite_uri(os.environ.get("DATABASE_URL"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "connect_args": {"check_same_thread": False, "timeout": 30},
    }

    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", "5000"))

    DATA_DIR = BASE_DIR / "data"
    BACKUP_DIR = Path(os.environ.get("BACKUP_DIR", str(BASE_DIR / "data" / "backups")))
    if not BACKUP_DIR.is_absolute():
        BACKUP_DIR = (BASE_DIR / BACKUP_DIR).resolve()

    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "ChangeMe@2026!")
    ADMIN_FULL_NAME = os.environ.get("ADMIN_FULL_NAME", "System Administrator")

    SCAN_MAX_FILE_SIZE_MB = int(os.environ.get("SCAN_MAX_FILE_SIZE_MB", "250"))
    SCAN_HASH_CHUNK_SIZE = int(os.environ.get("SCAN_HASH_CHUNK_SIZE", "65536"))
    SCAN_DEFAULT_EXCLUDES = [
        item.strip()
        for item in os.environ.get(
            "SCAN_DEFAULT_EXCLUDES",
            "Windows,Program Files,Program Files (x86),ProgramData,$Recycle.Bin,"
            "System Volume Information,AppData,node_modules,.git,.venv,__pycache__,"
            "WinSxS,Temp,Temporary Internet Files,Cache,Code Cache",
        ).split(",")
        if item.strip()
    ]

    # Year range baseline (dynamically extensible)
    INITIAL_YEAR_START = 2020
    INITIAL_YEAR_END = 2030

    # Optional Local AI Engine (Colibrì OpenAI-compatible API)
    AI_ENABLED = _as_bool(os.environ.get("AI_ENABLED"), False)
    AI_BASE_URL = os.environ.get("AI_BASE_URL", "http://127.0.0.1:8000/v1")
    AI_API_KEY = os.environ.get("AI_API_KEY", "")
    AI_MODEL_NAME = os.environ.get("AI_MODEL_NAME", "")
    AI_TIMEOUT_SECONDS = int(os.environ.get("AI_TIMEOUT_SECONDS", "30"))
    AI_MAX_CONTEXT_LENGTH = int(os.environ.get("AI_MAX_CONTEXT_LENGTH", "4096"))
    AI_BATCH_SIZE = int(os.environ.get("AI_BATCH_SIZE", "5"))
    AI_CONCURRENCY = int(os.environ.get("AI_CONCURRENCY", "1"))
    AI_CONFIDENCE_THRESHOLD = float(os.environ.get("AI_CONFIDENCE_THRESHOLD", "0.70"))
    AI_MAX_RETRIES = int(os.environ.get("AI_MAX_RETRIES", "2"))


class TestingConfig(Config):
    """Testing configuration using isolated in-memory/temp SQLite."""

    TESTING = True
    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"

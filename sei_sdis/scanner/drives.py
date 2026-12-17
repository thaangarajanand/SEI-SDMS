"""Windows drive, common folder discovery, and system exclusion rules."""
from __future__ import annotations

import os
import platform
import string
from pathlib import Path

DEFAULT_EXCLUDED_DIR_NAMES = {
    "windows",
    "$windows.~bt",
    "$winreagent",
    "program files",
    "program files (x86)",
    "programdata",
    "$recycle.bin",
    "system volume information",
    "appdata",
    "winsxs",
    "temp",
    "tmp",
    "temporary internet files",
    "cache",
    "code cache",
    "gpucache",
    "node_modules",
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "recovery",
    "perflogs",
    "msocache",
    "onedrivetemp",
}

DEFAULT_EXCLUDED_FILE_NAMES = {
    "pagefile.sys",
    "hiberfil.sys",
    "swapfile.sys",
    "dumpstack.log",
    "dumpstack.log.tmp",
    "sei_sdis.db",
    "sei_sdis.db-shm",
    "sei_sdis.db-wal",
}


def discover_accessible_locations() -> dict:
    """List accessible Windows drives and user special folders (read-only)."""
    drives: list[dict] = []
    if os.name == "nt":
        for letter in string.ascii_uppercase:
            root = Path(f"{letter}:\\")
            if root.exists():
                drives.append({"label": f"{letter}: Drive", "path": str(root)})
    else:
        drives.append({"label": "Root /", "path": "/"})

    home = Path.home()
    special_folders: list[dict] = []
    for name in ("Desktop", "Documents", "Downloads"):
        p = home / name
        if p.exists() and p.is_dir():
            special_folders.append({"label": name, "path": str(p)})

    return {
        "device_name": platform.node() or "LOCAL-PC",
        "drives": drives,
        "special_folders": special_folders,
    }


def should_exclude_directory(path: Path, extra_excludes: set[str] | None = None) -> bool:
    excludes = DEFAULT_EXCLUDED_DIR_NAMES | {e.lower() for e in (extra_excludes or set())}
    return path.name.lower() in excludes


def should_exclude_file(path: Path) -> bool:
    return path.name.lower() in DEFAULT_EXCLUDED_FILE_NAMES

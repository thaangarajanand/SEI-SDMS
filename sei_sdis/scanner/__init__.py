"""Whole-PC file scanning package."""
from sei_sdis.scanner.drives import discover_accessible_locations, should_exclude_directory
from sei_sdis.scanner.engine import (
    cancel_scan,
    compute_sha256,
    get_scan_progress,
    list_active_scans,
    scan_paths,
    start_background_processing,
    start_background_scan,
)
from sei_sdis.scanner.formats import FormatInfo, guess_mime_type, recognize_format

__all__ = [
    "FormatInfo",
    "cancel_scan",
    "compute_sha256",
    "discover_accessible_locations",
    "get_scan_progress",
    "guess_mime_type",
    "list_active_scans",
    "recognize_format",
    "scan_paths",
    "should_exclude_directory",
    "start_background_processing",
    "start_background_scan",
]

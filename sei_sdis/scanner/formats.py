"""File format recognition and extraction-support matrix (Section 7)."""
from __future__ import annotations

import mimetypes
from dataclasses import dataclass

_CUSTOM_MIME_TYPES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".csv": "text/csv",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".log": "text/plain",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".heic": "image/heic",
    ".json": "application/json",
    ".xml": "application/xml",
    ".step": "model/step",
    ".stp": "model/step",
    ".iges": "model/iges",
    ".igs": "model/iges",
    ".dxf": "image/vnd.dxf",
}


def guess_mime_type(filename: str, extension: str = "") -> str:
    ext = (extension or "").strip().lower()
    if ext and not ext.startswith("."):
        ext = f".{ext}"
    if ext in _CUSTOM_MIME_TYPES:
        return _CUSTOM_MIME_TYPES[ext]
    guessed, _ = mimetypes.guess_type(filename or f"file{ext}")
    return guessed or "application/octet-stream"


@dataclass(frozen=True)
class FormatInfo:
    file_format: str
    category: str  # Document | Image | Audio/Video | Engineering | Software | Archive | Unsupported
    extraction_supported: bool


_FORMAT_MAP: dict[str, FormatInfo] = {
    # Documents
    ".pdf": FormatInfo("PDF Document", "Document", True),
    ".doc": FormatInfo("Legacy Word Document", "Document", False),
    ".docx": FormatInfo("Word Document", "Document", True),
    ".xls": FormatInfo("Legacy Excel Workbook", "Document", True),
    ".xlsx": FormatInfo("Excel Workbook", "Document", True),
    ".csv": FormatInfo("CSV Spreadsheet", "Document", True),
    ".txt": FormatInfo("Plain Text", "Document", True),
    ".md": FormatInfo("Markdown Document", "Document", True),
    ".log": FormatInfo("Log Text", "Document", True),
    ".ppt": FormatInfo("Legacy PowerPoint", "Document", False),
    ".pptx": FormatInfo("PowerPoint Presentation", "Document", True),
    # Images
    ".jpg": FormatInfo("JPEG Image", "Image", True),
    ".jpeg": FormatInfo("JPEG Image", "Image", True),
    ".png": FormatInfo("PNG Image", "Image", True),
    ".bmp": FormatInfo("Bitmap Image", "Image", True),
    ".tif": FormatInfo("TIFF Image", "Image", True),
    ".tiff": FormatInfo("TIFF Image", "Image", True),
    ".webp": FormatInfo("WebP Image", "Image", True),
    ".heic": FormatInfo("HEIC Image", "Image", False),
    # Audio / Video
    ".mp3": FormatInfo("MP3 Audio", "Audio/Video", False),
    ".wav": FormatInfo("WAV Audio", "Audio/Video", False),
    ".mp4": FormatInfo("MP4 Video", "Audio/Video", False),
    ".avi": FormatInfo("AVI Video", "Audio/Video", False),
    ".mkv": FormatInfo("MKV Video", "Audio/Video", False),
    ".mov": FormatInfo("QuickTime Video", "Audio/Video", False),
    ".wmv": FormatInfo("WMV Video", "Audio/Video", False),
    ".flac": FormatInfo("FLAC Audio", "Audio/Video", False),
    # Engineering & CAD
    ".step": FormatInfo("STEP 3D CAD", "Engineering", True),
    ".stp": FormatInfo("STEP 3D CAD", "Engineering", True),
    ".iges": FormatInfo("IGES CAD", "Engineering", True),
    ".igs": FormatInfo("IGES CAD", "Engineering", True),
    ".dxf": FormatInfo("AutoCAD DXF Drawing", "Engineering", True),
    ".dwg": FormatInfo("AutoCAD DWG Drawing", "Engineering", False),
    ".prt": FormatInfo("CAD Part File", "Engineering", False),
    ".asm": FormatInfo("CAD Assembly File", "Engineering", False),
    ".sldprt": FormatInfo("SolidWorks Part", "Engineering", False),
    ".sldasm": FormatInfo("SolidWorks Assembly", "Engineering", False),
    ".slddrw": FormatInfo("SolidWorks Drawing", "Engineering", False),
    ".ipt": FormatInfo("Inventor Part", "Engineering", False),
    ".iam": FormatInfo("Inventor Assembly", "Engineering", False),
    ".catpart": FormatInfo("CATIA Part", "Engineering", False),
    ".catproduct": FormatInfo("CATIA Product", "Engineering", False),
    # Software & PLC
    ".py": FormatInfo("Python Source", "Software", True),
    ".js": FormatInfo("JavaScript Source", "Software", True),
    ".ts": FormatInfo("TypeScript Source", "Software", True),
    ".html": FormatInfo("HTML Document", "Software", True),
    ".htm": FormatInfo("HTML Document", "Software", True),
    ".css": FormatInfo("CSS Stylesheet", "Software", True),
    ".c": FormatInfo("C Source", "Software", True),
    ".cpp": FormatInfo("C++ Source", "Software", True),
    ".h": FormatInfo("C/C++ Header", "Software", True),
    ".hpp": FormatInfo("C++ Header", "Software", True),
    ".sql": FormatInfo("SQL Script", "Software", True),
    ".json": FormatInfo("JSON Data", "Software", True),
    ".xml": FormatInfo("XML Data", "Software", True),
    ".yaml": FormatInfo("YAML Configuration", "Software", True),
    ".yml": FormatInfo("YAML Configuration", "Software", True),
    ".l5x": FormatInfo("PLC L5X Project", "Software", True),
    ".st": FormatInfo("IEC 61131-3 Structured Text PLC", "Software", True),
    ".scl": FormatInfo("Siemens SCL PLC Code", "Software", True),
    ".gxw": FormatInfo("Mitsubishi GX Works PLC Project", "Software", False),
    ".gx2": FormatInfo("Mitsubishi GX Works2 PLC Project", "Software", False),
    ".gx3": FormatInfo("Mitsubishi GX Works3 PLC Project", "Software", False),
    ".acd": FormatInfo("Rockwell Studio 5000 PLC Project", "Software", False),
    # Archives
    ".zip": FormatInfo("ZIP Archive", "Archive", False),
    ".rar": FormatInfo("RAR Archive", "Archive", False),
    ".7z": FormatInfo("7-Zip Archive", "Archive", False),
}


def recognize_format(extension: str) -> FormatInfo:
    ext = (extension or "").strip().lower()
    if ext and not ext.startswith("."):
        ext = f".{ext}"
    if ext in _FORMAT_MAP:
        return _FORMAT_MAP[ext]
    label = f"Proprietary ({ext.upper().lstrip('.')})" if ext else "Unknown Binary"
    return FormatInfo(label, "Unsupported", False)

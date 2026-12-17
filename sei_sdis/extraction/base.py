"""Base dataclasses and types for Document Extraction."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SourceReference:
    location: str  # e.g. "Page 1", "Sheet: BOM", "Slide 3", "Line 1-40"
    snippet: str


@dataclass
class ExtractionResult:
    text: str = ""
    method: str = "none"
    ocr_used: bool = False
    verification_state: str = "Unknown"  # Verified | AI Suggested | Needs Verification | Unknown | Extraction Failed
    author: str | None = None
    title: str | None = None
    page_count: int | None = None
    width_px: int | None = None
    height_px: int | None = None
    exif_date: str | None = None
    extra_meta: dict = field(default_factory=dict)
    source_references: list[SourceReference] = field(default_factory=list)
    error: str | None = None

    @property
    def word_count(self) -> int:
        return len(self.text.split()) if self.text else 0

"""Engineering CAD and software/PLC metadata & header inspection."""
from __future__ import annotations

import re
from pathlib import Path

from sei_sdis.extraction.base import ExtractionResult, SourceReference
from sei_sdis.extraction.office_extractor import extract_plain_text


def extract_step_cad(path: Path) -> ExtractionResult:
    """Safely parse STEP (ISO-10303-21) header & product metadata without pretending full geometry."""
    result = ExtractionResult(method="step_header_parser")
    head = path.read_text(encoding="utf-8", errors="replace")[:150000]
    header_match = re.search(r"HEADER;(.*?)ENDSEC;", head, re.DOTALL | re.IGNORECASE)
    lines: list[str] = []
    if header_match:
        header_txt = header_match.group(1).strip()
        lines.append(header_txt)
        result.source_references.append(SourceReference("STEP HEADER", header_txt[:240]))

    products = re.findall(r"PRODUCT\s*\(\s*'([^']+)'\s*,\s*'([^']*)'", head, re.IGNORECASE)
    if products:
        prod_strs = [f"{p[0]} ({p[1]})" if p[1] else p[0] for p in products[:20]]
        result.extra_meta["cad_products"] = prod_strs
        lines.append("CAD Products: " + ", ".join(prod_strs))

    result.text = "\n".join(lines) if lines else head[:2000]
    result.verification_state = "Needs Verification" if result.text.strip() else "Unknown"
    return result


def extract_engineering_or_code(path: Path, ext: str, supported: bool) -> ExtractionResult:
    if not supported:
        return ExtractionResult(
            text="",
            method="unsupported_metadata_only",
            verification_state="Unknown",
            extra_meta={"note": f"Proprietary/binary format {ext}; content extraction is not supported."},
        )
    if ext in {".step", ".stp"}:
        return extract_step_cad(path)
    return extract_plain_text(path, method="source_code_reader")

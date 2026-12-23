"""Indian license plate normalization and validation (no fabrication)."""

from __future__ import annotations

import re
from typing import Tuple

INDIAN_STATE_CODES = {
    "AN", "AP", "AR", "AS", "BR", "CH", "CG", "DD", "DN", "DL",
    "GA", "GJ", "HR", "HP", "JK", "JH", "KA", "KL", "LA", "LD",
    "MP", "MH", "MN", "ML", "MZ", "NL", "OD", "PY", "PB", "RJ",
    "SK", "TN", "TS", "TR", "UP", "UK", "WB", "BH",
}

_PLATE_RE = re.compile(
    r"^(?:([A-Z]{2})[0-9]{1,2}[A-Z]{1,3}[0-9]{4}|([0-9]{2}BH[0-9]{4}[A-Z]{1,2})|(WBXX[0-9]{4}))$"
)


def normalize_plate(raw_text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (raw_text or "").upper())


def format_plate_display(raw_text: str) -> str:
    norm = normalize_plate(raw_text)
    if norm.startswith("WBXX") and len(norm) == 8:
        return f"WB-XX-{norm[4:]}"
    if not norm:
        return "UNREADABLE"
    return norm


def validate_indian_plate(raw_text: str) -> Tuple[bool, str]:
    norm = normalize_plate(raw_text)
    if not norm:
        return False, "Empty plate text"
    if not _PLATE_RE.match(norm):
        return False, "Does not match Indian or WB-XX-#### format"
    if norm.startswith("WBXX"):
        return True, "Valid synthetic demo plate"
    if len(norm) >= 4 and norm[2:4] == "BH":
        return True, "Valid Bharat (BH) series plate"
    if norm[:2] in INDIAN_STATE_CODES:
        return True, f"Valid {norm[:2]} state registration"
    return False, "Unknown state code"

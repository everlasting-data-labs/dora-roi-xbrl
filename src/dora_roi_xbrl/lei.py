"""ISO 17442 Legal Entity Identifier (LEI) Validator & Generator.

Implements ISO/IEC 7064 (MOD 97-10) checksum verification without external dependencies.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

LEI_PATTERN = re.compile(r"^[A-Z0-9]{18}[0-9]{2}$")
LEI_PREFIX_PATTERN = re.compile(r"^[A-Z0-9]{18}$")


@dataclass(frozen=True)
class LeiValidationResult:
    valid: bool
    normalized: str
    reason: str | None = None


def mod97_alphanumeric(value: str) -> int:
    """Compute ISO 7064 MOD 97-10 remainder for an uppercase alphanumeric string (A=10..Z=35)."""
    remainder = 0
    for ch in value:
        code = ord(ch)
        if 48 <= code <= 57:  # '0'..'9'
            remainder = (remainder * 10 + (code - 48)) % 97
        elif 65 <= code <= 90:  # 'A'..'Z'
            remainder = (remainder * 100 + (code - 55)) % 97
        else:
            return -1
    return remainder


def validate_lei(raw: str) -> LeiValidationResult:
    """Validate a 20-character ISO 17442 LEI including MOD 97-10 check digits."""
    normalized = (raw or "").strip().upper()
    if not normalized:
        return LeiValidationResult(valid=False, normalized=normalized, reason="LEI is empty")
    if len(normalized) != 20:
        return LeiValidationResult(
            valid=False,
            normalized=normalized,
            reason=f"LEI must be exactly 20 characters (got {len(normalized)})",
        )
    if not LEI_PATTERN.match(normalized):
        return LeiValidationResult(
            valid=False,
            normalized=normalized,
            reason="LEI must match [A-Z0-9]{18}[0-9]{2} (ISO 17442)",
        )
    rem = mod97_alphanumeric(normalized)
    if rem != 1:
        return LeiValidationResult(
            valid=False,
            normalized=normalized,
            reason=f"Invalid ISO 17442 MOD 97-10 checksum (remainder {rem}, expected 1)",
        )
    return LeiValidationResult(valid=True, normalized=normalized)


def compute_valid_lei(prefix18: str) -> str:
    """Generate a mathematically valid 20-char ISO 17442 LEI from an 18-char alphanumeric base."""
    clean = (prefix18 or "").strip().upper()
    if not LEI_PREFIX_PATTERN.match(clean):
        raise ValueError(f"LEI prefix must be 18 alphanumeric characters, got {prefix18!r}")
    rem = mod97_alphanumeric(f"{clean}00")
    check = 98 - rem
    return f"{clean}{check:02d}"

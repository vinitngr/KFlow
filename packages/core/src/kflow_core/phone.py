"""Phone canonicalization used as the contact unique key."""

from __future__ import annotations

import re


def normalize_phone(value: str) -> str:
    """Canonical E.164-ish digits so '+91 98...' and '+9198...' match.

    Single-org India deployments: a bare 10-digit number gets the +91 prefix.
    Non-digit-only strings are returned stripped as-is.
    """
    raw = (value or "").strip()
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return raw
    if len(digits) == 10:
        digits = f"91{digits}"
    elif len(digits) == 11 and digits.startswith("0"):
        digits = f"91{digits[1:]}"
    return f"+{digits}"

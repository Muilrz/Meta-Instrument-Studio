"""Credential redaction before any Trace payload or error text is stored (C1-F)."""

from __future__ import annotations

import re
from typing import Any

MASK = "[REDACTED]"
SECRET_KEYS = re.compile(
    r"(authorization|api[_-]?key|access[_-]?token|refresh[_-]?token|token|secret|password|"
    r"passwd|cookie|set-cookie|x-csrf-token|credential)",
    re.IGNORECASE,
)
PATTERNS = (
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"\b(?:ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{10,}"),
    re.compile(r"(?i)\b(postgres(?:ql)?(?:\+\w+)?://)[^:@/\s]+:[^@/\s]+@"),
    re.compile(r"(?i)\b(api[_-]?key|token|password|secret)\s*[=:]\s*[^\s,;&]+"),
)


def _text(value: str) -> str:
    value = PATTERNS[0].sub("Bearer " + MASK, value)
    value = PATTERNS[1].sub(MASK, value)
    value = PATTERNS[2].sub(MASK, value)
    value = PATTERNS[3].sub(lambda m: f"{m.group(1)}{MASK}@", value)
    return PATTERNS[4].sub(lambda m: f"{m.group(1)}={MASK}", value)


def redact(value: Any) -> Any:
    """Return a redacted copy: secret-named keys masked, secret-looking text masked."""
    if isinstance(value, dict):
        return {
            key: MASK if isinstance(key, str) and SECRET_KEYS.search(key) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return _text(value)
    return value

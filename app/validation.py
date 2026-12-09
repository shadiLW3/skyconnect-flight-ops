"""Server-side checks for values that arrive from a form or a URL.

The browser's own checks (required, min, max, the list of radio buttons) are
a convenience for the user. Nothing in the application relies on them: every
submitted value is read again here before it is used.
"""
from __future__ import annotations

import re
import uuid
from typing import Optional

_WHOLE_NUMBER = re.compile(r"-?[0-9]{1,6}")


def record_id(value: object) -> Optional[str]:
    """The id in its stored form, or None if the text is not a record id."""
    if not isinstance(value, str) or len(value) != 36:
        return None
    try:
        return str(uuid.UUID(value))
    except ValueError:
        return None


def whole_number(value: object) -> Optional[int]:
    """A number written in plain digits, or None for anything else (blank,
    letters, decimals, digits from another script). A leading minus sign is
    read so the caller can say "out of range" instead of "not a number"."""
    text = value.strip() if isinstance(value, str) else ""
    if not _WHOLE_NUMBER.fullmatch(text):
        return None
    return int(text)


def is_one_line_of_text(value: str) -> bool:
    """No control characters: nothing that could break a notice or a log line."""
    return not any(ord(ch) < 32 or ord(ch) == 127 for ch in value)

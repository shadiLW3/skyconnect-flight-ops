from __future__ import annotations

import re
import uuid
from typing import Optional

_WHOLE_NUMBER = re.compile(r"-?[0-9]{1,6}")


def record_id(value: object) -> Optional[str]:
    if not isinstance(value, str) or len(value) != 36:
        return None
    try:
        return str(uuid.UUID(value))
    except ValueError:
        return None


def whole_number(value: object) -> Optional[int]:
    text = value.strip() if isinstance(value, str) else ""
    if not _WHOLE_NUMBER.fullmatch(text):
        return None
    return int(text)


def is_one_line_of_text(value: str) -> bool:
    return not any(ord(ch) < 32 or ord(ch) == 127 for ch in value)

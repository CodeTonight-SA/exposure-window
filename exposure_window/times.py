"""Reading times the way every command does: ISO dates and date-times, UTC when no zone is given."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional


def parse_time(value: str) -> Optional[datetime]:
    """An ISO date or date-time as an aware UTC datetime, or None when it is not one.

    A time with no zone is read as UTC, and a date with no time is midnight UTC.
    A trailing Z is accepted on every supported Python version.
    """
    text = value.strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text)
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)

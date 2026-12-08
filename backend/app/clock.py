"""Injectable UTC clock and date helpers.

All persistence uses canonical UTC strings so SQLite comparisons stay
lexicographically correct and the demo can be frozen with MEMORYMESH_NOW.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone


UTC = timezone.utc


def parse_dt(value: str | datetime | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = value.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            # Support date-only values without requiring a time component.
            dt = datetime.strptime(text[:10], "%Y-%m-%d")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def now() -> datetime:
    """Return the active time. Tests and screenshots can pin MEMORYMESH_NOW."""
    frozen = os.getenv("MEMORYMESH_NOW")
    if frozen:
        parsed = parse_dt(frozen)
        if parsed is not None:
            return parsed
    return datetime.now(UTC).replace(microsecond=0)


def iso(value: str | datetime | None) -> str | None:
    parsed = parse_dt(value)
    if parsed is None:
        return None
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


def days_ago(days: int, from_dt: datetime | None = None) -> datetime:
    return (from_dt or now()) - timedelta(days=days)


def days_from_now(days: int, from_dt: datetime | None = None) -> datetime:
    return (from_dt or now()) + timedelta(days=days)

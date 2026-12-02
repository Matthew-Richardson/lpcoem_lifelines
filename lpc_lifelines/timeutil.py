"""Time parsing and formatting helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo


LOCAL_TZ = ZoneInfo("America/Denver")


def parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"Timestamp lacks timezone: {value}")
    return parsed


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def local_label(value: datetime) -> str:
    local = value.astimezone(LOCAL_TZ)
    return local.strftime("%-I:%M %p %Z")


def iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

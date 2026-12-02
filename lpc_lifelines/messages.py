"""Compact GroupMe messages for event changes and the daily data rollup."""

from __future__ import annotations

from datetime import datetime

from .feed import ALERT_RANK, FeedItem, FeedResult, LIFELINES
from .timeutil import LOCAL_TZ


def event_message(items: list[FeedItem], now: datetime) -> str:
    highest = max((item.alert_class for item in items), key=lambda value: ALERT_RANK[value])
    lines = [f"LPC LIFELINES | {highest.upper()}"]
    for item in sorted(items, key=lambda value: (-ALERT_RANK[value.alert_class], value.lifeline))[:6]:
        lines.append(f"{LIFELINES[item.lifeline]} — {item.title}: {item.summary}")
    if len(items) > 6:
        lines.append(f"+{len(items) - 6} additional material item(s)")
    lines.append(now.astimezone(LOCAL_TZ).strftime("As of %-I:%M %p %Z"))
    return "\n".join(lines)


def daily_message(results: dict[str, FeedResult], now: datetime) -> str:
    local = now.astimezone(LOCAL_TZ)
    lines = [f"LPC LIFELINES | {local.strftime('%b %-d, 6:30 PM')}"]
    for key in LIFELINES:
        result = results.get(key)
        if not result:
            continue
        lines.append(f"{LIFELINES[key]} — {result.summary}")
    lines.append(local.strftime("Data checked %-I:%M %p %Z"))
    return "\n".join(lines)


def daily_due(config: dict, state: dict, now: datetime) -> bool:
    local = now.astimezone(LOCAL_TZ)
    hour, minute = map(int, config["daily_summary_local_time"].split(":"))
    target_passed = (local.hour, local.minute) >= (hour, minute)
    return target_passed and state.get("last_daily_summary_date") != local.date().isoformat()

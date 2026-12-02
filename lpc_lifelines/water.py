"""Hydrologic data imported from the existing LPC QPF operational monitor."""

from __future__ import annotations

from datetime import datetime, timedelta

from .feed import FeedItem, FeedResult
from .http import FeedError, get_json
from .timeutil import parse_time


HAZARD_CATEGORIES = {"action", "minor", "moderate", "major"}


def fetch(config: dict, now: datetime) -> FeedResult:
    payload = get_json(config["operational_url"])
    checked = parse_time(payload["checked"])
    if now - checked > timedelta(hours=float(config["max_age_hours"])):
        raise FeedError(f"Water operational data are stale: checked {payload['checked']}")

    items: list[FeedItem] = []
    rivers = payload.get("rivers") or {}
    for station, data in rivers.items():
        category = str(data.get("category") or "").lower()
        baseline = str(data.get("baseline_category") or "").lower()
        hazard = data.get("forecast_hazard") or category in HAZARD_CATEGORIES or baseline in HAZARD_CATEGORIES
        if hazard:
            items.append(
                FeedItem(
                    key=f"water:river:{station}",
                    lifeline="water_systems",
                    title=f"River threshold: {station.upper()}",
                    summary=(
                        f"{data.get('cfs', 'n/a')} cfs; stage {data.get('stage_ft', 'n/a')} ft; "
                        f"category {data.get('category') or data.get('baseline_category') or 'hazard'}"
                    ),
                    source="LPC QPF operational monitor",
                    updated=checked,
                    alert_class="monitor",
                    magnitude=float(data.get("cfs") or 0),
                )
            )
    outlook_level = max(
        (int(value.get("level") or 0) for value in (payload.get("outlooks") or {}).values()),
        default=0,
    )
    if outlook_level >= 2:
        items.append(
            FeedItem(
                key="water:wpc-ero",
                lifeline="water_systems",
                title="WPC excessive-rainfall outlook",
                summary=f"Maximum outlook level {outlook_level}; river forecasts remain separate",
                source="LPC QPF operational monitor",
                updated=checked,
                alert_class="tracking",
                magnitude=float(outlook_level),
            )
        )

    river_values = [
        f"{station.upper()} {data.get('baseline_cfs', data.get('cfs', 'n/a'))} cfs"
        for station, data in rivers.items()
    ]
    summary = (
        f"River hazards: {len([item for item in items if item.key.startswith('water:river:')])}; "
        f"ERO max {outlook_level}. " + ", ".join(river_values[:5])
    )
    return FeedResult(
        "water_systems", summary, tuple(items), "LPC QPF operational monitor", checked
    )

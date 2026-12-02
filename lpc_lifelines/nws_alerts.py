"""Route selected NWS/CAP products into relevant FEMA lifeline data feeds."""

from __future__ import annotations

from datetime import datetime
from urllib.parse import urlencode

from .feed import FeedItem, FeedResult
from .http import FeedError, get_json
from .timeutil import parse_time


URL = "https://api.weather.gov/alerts/active"

EVENT_LIFELINE = {
    "911 Telephone Outage Emergency": "communications",
    "Hazardous Materials Warning": "hazardous_materials",
    "Radiological Hazard Warning": "hazardous_materials",
    "Extreme Cold Warning": "health_medical",
    "Excessive Heat Warning": "health_medical",
}


def fetch(config: dict, now: datetime) -> dict[str, FeedResult]:
    payload = get_json(f"{URL}?{urlencode({'area': 'CO'})}")
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        raise FeedError("NWS alerts response did not contain a usable feature collection")
    ugc_codes = set(config["ugc_codes"])
    monitor_events = set(config["monitor_events"])
    tracking_events = set(config["tracking_events"])
    grouped: dict[str, list[FeedItem]] = {
        "safety_security": [],
        "health_medical": [],
        "communications": [],
        "hazardous_materials": [],
    }
    for feature in payload.get("features", []):
        props = feature.get("properties") or {}
        codes = set((props.get("geocode") or {}).get("UGC") or [])
        if not codes.intersection(ugc_codes):
            continue
        event = props.get("event") or "Alert"
        if event in monitor_events:
            alert_class = "monitor"
        elif event in tracking_events:
            alert_class = "tracking"
        else:
            continue
        ends = props.get("ends") or props.get("expires")
        if ends and parse_time(ends) <= now:
            continue
        lifeline = EVENT_LIFELINE.get(event, "safety_security")
        alert_id = feature.get("id") or props.get("id") or f"{event}:{ends}"
        grouped[lifeline].append(
            FeedItem(
                key=f"nws:{alert_id}",
                lifeline=lifeline,
                title=event,
                summary=props.get("headline") or event,
                source="NWS active alerts",
                updated=parse_time(props["sent"]) if props.get("sent") else now,
                alert_class=alert_class,
                details=tuple(
                    value for value in [props.get("areaDesc"), ends and f"Ends {ends}"] if value
                ),
            )
        )

    labels = {
        "safety_security": "high-consequence weather/public-safety",
        "health_medical": "extreme-temperature health",
        "communications": "911/communications",
        "hazardous_materials": "hazardous-materials/radiological",
    }
    return {
        key: FeedResult(
            key,
            (
                f"{len(items)} active {labels[key]} NWS/CAP product{'s' if len(items) != 1 else ''}"
                if items
                else f"0 active {labels[key]} NWS/CAP products"
            ),
            tuple(items),
            "NWS active alerts",
            now,
        )
        for key, items in grouped.items()
    }

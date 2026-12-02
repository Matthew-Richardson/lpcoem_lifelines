"""Public AirNow daily monitor data for La Plata County."""

from __future__ import annotations

from datetime import datetime

from .feed import FeedItem, FeedResult
from .geo import point_in_geometry
from .http import FeedError, get_text


URL = "https://files.airnowtech.org/airnow/today/daily_data_v2.dat"


def fetch(county_geometry: dict, now: datetime) -> FeedResult:
    text = get_text(URL)
    rows = []
    parsed_records = 0
    for line in text.splitlines():
        parts = line.split("|")
        if len(parts) < 13:
            continue
        try:
            lat, lng = float(parts[10]), float(parts[11])
        except ValueError:
            continue
        parsed_records += 1
        if not point_in_geometry(lng, lat, county_geometry):
            continue
        try:
            value = float(parts[5])
            aqi = int(parts[8])
        except ValueError:
            continue
        rows.append(
            {
                "date": parts[0],
                "site": parts[2],
                "parameter": parts[3],
                "units": parts[4],
                "value": value,
                "source": parts[7],
                "aqi": aqi,
            }
        )

    if parsed_records == 0:
        raise FeedError("AirNow response did not contain usable monitor records")

    items: list[FeedItem] = []
    valid_aqi = [row for row in rows if row["aqi"] >= 0]
    if valid_aqi:
        highest = max(valid_aqi, key=lambda row: row["aqi"])
        if highest["aqi"] >= 151:
            alert_class = "monitor"
        elif highest["aqi"] >= 101:
            alert_class = "tracking"
        else:
            alert_class = None
        items.append(
            FeedItem(
                key="airnow:lpc-aqi",
                lifeline="health_medical",
                title="Air quality",
                summary=f"Highest reported AQI {highest['aqi']} at {highest['site']} ({highest['parameter']})",
                source="AirNow daily monitor data",
                updated=now,
                alert_class=alert_class,
                magnitude=float(highest["aqi"]),
            )
        )

    readings = ", ".join(
        f"{row['site']} {row['parameter']} {row['value']:g} {row['units']}"
        for row in rows[:5]
    )
    summary = f"{len(rows)} AirNow monitor record{'s' if len(rows) != 1 else ''} in La Plata County"
    if readings:
        summary += f": {readings}"
    return FeedResult(
        "health_medical", summary, tuple(items), "AirNow daily monitor data", now
    )

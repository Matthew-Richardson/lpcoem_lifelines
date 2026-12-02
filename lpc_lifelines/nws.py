"""NWS hourly temperature guidance near active outage areas."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from .http import FeedError, get_json
from .timeutil import parse_time


@dataclass(frozen=True)
class TemperatureWindow:
    minimum_f: float
    maximum_f: float
    through: datetime
    source_points: int


def _hourly_url(lat: float, lng: float) -> str:
    point = get_json(f"https://api.weather.gov/points/{lat:.4f},{lng:.4f}")
    url = (point.get("properties") or {}).get("forecastHourly")
    if not url:
        raise FeedError(f"NWS points response lacked forecastHourly for {lat:.4f},{lng:.4f}")
    return url


def fetch_temperature_window(
    points: list[tuple[float, float]], now: datetime, lookahead_hours: int
) -> TemperatureWindow:
    if not points:
        raise FeedError("No outage locations were available for temperature guidance")
    values: list[float] = []
    through = now + timedelta(hours=lookahead_hours)
    for lat, lng in points[:3]:
        hourly = get_json(_hourly_url(lat, lng))
        periods = (hourly.get("properties") or {}).get("periods", [])
        for period in periods:
            start = parse_time(period["startTime"])
            if now - timedelta(hours=1) <= start <= through:
                temperature = float(period["temperature"])
                unit = period.get("temperatureUnit", "F")
                if unit == "C":
                    temperature = temperature * 9 / 5 + 32
                values.append(temperature)
    if not values:
        raise FeedError("NWS hourly forecasts contained no temperatures in the requested window")
    return TemperatureWindow(min(values), max(values), through, min(len(points), 3))

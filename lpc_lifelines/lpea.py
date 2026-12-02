"""LPEA outage feed parsing and freshness validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from .geo import point_in_geometry
from .http import FeedError, get_json
from .timeutil import parse_time


BASE_URL = "https://outage.lpea.coop/data"


@dataclass(frozen=True)
class Outage:
    outage_id: str
    lat: float
    lng: float
    started: datetime
    modified: datetime | None
    meters_out: int
    meters_initial: int
    meters_restored: int
    verified: bool
    crew_assigned: bool
    planned: bool
    cause: str | None
    restoration_estimate: datetime | None


@dataclass(frozen=True)
class LpeaSnapshot:
    updated: datetime
    service_area_out: int
    service_area_served: int
    lpc_outages: tuple[Outage, ...]

    @property
    def lpc_meters_out(self) -> int:
        return sum(item.meters_out for item in self.lpc_outages)


def _optional_time(value: str | None) -> datetime | None:
    return parse_time(value) if value else None


def fetch_snapshot(now: datetime, county_geometry: dict, max_age_minutes: int) -> LpeaSnapshot:
    summary = get_json(f"{BASE_URL}/outageSummary.json")
    raw_outages = get_json(f"{BASE_URL}/outages.json")
    updated = parse_time(summary["updateTime"])
    age = now - updated
    if age < timedelta(minutes=-5):
        raise FeedError(f"LPEA update time is unexpectedly in the future: {summary['updateTime']}")
    if age > timedelta(minutes=max_age_minutes):
        raise FeedError(
            f"LPEA data are stale: updated {summary['updateTime']} ({int(age.total_seconds() // 60)} minutes old)"
        )

    selected: list[Outage] = []
    for raw in raw_outages:
        point = raw.get("outagePoint") or {}
        lat, lng = point.get("lat"), point.get("lng")
        if lat is None or lng is None or not point_in_geometry(float(lng), float(lat), county_geometry):
            continue
        selected.append(
            Outage(
                outage_id=str(raw["outageRecID"]),
                lat=float(lat),
                lng=float(lng),
                started=parse_time(raw["outageStartTime"]),
                modified=_optional_time(raw.get("outageModifiedTime")),
                meters_out=int(raw.get("customersOutNow") or 0),
                meters_initial=int(raw.get("customersOutInitially") or 0),
                meters_restored=int(raw.get("customersRestored") or 0),
                verified=bool(raw.get("verified")),
                crew_assigned=bool(raw.get("crewAssigned")),
                planned=bool(raw.get("isPlanned")),
                cause=raw.get("cause"),
                restoration_estimate=_optional_time(raw.get("estimatedTimeOfRestoral")),
            )
        )

    return LpeaSnapshot(
        updated=updated,
        service_area_out=int(summary.get("customersOutNow") or 0),
        service_area_served=int(summary.get("customersServed") or 0),
        lpc_outages=tuple(selected),
    )

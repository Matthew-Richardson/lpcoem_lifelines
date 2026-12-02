"""LPEA outage data with temperature-dependent notification persistence."""

from __future__ import annotations

from datetime import datetime

from .decision import empty_state, evaluate, select_tier
from .feed import FeedItem, FeedResult
from .geo import fetch_lpc_geometry
from .http import FeedError
from .lpea import fetch_snapshot
from .nws import TemperatureWindow, fetch_temperature_window
from .timeutil import local_label


def fetch(config: dict, prior_state: dict, now: datetime, county_geometry: dict | None = None):
    geometry = county_geometry or fetch_lpc_geometry()
    snapshot = fetch_snapshot(now, geometry, int(config["source_max_age_minutes"]))
    temperatures: TemperatureWindow | None = None
    if snapshot.lpc_outages:
        largest = sorted(snapshot.lpc_outages, key=lambda item: item.meters_out, reverse=True)
        try:
            temperatures = fetch_temperature_window(
                [(item.lat, item.lng) for item in largest],
                now,
                int(config["temperature_lookahead_hours"]),
            )
        except FeedError:
            temperatures = None
    tier = select_tier(
        config,
        temperatures.minimum_f if temperatures else None,
        temperatures.maximum_f if temperatures else None,
    )
    decision = evaluate(
        config, prior_state or empty_state(), now, snapshot.lpc_meters_out, tier
    )
    count = snapshot.lpc_meters_out
    if decision.state.get("alert_active"):
        alert_class = "monitor" if count >= int(config["immediate_meter_threshold"]) else "tracking"
    else:
        alert_class = None
    crews = sum(1 for outage in snapshot.lpc_outages if outage.crew_assigned)
    details = [
        f"{len(snapshot.lpc_outages)} outage area{'s' if len(snapshot.lpc_outages) != 1 else ''}",
        f"crew assigned to {crews}",
        f"source updated {local_label(snapshot.updated)}",
    ]
    if temperatures:
        details.append(
            f"NWS next 6 hr {temperatures.minimum_f:.0f}-{temperatures.maximum_f:.0f}F"
        )
    item = FeedItem(
        key="lpea:aggregate",
        lifeline="energy",
        title="LPEA outages",
        summary=f"{count} meters out in La Plata County",
        source="LPEA outage viewer",
        updated=snapshot.updated,
        alert_class=alert_class,
        details=tuple(details),
        magnitude=float(count),
    )
    result = FeedResult(
        "energy",
        f"LPEA: {count} meters out in La Plata County across {len(snapshot.lpc_outages)} area{'s' if len(snapshot.lpc_outages) != 1 else ''}",
        (item,),
        "LPEA outage viewer",
        snapshot.updated,
    )
    return result, decision.state

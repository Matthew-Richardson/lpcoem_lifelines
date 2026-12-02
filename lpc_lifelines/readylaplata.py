"""Active evacuation zones and incident shelter data from ReadyLaPlata."""

from __future__ import annotations

from datetime import datetime
from urllib.parse import urlencode

from .feed import FeedItem, FeedResult
from .http import FeedError, get_json


ZONE_URL = "https://services2.arcgis.com/ilLrLpXfElYxSy9y/ArcGIS/rest/services/LPC_Evac_Zones_View/FeatureServer/0/query"
INCIDENT_URL = "https://raw.githubusercontent.com/Matthew-Richardson/readyplatav2/main/incident.json"


def fetch(now: datetime) -> dict[str, FeedResult]:
    query = urlencode(
        {
            "where": "Live=1",
            "outFields": "STATUS,zonename,incident,Live,Description",
            "returnGeometry": "false",
            "f": "json",
        }
    )
    zones = get_json(f"{ZONE_URL}?{query}")
    incident_details = get_json(INCIDENT_URL)
    if (
        not isinstance(zones, dict)
        or zones.get("error")
        or not isinstance(zones.get("features"), list)
    ):
        raise FeedError("ReadyLaPlata zone response did not contain usable features")
    if not isinstance(incident_details, list):
        raise FeedError("ReadyLaPlata incident response was not a usable list")
    by_name = {
        str(item.get("name") or "").strip().lower(): item
        for item in incident_details
        if item.get("name")
    }

    zone_items: list[FeedItem] = []
    active_incidents: set[str] = set()
    for feature in zones.get("features", []):
        attrs = feature.get("attributes") or {}
        status = str(attrs.get("STATUS") or "").strip()
        if status.lower() in {"", "planning", "all clear", "all-clear", "ready"}:
            continue
        incident = str(attrs.get("incident") or "").strip()
        if incident:
            active_incidents.add(incident)
        status_lower = status.lower()
        alert_class = "monitor" if status_lower in {"go", "shelter-in-place", "shelter in place"} else "tracking"
        zone = attrs.get("zonename") or "Unnamed zone"
        zone_items.append(
            FeedItem(
                key=f"readylaplata:zone:{zone}",
                lifeline="safety_security",
                title=f"{status}: {zone}",
                summary=incident or attrs.get("Description") or "Active public safety zone",
                source="ReadyLaPlata",
                updated=now,
                alert_class=alert_class,
            )
        )

    shelter_items: list[FeedItem] = []
    for incident in sorted(active_incidents):
        detail = by_name.get(incident.lower())
        if not detail:
            continue
        parts = []
        if detail.get("shelters"):
            parts.append(f"Shelter: {detail['shelters']}")
        if detail.get("checkIn"):
            parts.append(f"Check-in: {detail['checkIn']}")
        if detail.get("smallAnimals"):
            parts.append(f"Small animals: {detail['smallAnimals']}")
        if detail.get("largeAnimals"):
            parts.append(f"Large animals: {detail['largeAnimals']}")
        if not parts:
            continue
        shelter_items.append(
            FeedItem(
                key=f"readylaplata:shelter:{incident.lower()}",
                lifeline="food_hydration_shelter",
                title=f"Incident support: {incident}",
                summary="; ".join(parts[:2]),
                source="ReadyLaPlata",
                updated=now,
                alert_class="tracking",
                details=tuple(parts[2:]),
            )
        )

    return {
        "safety_security": FeedResult(
            "safety_security",
            f"{len(zone_items)} active public evacuation/access zone{'s' if len(zone_items) != 1 else ''}",
            tuple(zone_items), "ReadyLaPlata", now,
        ),
        "food_hydration_shelter": FeedResult(
            "food_hydration_shelter",
            f"{len(shelter_items)} active incident shelter/check-in record{'s' if len(shelter_items) != 1 else ''}",
            tuple(shelter_items), "ReadyLaPlata", now,
        ),
    }

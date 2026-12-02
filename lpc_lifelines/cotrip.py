"""CDOT COtrip disruptions spatially intersecting La Plata County."""

from __future__ import annotations

from datetime import datetime
from urllib.parse import urlencode

from .feed import FeedItem, FeedResult
from .geo import point_in_geometry
from .http import FeedError, get_json


URL = "https://maps.codot.gov/server/rest/services/Hosted/CoTrip_Alerts_Polyline_%28Live%29_Public_View/FeatureServer/0/query"


def _vertices(geometry: dict):
    kind = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if kind == "LineString":
        yield from coords
    elif kind == "MultiLineString":
        for line in coords:
            yield from line


def _inside(feature: dict, county_geometry: dict) -> bool:
    props = feature.get("properties") or {}
    lat, lng = props.get("startlatitude"), props.get("startlongitude")
    if lat is not None and lng is not None:
        if point_in_geometry(float(lng), float(lat), county_geometry):
            return True
    return any(
        point_in_geometry(float(x), float(y), county_geometry)
        for x, y in _vertices(feature.get("geometry") or {})
    )


def fetch(config: dict, county_geometry: dict, now: datetime) -> FeedResult:
    query = urlencode(
        {
            "where": "1=1",
            "outFields": "*",
            "returnGeometry": "true",
            "outSR": "4326",
            "f": "geojson",
        }
    )
    payload = get_json(f"{URL}?{query}")
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        raise FeedError("COtrip response did not contain a usable feature collection")
    tracking_terms = tuple(term.lower() for term in config["tracking_terms"])
    monitor_terms = tuple(term.lower() for term in config["monitor_terms"])
    items: list[FeedItem] = []
    for feature in payload.get("features", []):
        if not _inside(feature, county_geometry):
            continue
        props = feature.get("properties") or {}
        text = " ".join(
            str(props.get(field) or "")
            for field in ("title", "headline", "description", "impact", "roadwayclosure")
        ).lower()
        closure = str(props.get("roadwayclosure") or "").lower()
        if any(term in text for term in monitor_terms) or closure in {"true", "yes", "1", "closed"}:
            alert_class = "monitor"
        elif any(term in text for term in tracking_terms):
            alert_class = "tracking"
        else:
            continue
        alert_id = props.get("alertid") or props.get("globalid") or props.get("objectid")
        road = props.get("roadname") or "State route"
        headline = props.get("headline") or props.get("title") or props.get("impact") or "Disruption"
        items.append(
            FeedItem(
                key=f"cotrip:{alert_id}",
                lifeline="transportation",
                title=f"{road} disruption",
                summary=headline,
                source="CDOT COtrip live alerts",
                updated=now,
                alert_class=alert_class,
                details=tuple(
                    value for value in [props.get("locationdescription"), props.get("description")] if value
                ),
            )
        )
    summary = f"{len(items)} qualifying COtrip closure/restriction{'s' if len(items) != 1 else ''} in La Plata County"
    return FeedResult("transportation", summary, tuple(items), "CDOT COtrip", now)

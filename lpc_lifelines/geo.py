"""County boundary retrieval and point-in-polygon operations."""

from __future__ import annotations

from typing import Iterable
from urllib.parse import urlencode

from .http import FeedError, get_json


TIGERWEB_URL = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/1/query"


def fetch_lpc_geometry() -> dict:
    query = urlencode(
        {
            "where": "STATE='08' AND COUNTY='067'",
            "outFields": "NAME,GEOID",
            "returnGeometry": "true",
            "outSR": "4326",
            "f": "geojson",
        }
    )
    payload = get_json(f"{TIGERWEB_URL}?{query}")
    features = payload.get("features", [])
    if len(features) != 1:
        raise FeedError(f"Expected one La Plata County boundary; received {len(features)}")
    geometry = features[0].get("geometry")
    if not geometry or geometry.get("type") not in {"Polygon", "MultiPolygon"}:
        raise FeedError("La Plata County boundary geometry is missing or unsupported")
    return geometry


def _point_in_ring(lng: float, lat: float, ring: Iterable[Iterable[float]]) -> bool:
    points = list(ring)
    inside = False
    j = len(points) - 1
    for i, (xi, yi) in enumerate(points):
        xj, yj = points[j]
        intersects = ((yi > lat) != (yj > lat)) and (
            lng < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-15) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def point_in_geometry(lng: float, lat: float, geometry: dict) -> bool:
    polygons = (
        [geometry["coordinates"]]
        if geometry.get("type") == "Polygon"
        else geometry.get("coordinates", [])
    )
    for polygon in polygons:
        if not polygon or not _point_in_ring(lng, lat, polygon[0]):
            continue
        if any(_point_in_ring(lng, lat, hole) for hole in polygon[1:]):
            continue
        return True
    return False

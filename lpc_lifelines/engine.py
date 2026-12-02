"""Collect public lifeline feeds and detect material alert-worthy changes."""

from __future__ import annotations

from datetime import datetime
from typing import Callable

from . import airnow, cotrip, energy, nws_alerts, readylaplata, water
from .feed import ALERT_RANK, FeedItem, FeedResult
from .geo import fetch_lpc_geometry


def empty_state() -> dict:
    return {
        "version": 2,
        "power_state": {},
        "items": {},
        "last_daily_summary_date": None,
    }


def _merge(results: dict[str, FeedResult], incoming: FeedResult) -> None:
    existing = results.get(incoming.lifeline)
    if not existing:
        results[incoming.lifeline] = incoming
        return
    summaries = [part for part in [existing.summary, incoming.summary] if part]
    results[incoming.lifeline] = FeedResult(
        lifeline=incoming.lifeline,
        summary="; ".join(summaries),
        items=existing.items + incoming.items,
        source=" + ".join(filter(None, [existing.source, incoming.source])),
        updated=max(
            (value for value in [existing.updated, incoming.updated] if value),
            default=None,
        ),
    )


def collect(config: dict, prior: dict, now: datetime):
    results: dict[str, FeedResult] = {}
    errors: list[str] = []
    successful: set[str] = set()
    geometry = None
    try:
        geometry = fetch_lpc_geometry()
    except Exception as exc:  # each dependent module is omitted, not treated as normal
        errors.append(f"County boundary: {exc}")

    def add_many(fetcher: Callable[[], dict[str, FeedResult]], label: str) -> None:
        try:
            fetched = fetcher()
            for result in fetched.values():
                _merge(results, result)
                successful.add(result.lifeline)
        except Exception as exc:
            errors.append(f"{label}: {exc}")

    add_many(lambda: nws_alerts.fetch(config["nws_alerts"], now), "NWS alerts")
    add_many(lambda: readylaplata.fetch(now), "ReadyLaPlata")

    power_state = prior.get("power_state") or {}
    if geometry:
        try:
            result, power_state = energy.fetch(config, power_state, now, geometry)
            _merge(results, result)
            successful.add("energy")
        except Exception as exc:
            errors.append(f"LPEA: {exc}")
        try:
            result = cotrip.fetch(config["transportation"], geometry, now)
            _merge(results, result)
            successful.add("transportation")
        except Exception as exc:
            errors.append(f"COtrip: {exc}")
        try:
            result = airnow.fetch(geometry, now)
            _merge(results, result)
            successful.add("health_medical")
        except Exception as exc:
            errors.append(f"AirNow: {exc}")

    try:
        result = water.fetch(config["water"], now)
        _merge(results, result)
        successful.add("water_systems")
    except Exception as exc:
        errors.append(f"Water: {exc}")

    return results, successful, power_state, errors


def detect_events(
    results: dict[str, FeedResult], successful: set[str], prior: dict, config: dict
):
    previous = prior.get("items") or {}
    current_items = {
        item.key: item for result in results.values() for item in result.items
    }
    next_items: dict[str, dict] = {}
    triggered: list[FeedItem] = []

    # Preserve source state if that source/lifeline was not successfully queried.
    for key, entry in previous.items():
        if entry.get("lifeline") not in successful:
            next_items[key] = entry

    for key, item in current_items.items():
        old = previous.get(key) or {}
        entry = {
            "lifeline": item.lifeline,
            "fingerprint": item.fingerprint,
            "alert_class": item.alert_class,
            "magnitude": item.magnitude,
            "last_notified_class": old.get("last_notified_class"),
            "last_notified_fingerprint": old.get("last_notified_fingerprint"),
            "last_notified_magnitude": old.get("last_notified_magnitude"),
        }
        notify = False
        if item.alert_class:
            last_class = entry["last_notified_class"]
            if not last_class:
                notify = True
            elif ALERT_RANK[item.alert_class] > ALERT_RANK[last_class]:
                notify = True
            elif item.magnitude is not None and entry["last_notified_magnitude"] is not None:
                old_value = float(entry["last_notified_magnitude"])
                if item.key == "lpea:aggregate":
                    needed = max(
                        float(config["escalation_min_meters"]),
                        old_value * float(config["escalation_fraction"]),
                    )
                    notify = item.magnitude >= old_value + needed
                else:
                    notify = item.magnitude >= max(old_value + 1, old_value * 1.25)
            elif item.fingerprint != entry["last_notified_fingerprint"]:
                notify = True
        if notify:
            triggered.append(item)
            entry.update(
                last_notified_class=item.alert_class,
                last_notified_fingerprint=item.fingerprint,
                last_notified_magnitude=item.magnitude,
            )
        next_items[key] = entry
    return triggered, next_items, current_items


def mark_current_notified(items: dict[str, FeedItem], state_items: dict[str, dict]) -> None:
    for key, item in items.items():
        if not item.alert_class or key not in state_items:
            continue
        state_items[key].update(
            last_notified_class=item.alert_class,
            last_notified_fingerprint=item.fingerprint,
            last_notified_magnitude=item.magnitude,
        )

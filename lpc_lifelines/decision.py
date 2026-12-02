"""Threshold selection and outage alert state machine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from .timeutil import iso_utc, parse_time


@dataclass(frozen=True)
class Tier:
    name: str
    meter_threshold: int
    persistence_minutes: int


@dataclass(frozen=True)
class Decision:
    event: str | None
    reason: str
    state: dict[str, Any]


def select_tier(config: dict, minimum_f: float | None, maximum_f: float | None) -> Tier:
    tiers = config["temperature_tiers"]
    if minimum_f is None or maximum_f is None:
        fallback = next(item for item in tiers if item["name"] == "cold")
        return Tier(fallback["name"], fallback["meter_threshold"], fallback["persistence_minutes"])
    for item in tiers:
        condition = item["condition"]
        if condition == "min_lte" and minimum_f <= item["temperature_f"]:
            return Tier(item["name"], item["meter_threshold"], item["persistence_minutes"])
        if condition == "max_gte" and maximum_f >= item["temperature_f"]:
            return Tier(item["name"], item["meter_threshold"], item["persistence_minutes"])
    item = next(item for item in tiers if item["condition"] == "default")
    return Tier(item["name"], item["meter_threshold"], item["persistence_minutes"])


def empty_state() -> dict[str, Any]:
    return {
        "candidate_since": None,
        "recovery_since": None,
        "alert_active": False,
        "last_alert_count": 0,
        "last_alert_tier": None,
        "last_event_at": None,
    }


def evaluate(config: dict, prior: dict[str, Any], now: datetime, count: int, tier: Tier) -> Decision:
    state = {**empty_state(), **prior}
    immediate = count >= int(config["immediate_meter_threshold"])
    qualifying = count >= tier.meter_threshold

    if state["alert_active"]:
        if qualifying:
            state["recovery_since"] = None
            growth_needed = max(
                int(config["escalation_min_meters"]),
                int(state["last_alert_count"] * float(config["escalation_fraction"])),
            )
            worse_tier = state["last_alert_tier"] != tier.name and tier.meter_threshold < int(
                state.get("last_alert_threshold") or 10**9
            )
            if count >= int(state["last_alert_count"]) + growth_needed or worse_tier:
                state.update(
                    last_alert_count=count,
                    last_alert_tier=tier.name,
                    last_alert_threshold=tier.meter_threshold,
                    last_event_at=iso_utc(now),
                )
                return Decision("escalation", "material outage increase or worse temperature tier", state)
            return Decision(None, "active alert unchanged", state)

        if not state["recovery_since"]:
            state["recovery_since"] = iso_utc(now)
            return Decision(None, "recovery persistence started", state)
        elapsed = now - parse_time(state["recovery_since"])
        if elapsed >= timedelta(minutes=int(config["recovery_minutes"])):
            restored_from = int(state["last_alert_count"])
            state = empty_state()
            state["last_event_at"] = iso_utc(now)
            state["restored_from_count"] = restored_from
            return Decision("recovery", "outage remained below threshold", state)
        return Decision(None, "recovery persistence continuing", state)

    if not qualifying:
        if state["candidate_since"]:
            state["candidate_since"] = None
            return Decision(None, "candidate cleared", state)
        return Decision(None, "below notification threshold", state)

    if immediate:
        state.update(
            candidate_since=None,
            recovery_since=None,
            alert_active=True,
            last_alert_count=count,
            last_alert_tier=tier.name,
            last_alert_threshold=tier.meter_threshold,
            last_event_at=iso_utc(now),
        )
        return Decision("initial", "immediate meter threshold exceeded", state)

    if not state["candidate_since"]:
        state["candidate_since"] = iso_utc(now)
        state["candidate_tier"] = tier.name
        return Decision(None, "threshold persistence started", state)

    elapsed = now - parse_time(state["candidate_since"])
    if elapsed >= timedelta(minutes=tier.persistence_minutes):
        state.update(
            candidate_since=None,
            recovery_since=None,
            alert_active=True,
            last_alert_count=count,
            last_alert_tier=tier.name,
            last_alert_threshold=tier.meter_threshold,
            last_event_at=iso_utc(now),
        )
        return Decision("initial", "threshold persisted for required duration", state)
    return Decision(None, "threshold persistence continuing", state)

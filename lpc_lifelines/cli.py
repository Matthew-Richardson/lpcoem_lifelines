"""Orchestrate one lifelines monitoring check."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from .decision import empty_state, evaluate, select_tier
from .geo import fetch_lpc_geometry
from .groupme import DeliveryError, send_message
from .http import FeedError
from .lpea import fetch_snapshot
from .message import build_message
from .nws import TemperatureWindow, fetch_temperature_window
from .timeutil import now_utc, parse_time


ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path, fallback: dict | None = None) -> dict:
    if not path.exists():
        return fallback or {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run(now: datetime, dry_run: bool, config_path: Path, state_path: Path) -> int:
    config = _load(config_path)
    prior = _load(state_path, empty_state())
    geometry = fetch_lpc_geometry()
    snapshot = fetch_snapshot(now, geometry, int(config["source_max_age_minutes"]))

    temperatures: TemperatureWindow | None = None
    if snapshot.lpc_outages:
        largest = sorted(snapshot.lpc_outages, key=lambda item: item.meters_out, reverse=True)
        points = [(item.lat, item.lng) for item in largest]
        try:
            temperatures = fetch_temperature_window(
                points, now, int(config["temperature_lookahead_hours"])
            )
        except FeedError as exc:
            print(f"WARNING: {exc}; cold-tier thresholds will be used", file=sys.stderr)

    tier = select_tier(
        config,
        temperatures.minimum_f if temperatures else None,
        temperatures.maximum_f if temperatures else None,
    )
    decision = evaluate(config, prior, now, snapshot.lpc_meters_out, tier)
    delivery_enabled = os.getenv("DELIVERY_ENABLED", "false").lower() == "true"

    print(
        json.dumps(
            {
                "event": decision.event,
                "reason": decision.reason,
                "lpc_meters_out": snapshot.lpc_meters_out,
                "lpc_outage_areas": len(snapshot.lpc_outages),
                "source_updated": snapshot.updated.isoformat(),
                "tier": tier.name,
                "threshold": tier.meter_threshold,
                "persistence_minutes": tier.persistence_minutes,
                "state_changed": decision.state != prior,
            },
            indent=2,
        )
    )

    if dry_run or not delivery_enabled:
        if decision.event:
            message = build_message(decision, snapshot, tier, temperatures)
            print(f"DRY RUN - message not sent:\n{message}")
        return 0

    if not decision.event:
        if decision.state != prior:
            _save(state_path, decision.state)
        return 0

    message = build_message(decision, snapshot, tier, temperatures)
    send_message(os.getenv("GROUPME_BOT_ID", ""), message)
    if decision.state != prior:
        _save(state_path, decision.state)
    print("GroupMe accepted the message (HTTP 202).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--now", help="ISO-8601 test time; defaults to current UTC time")
    parser.add_argument("--config", type=Path, default=ROOT / "config.json")
    parser.add_argument("--state", type=Path, default=ROOT / "state" / "lifelines_state.json")
    args = parser.parse_args(argv)
    now = parse_time(args.now) if args.now else now_utc()
    try:
        return run(now, args.dry_run, args.config, args.state)
    except (FeedError, DeliveryError, KeyError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

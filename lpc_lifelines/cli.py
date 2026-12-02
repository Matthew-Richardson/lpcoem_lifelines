"""Run one LPC Lifelines public-data check."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .engine import collect, detect_events, empty_state, mark_current_notified
from .groupme import DeliveryError, send_message
from .http import FeedError
from .messages import daily_due, daily_message, event_message
from .timeutil import LOCAL_TZ, now_utc, parse_time


ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path, fallback: dict | None = None) -> dict:
    if not path.exists():
        return fallback or {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _migrate_state(raw: dict) -> dict:
    if raw.get("version") == 2:
        return {**empty_state(), **raw}
    state = empty_state()
    if raw:
        state["power_state"] = raw
    return state


def run(now, dry_run: bool, force_daily: bool, config_path: Path, state_path: Path) -> int:
    config = _load(config_path)
    prior = _migrate_state(_load(state_path))
    results, successful, power_state, errors = collect(config, prior, now)
    for error in errors:
        print(f"WARNING: {error}", file=sys.stderr)
    if not results:
        raise FeedError("No public lifeline data source completed successfully")

    triggered, item_state, current_items = detect_events(results, successful, prior, config)
    due = force_daily or daily_due(config, prior, now)
    next_state = {
        "version": 2,
        "power_state": power_state,
        "items": item_state,
        "last_daily_summary_date": prior.get("last_daily_summary_date"),
    }
    message = None
    message_type = None
    if due:
        message = daily_message(results, now)
        message_type = "daily"
        mark_current_notified(current_items, item_state)
        next_state["last_daily_summary_date"] = now.astimezone(LOCAL_TZ).date().isoformat()
    elif triggered:
        message = event_message(triggered, now)
        message_type = "event"

    print(
        json.dumps(
            {
                "message_type": message_type,
                "material_items": [item.key for item in triggered],
                "successful_lifelines": sorted(successful),
                "source_errors": errors,
                "state_changed": next_state != prior,
            },
            indent=2,
        )
    )

    delivery_enabled = os.getenv("DELIVERY_ENABLED", "false").lower() == "true"
    if dry_run or not delivery_enabled:
        if message:
            print(f"DRY RUN - message not sent:\n{message}")
        return 0

    if message:
        send_message(os.getenv("GROUPME_BOT_ID", ""), message)
        print("GroupMe accepted the message (HTTP 202).")
    if next_state != prior:
        _save(state_path, next_state)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force-daily", action="store_true")
    parser.add_argument("--now", help="ISO-8601 test time; defaults to current UTC time")
    parser.add_argument("--config", type=Path, default=ROOT / "config.json")
    parser.add_argument("--state", type=Path, default=ROOT / "state" / "lifelines_state.json")
    args = parser.parse_args(argv)
    now = parse_time(args.now) if args.now else now_utc()
    try:
        return run(now, args.dry_run, args.force_daily, args.config, args.state)
    except (FeedError, DeliveryError, KeyError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

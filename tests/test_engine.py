from datetime import datetime, timezone
import unittest

from lpc_lifelines.engine import detect_events
from lpc_lifelines.feed import FeedItem, FeedResult


NOW = datetime(2026, 12, 2, 3, 0, tzinfo=timezone.utc)
CONFIG = {"escalation_min_meters": 100, "escalation_fraction": 0.25}


def result(item):
    return FeedResult(item.lifeline, "summary", (item,), item.source, NOW)


class EventDetectionTests(unittest.TestCase):
    def test_new_tracking_item_notifies_once(self):
        item = FeedItem(
            key="cotrip:1",
            lifeline="transportation",
            title="US 160 disruption",
            summary="Full closure",
            source="COtrip",
            alert_class="tracking",
        )
        triggered, state, _ = detect_events(
            {"transportation": result(item)}, {"transportation"}, {"items": {}}, CONFIG
        )
        self.assertEqual([value.key for value in triggered], ["cotrip:1"])
        again, _, _ = detect_events(
            {"transportation": result(item)},
            {"transportation"},
            {"items": state},
            CONFIG,
        )
        self.assertEqual(again, [])

    def test_recovery_does_not_notify(self):
        prior = {
            "items": {
                "nws:1": {
                    "lifeline": "safety_security",
                    "last_notified_class": "monitor",
                    "last_notified_fingerprint": "old",
                    "last_notified_magnitude": None,
                }
            }
        }
        triggered, state, _ = detect_events({}, {"safety_security"}, prior, CONFIG)
        self.assertEqual(triggered, [])
        self.assertNotIn("nws:1", state)

    def test_failed_lifeline_preserves_prior_item_state(self):
        prior_item = {
            "lifeline": "water_systems",
            "last_notified_class": "monitor",
            "last_notified_fingerprint": "abc",
            "last_notified_magnitude": 1000,
        }
        triggered, state, _ = detect_events({}, set(), {"items": {"water:1": prior_item}}, CONFIG)
        self.assertEqual(triggered, [])
        self.assertEqual(state["water:1"], prior_item)


if __name__ == "__main__":
    unittest.main()

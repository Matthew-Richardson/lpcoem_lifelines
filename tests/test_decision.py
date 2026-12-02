from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import unittest

from lpc_lifelines.decision import empty_state, evaluate, select_tier


ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text())
NOW = datetime(2026, 12, 2, 3, 0, tzinfo=timezone.utc)


class DecisionTests(unittest.TestCase):
    def test_severe_cold_tier(self):
        tier = select_tier(CONFIG, 10, 24)
        self.assertEqual((tier.name, tier.meter_threshold, tier.persistence_minutes), ("severe cold", 25, 15))

    def test_temperature_failure_uses_cold_tier(self):
        tier = select_tier(CONFIG, None, None)
        self.assertEqual(tier.name, "cold")

    def test_persistence_before_initial_alert(self):
        tier = select_tier(CONFIG, 25, 35)
        first = evaluate(CONFIG, empty_state(), NOW, 70, tier)
        self.assertIsNone(first.event)
        early = evaluate(CONFIG, first.state, NOW + timedelta(minutes=20), 70, tier)
        self.assertIsNone(early.event)
        due = evaluate(CONFIG, early.state, NOW + timedelta(minutes=30), 70, tier)
        self.assertEqual(due.event, "initial")

    def test_immediate_large_outage(self):
        tier = select_tier(CONFIG, 50, 60)
        decision = evaluate(CONFIG, empty_state(), NOW, 500, tier)
        self.assertEqual(decision.event, "initial")

    def test_recovery_requires_persistence(self):
        tier = select_tier(CONFIG, 20, 30)
        state = empty_state()
        state.update(alert_active=True, last_alert_count=100, last_alert_tier="cold", last_alert_threshold=50)
        first = evaluate(CONFIG, state, NOW, 5, tier)
        self.assertIsNone(first.event)
        due = evaluate(CONFIG, first.state, NOW + timedelta(minutes=20), 5, tier)
        self.assertEqual(due.event, "recovery")


if __name__ == "__main__":
    unittest.main()

from datetime import datetime, timezone
import unittest

from lpc_lifelines.messages import daily_due, daily_message
from lpc_lifelines.feed import FeedResult


class DailyMessageTests(unittest.TestCase):
    def test_daily_due_after_630_mountain(self):
        now = datetime(2026, 12, 2, 1, 31, tzinfo=timezone.utc)
        config = {"daily_summary_local_time": "18:30"}
        self.assertTrue(daily_due(config, {"last_daily_summary_date": None}, now))
        self.assertFalse(
            daily_due(config, {"last_daily_summary_date": "2026-12-01"}, now)
        )

    def test_daily_message_only_lists_supplied_results(self):
        now = datetime(2026, 12, 2, 1, 31, tzinfo=timezone.utc)
        message = daily_message(
            {"energy": FeedResult("energy", "LPEA: 0 meters out")}, now
        )
        self.assertIn("Energy — LPEA: 0 meters out", message)
        self.assertNotIn("Transportation", message)
        self.assertNotIn("unavailable", message.lower())


if __name__ == "__main__":
    unittest.main()

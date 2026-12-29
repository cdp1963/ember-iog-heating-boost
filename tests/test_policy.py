"""Policy regression tests using synthetic data; no thermostat is contacted."""

import unittest
from dataclasses import replace
from datetime import datetime

from custom_components.ember_iog_boost.policy import Snapshot, schedule_target

BASE = Snapshot(
    True,
    3600,
    True,
    False,
    False,
    "heat",
    "Auto",
    "Auto",
    "boost",
    ("Auto", "boost", "Manual"),
    8,
    8,
    18,
    35,
    True,
    False,
    False,
    False,
)


class PolicyTests(unittest.TestCase):
    def test_eligibility(self):
        cases = [
            ("start", {}, True),
            ("35 minutes", {"remaining": 2100}, True),
            ("under 35", {"remaining": 2099}, False),
            ("continuation", {"owned": True, "remaining": 121}, True),
            ("cutoff", {"owned": True, "remaining": 120}, False),
            ("expired", {"remaining": -1}, False),
            ("unknown", {"remaining": None}, False),
            ("unknown opt in", {"remaining": None, "allow_unknown": True}, True),
            (
                "unknown blocked after cutoff",
                {"remaining": None, "allow_unknown": True, "blocked": True},
                False,
            ),
            ("tariff lost", {"cheap": False, "owned": True}, False),
            ("away", {"away": True}, False),
            ("night", {"paused": True}, False),
            ("disabled", {"enabled": False}, False),
            ("offline", {"hvac": "unavailable"}, False),
            ("missing schedule", {"schedule": None}, False),
            ("invalid target", {"target": 25}, False),
            ("invalid box", {"valid_target": False}, False),
            ("manual preset", {"preset": "Manual"}, False),
            ("unknown preset", {"preset": None}, False),
            ("off", {"hvac": "off"}, False),
        ]
        for name, values, allowed in cases:
            with self.subTest(name=name):
                self.assertEqual(replace(BASE, **values).eligibility() is None, allowed)

    def test_does_not_take_manual_or_existing_boost(self):
        self.assertTrue(BASE.can_start)
        self.assertFalse(replace(BASE, preset="boost").can_start)
        self.assertFalse(replace(BASE, actual_target=16).can_start)
        self.assertFalse(replace(BASE, schedule=19, actual_target=19).can_start)

    def test_resolve_schedule(self):
        a = {
            "schedule": {
                "Monday": {"p1": "06:00", "t1": 19, "p2": "22:00", "t2": 8},
                "Tuesday": {"p1": "07:00", "t1": 20, "p2": "21:00", "t2": 9},
            },
            "min_temp": 5,
            "max_temp": 30,
        }
        self.assertEqual(schedule_target(a, datetime(2026, 12, 29, 6)), 8)
        self.assertEqual(schedule_target(a, datetime(2026, 12, 29, 8)), 20)
        self.assertEqual(schedule_target(a, datetime(2026, 12, 29, 22)), 9)
        a["schedule"]["Tuesday"]["t2"] = "bad"
        self.assertIsNone(schedule_target(a, datetime(2026, 12, 29, 22)))
        self.assertIsNone(schedule_target({}, datetime(2026, 12, 29, 22)))


if __name__ == "__main__":
    unittest.main()

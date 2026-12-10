"""
Tests for the decision rules - no network, no GUI, no clock.

Run them with:   ./weatherornot.py --selftest
or:              python3 -m unittest discover -s tests
"""

from __future__ import annotations

import os
import sys
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.decide import HourSample, Thresholds, decide
from core.scheduler import SuspendWatcher, parse_hhmm

EVENING = datetime(2026, 12, 9, 20, 0)
MORNING = datetime(2026, 12, 10, 6, 0)


def hours(count=10, start=EVENING, **values):
    """Build a run of identical hours, then override individual ones."""
    return [HourSample(time=start + timedelta(hours=i), **values) for i in range(count)]


class DecisionRules(unittest.TestCase):
    def test_clear_night_does_not_trigger(self):
        samples = hours(10, temperature_c=-5.0, precipitation_mm=0.0,
                        snowfall_cm=0.0, weather_code=0)
        result = decide(samples, EVENING, MORNING)
        self.assertFalse(result.trigger)
        self.assertEqual(result.severity, "none")

    def test_cold_but_dry_does_not_trigger(self):
        """The whole point: -20 and clear is not a reason to lose sleep."""
        samples = hours(10, temperature_c=-20.0, precipitation_mm=0.0,
                        snowfall_cm=0.0, weather_code=1)
        self.assertFalse(decide(samples, EVENING, MORNING).trigger)

    def test_rain_above_freezing_does_not_trigger(self):
        samples = hours(10, temperature_c=6.0, precipitation_mm=2.0,
                        snowfall_cm=0.0, weather_code=61)
        self.assertFalse(decide(samples, EVENING, MORNING).trigger)

    def test_light_snow_over_threshold_triggers(self):
        samples = hours(10, temperature_c=-3.0, precipitation_mm=0.3,
                        snowfall_cm=0.0, weather_code=71)
        samples[3].snowfall_cm = 1.2          # just over the 1.0 cm default
        result = decide(samples, EVENING, MORNING)
        self.assertTrue(result.trigger)
        self.assertEqual(result.severity, "light")
        self.assertEqual(result.extra_minutes, 0)

    def test_heavy_snow_adds_extra_minutes(self):
        samples = hours(10, temperature_c=-4.0, precipitation_mm=1.0,
                        snowfall_cm=1.0, weather_code=75)   # 10 cm total
        result = decide(samples, EVENING, MORNING)
        self.assertTrue(result.trigger)
        self.assertEqual(result.severity, "heavy")
        self.assertEqual(result.extra_minutes, 20)

    def test_freezing_rain_triggers_on_its_own(self):
        samples = hours(10, temperature_c=-1.0, precipitation_mm=0.5,
                        snowfall_cm=0.0, weather_code=0)
        samples[5].weather_code = 67          # heavy freezing rain
        result = decide(samples, EVENING, MORNING)
        self.assertTrue(result.trigger)
        self.assertTrue(result.ice_seen)
        self.assertGreaterEqual(result.extra_minutes, 10)

    def test_glaze_catches_unlabelled_freezing_precip(self):
        """Precip at or below freezing, with no snow or ice code at all."""
        samples = hours(10, temperature_c=-0.5, precipitation_mm=0.0,
                        snowfall_cm=0.0, weather_code=51)
        samples[4].precipitation_mm = 0.6
        result = decide(samples, EVENING, MORNING)
        self.assertTrue(result.trigger)

    def test_deepening_snowpack_triggers(self):
        samples = hours(10, temperature_c=-6.0, precipitation_mm=0.0,
                        snowfall_cm=0.0, weather_code=0)
        for index, sample in enumerate(samples):
            sample.snow_depth_cm = 5.0 + index * 0.3   # +2.7 cm over the night
        self.assertTrue(decide(samples, EVENING, MORNING).trigger)

    def test_snow_outside_the_window_is_ignored(self):
        """Snow that fell at lunchtime yesterday is not tonight's problem."""
        early = datetime(2026, 12, 9, 10, 0)
        samples = [HourSample(time=early + timedelta(hours=i), temperature_c=-3.0,
                              snowfall_cm=4.0, weather_code=75) for i in range(5)]
        result = decide(samples, EVENING, MORNING)
        self.assertFalse(result.trigger)
        self.assertEqual(result.hours_considered, 0)

    def test_imperial_threshold_conversion(self):
        quarter_inch = Thresholds.from_imperial(0.25)
        self.assertAlmostEqual(quarter_inch.snow_cm, 0.635, places=3)
        samples = hours(10, temperature_c=-3.0, snowfall_cm=0.0, weather_code=71)
        samples[2].snowfall_cm = 0.7
        self.assertTrue(decide(samples, EVENING, MORNING, quarter_inch).trigger)

    def test_failed_fetch_keeps_normal_alarm_by_default(self):
        result = decide([], EVENING, MORNING, data_ok=False)
        self.assertFalse(result.trigger)
        self.assertFalse(result.data_ok)

    def test_failed_fetch_can_wake_early_if_asked(self):
        cautious = Thresholds(wake_early_on_data_failure=True)
        result = decide([], EVENING, MORNING, cautious, data_ok=False)
        self.assertTrue(result.trigger)

    def test_decision_explains_itself(self):
        samples = hours(10, temperature_c=-4.0, snowfall_cm=0.8, weather_code=75)
        result = decide(samples, EVENING, MORNING)
        self.assertTrue(result.reasons)
        self.assertIn("snow", result.headline.lower())
        self.assertIn("total_snow_inches", result.as_dict())


class ClockHelpers(unittest.TestCase):
    def test_parse_hhmm(self):
        self.assertEqual(parse_hhmm("06:30").hour, 6)
        self.assertEqual(parse_hhmm("23:59").minute, 59)
        self.assertEqual(parse_hhmm("nonsense").hour, 6)   # falls back safely
        self.assertEqual(parse_hhmm("").hour, 6)
        self.assertEqual(parse_hhmm("99:99").hour, 3)      # wraps, never raises

    def test_suspend_watcher_reports_the_gap(self):
        watcher = SuspendWatcher(expected_interval=1.0, tolerance=10.0)
        start = datetime(2026, 12, 10, 1, 0)
        self.assertIsNone(watcher.tick(start))
        self.assertIsNone(watcher.tick(start + timedelta(seconds=1)))
        gap = watcher.tick(start + timedelta(hours=4))
        self.assertIsNotNone(gap)
        self.assertGreater(gap.total_seconds(), 3600)

    def test_suspend_watcher_ignores_normal_ticks(self):
        watcher = SuspendWatcher(expected_interval=0.1, tolerance=10.0)
        start = datetime(2026, 12, 10, 1, 0)
        watcher.tick(start)
        for step in range(1, 20):
            self.assertIsNone(
                watcher.tick(start + timedelta(seconds=step * 0.1)))


def suite() -> unittest.TestSuite:
    loader = unittest.TestLoader()
    return unittest.TestSuite([
        loader.loadTestsFromTestCase(DecisionRules),
        loader.loadTestsFromTestCase(ClockHelpers),
    ])


def run() -> int:
    result = unittest.TextTestRunner(verbosity=2).run(suite())
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(run())

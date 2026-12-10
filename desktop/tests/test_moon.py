"""
Tests for the moon phase.

The anchor cases are the published times for December 2026 - new moon on
the 9th at 00:51 UTC, first quarter on the 17th at 05:42, full on the 24th
at 01:28, last quarter on the 30th at 18:59. At those moments the
illuminated fraction has to be 0%, 50%, 100% and 50%, and the phase has to
be *named* correctly, which is the part a simple mean-lunation model gets
wrong by up to a day.
"""

from __future__ import annotations

import math
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import moon

UTC = timezone.utc

# (label, moment, expected illuminated fraction, expected name)
PUBLISHED = (
    ("last quarter Dec 1",  datetime(2026, 12, 1, 6, 8, tzinfo=UTC),
     0.50, moon.LAST_QUARTER),
    ("new moon Dec 9",      datetime(2026, 12, 9, 0, 51, tzinfo=UTC),
     0.00, moon.NEW),
    ("first quarter Dec 17", datetime(2026, 12, 17, 5, 42, tzinfo=UTC),
     0.50, moon.FIRST_QUARTER),
    ("full moon Dec 24",    datetime(2026, 12, 24, 1, 28, tzinfo=UTC),
     1.00, moon.FULL),
    ("last quarter Dec 30", datetime(2026, 12, 30, 18, 59, tzinfo=UTC),
     0.50, moon.LAST_QUARTER),
)


class AgainstPublishedTimes(unittest.TestCase):
    def test_illumination_matches(self):
        for label, when, expected, _name in PUBLISHED:
            with self.subTest(label):
                self.assertAlmostEqual(moon.illumination(when), expected,
                                       delta=0.02)

    def test_names_match(self):
        for label, when, _lit, expected in PUBLISHED:
            with self.subTest(label):
                self.assertEqual(moon.name(when), expected)

    def test_waxing_and_waning_are_the_right_way_round(self):
        new_moon = datetime(2026, 12, 9, 0, 51, tzinfo=UTC)
        full_moon = datetime(2026, 12, 24, 1, 28, tzinfo=UTC)
        self.assertTrue(moon.is_waxing(new_moon + timedelta(days=3)))
        self.assertTrue(moon.is_waxing(full_moon - timedelta(days=3)))
        self.assertFalse(moon.is_waxing(full_moon + timedelta(days=3)))
        self.assertFalse(moon.is_waxing(new_moon - timedelta(days=3)))


class Consistency(unittest.TestCase):
    def test_illumination_stays_in_range(self):
        when = datetime(2026, 1, 1, tzinfo=UTC)
        for _ in range(400):
            lit = moon.illumination(when)
            self.assertGreaterEqual(lit, 0.0)
            self.assertLessEqual(lit, 1.0)
            when += timedelta(hours=19)

    def test_it_grows_from_new_to_full(self):
        when = datetime(2026, 12, 9, 0, 51, tzinfo=UTC)
        readings = [moon.illumination(when + timedelta(days=day))
                    for day in range(0, 15)]
        for earlier, later in zip(readings, readings[1:]):
            self.assertGreater(later, earlier - 0.01)
        self.assertLess(readings[0], 0.02)
        self.assertGreater(readings[-1], 0.97)

    def test_it_shrinks_from_full_to_new(self):
        when = datetime(2026, 12, 24, 1, 28, tzinfo=UTC)
        readings = [moon.illumination(when + timedelta(days=day))
                    for day in range(0, 14)]
        for earlier, later in zip(readings, readings[1:]):
            self.assertLess(later, earlier + 0.01)

    def test_a_cycle_is_about_a_synodic_month(self):
        """Walk a year of new moons and check the spacing."""
        found = []
        when = datetime(2026, 1, 1, tzinfo=UTC)
        previous = moon.illumination(when)
        for _ in range(int(365 * 24 / 2)):
            when += timedelta(hours=2)
            current = moon.illumination(when)
            if previous < 0.002 and current >= previous:
                if not found or (when - found[-1]) > timedelta(days=20):
                    found.append(when)
            previous = current
        self.assertGreaterEqual(len(found), 11)
        gaps = [(b - a).total_seconds() / 86400.0
                for a, b in zip(found, found[1:])]
        average = sum(gaps) / len(gaps)
        self.assertAlmostEqual(average, moon.SYNODIC_MONTH, delta=0.2)

    def test_naive_datetimes_are_treated_as_utc(self):
        aware = datetime(2026, 12, 24, 1, 28, tzinfo=UTC)
        naive = datetime(2026, 12, 24, 1, 28)
        self.assertAlmostEqual(moon.illumination(aware),
                               moon.illumination(naive), places=6)

    def test_local_time_is_converted(self):
        mountain = timezone(timedelta(hours=-7))
        local = datetime(2026, 12, 23, 18, 28, tzinfo=mountain)
        self.assertEqual(moon.name(local), moon.FULL)

    def test_no_argument_means_now(self):
        self.assertIsInstance(moon.illumination(), float)
        self.assertIn(moon.name(), (
            moon.NEW, moon.WAXING_CRESCENT, moon.FIRST_QUARTER,
            moon.WAXING_GIBBOUS, moon.FULL, moon.WANING_GIBBOUS,
            moon.LAST_QUARTER, moon.WANING_CRESCENT))

    def test_julian_day_landmarks(self):
        self.assertAlmostEqual(
            moon.julian_day(datetime(2000, 1, 1, 12, 0, tzinfo=UTC)),
            2451545.0, places=5)
        self.assertAlmostEqual(
            moon.julian_day(datetime(1987, 1, 27, 0, 0, tzinfo=UTC)),
            2446822.5, places=5)


class Shape(unittest.TestCase):
    def points(self, lit, waxing, radius=10.0):
        flat = moon.outline(0.0, 0.0, radius, lit, waxing)
        if flat is None:
            return None
        return [(flat[i], flat[i + 1]) for i in range(0, len(flat), 2)]

    def test_nothing_is_drawn_at_new_moon(self):
        self.assertIsNone(moon.outline(0, 0, 10, 0.0, True))
        self.assertIsNone(moon.outline(0, 0, 10, 0.01, False))

    def test_waxing_is_lit_on_the_right(self):
        points = self.points(0.25, waxing=True)
        self.assertGreater(max(x for x, _y in points), 9.0)
        self.assertLessEqual(min(x for x, _y in points), 0.01)

    def test_waning_is_lit_on_the_left(self):
        points = self.points(0.25, waxing=False)
        self.assertLess(min(x for x, _y in points), -9.0)
        self.assertGreaterEqual(max(x for x, _y in points), -0.01)

    def test_a_quarter_is_a_half_disc(self):
        points = self.points(0.5, waxing=True)
        xs = [x for x, _y in points]
        self.assertAlmostEqual(min(xs), 0.0, delta=0.01)
        self.assertAlmostEqual(max(xs), 10.0, delta=0.01)

    def test_gibbous_crosses_the_middle(self):
        points = self.points(0.75, waxing=True)
        self.assertLess(min(x for x, _y in points), -4.0)

    def test_full_covers_the_whole_disc(self):
        points = self.points(1.0, waxing=True)
        xs = [x for x, _y in points]
        self.assertAlmostEqual(min(xs), -10.0, delta=0.01)
        self.assertAlmostEqual(max(xs), 10.0, delta=0.01)

    def test_every_point_stays_inside_the_disc(self):
        for lit in (0.05, 0.2, 0.5, 0.8, 0.99):
            for waxing in (True, False):
                for x, y in self.points(lit, waxing):
                    self.assertLessEqual(math.hypot(x, y), 10.001)

    def test_lit_area_grows_with_illumination(self):
        def area(points):
            total = 0.0
            for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
                total += x1 * y2 - x2 * y1
            return abs(total) / 2.0

        areas = [area(self.points(lit, True))
                 for lit in (0.1, 0.3, 0.5, 0.7, 0.9)]
        for smaller, bigger in zip(areas, areas[1:]):
            self.assertGreater(bigger, smaller)

    def test_it_is_centred_where_asked(self):
        flat = moon.outline(50.0, 30.0, 8.0, 0.6, True)
        xs = [flat[i] for i in range(0, len(flat), 2)]
        ys = [flat[i] for i in range(1, len(flat), 2)]
        self.assertAlmostEqual((min(ys) + max(ys)) / 2.0, 30.0, delta=0.01)
        self.assertLessEqual(max(xs), 58.001)


def suite():
    loader = unittest.TestLoader()
    return unittest.TestSuite([
        loader.loadTestsFromTestCase(AgainstPublishedTimes),
        loader.loadTestsFromTestCase(Consistency),
        loader.loadTestsFromTestCase(Shape),
    ])


if __name__ == "__main__":
    unittest.TextTestRunner(verbosity=2).run(suite())

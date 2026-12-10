"""Tests for the countdown timer and stopwatch, against a fake clock."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.timers import (FINISHED, IDLE, PAUSED, RUNNING, Countdown, Stopwatch,
                         format_duration)


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class Formatting(unittest.TestCase):
    def test_minutes_and_seconds(self):
        self.assertEqual(format_duration(0), "0:00")
        self.assertEqual(format_duration(59), "0:59")
        self.assertEqual(format_duration(300), "5:00")
        self.assertEqual(format_duration(3725), "1:02:05")

    def test_tenths(self):
        self.assertEqual(format_duration(65.37, True), "1:05.3")
        self.assertEqual(format_duration(3600.0, True), "1:00:00.0")

    def test_negatives_clamp_to_zero(self):
        self.assertEqual(format_duration(-10), "0:00")


class CountdownBehaviour(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.timer = Countdown(60, clock=self.clock)

    def test_counts_down(self):
        self.timer.start()
        self.clock.advance(25)
        self.assertAlmostEqual(self.timer.remaining(), 35.0, places=3)
        self.assertEqual(self.timer.text(), "0:35")

    def test_pause_holds_the_remainder(self):
        self.timer.start()
        self.clock.advance(25)
        self.timer.pause()
        self.clock.advance(1000)
        self.assertAlmostEqual(self.timer.remaining(), 35.0, places=3)
        self.assertEqual(self.timer.state, PAUSED)

    def test_resume_carries_on(self):
        self.timer.start()
        self.clock.advance(25)
        self.timer.pause()
        self.clock.advance(500)
        self.timer.resume()
        self.clock.advance(10)
        self.assertAlmostEqual(self.timer.remaining(), 25.0, places=3)

    def test_tick_fires_exactly_once(self):
        self.timer.start()
        self.clock.advance(61)
        self.assertTrue(self.timer.tick())
        self.assertFalse(self.timer.tick())
        self.assertFalse(self.timer.tick())
        self.assertEqual(self.timer.state, FINISHED)

    def test_never_goes_negative(self):
        self.timer.start()
        self.clock.advance(5000)
        self.assertEqual(self.timer.remaining(), 0.0)

    def test_add_while_running(self):
        self.timer.start()
        self.clock.advance(30)
        self.timer.add(60)
        self.assertAlmostEqual(self.timer.remaining(), 90.0, places=3)
        self.assertEqual(self.timer.state, RUNNING)

    def test_add_while_idle_changes_the_duration(self):
        self.timer.add(60)
        self.assertEqual(self.timer.duration, 120.0)
        self.assertEqual(self.timer.state, IDLE)

    def test_add_on_a_finished_timer_starts_a_fresh_one(self):
        """Timer went off, eggs need another minute."""
        self.timer.start()
        self.clock.advance(61)
        self.timer.tick()
        self.timer.add(30)
        self.assertEqual(self.timer.state, RUNNING)
        self.assertAlmostEqual(self.timer.remaining(), 30.0, places=3)
        self.assertEqual(self.timer.duration, 30.0)
        self.assertAlmostEqual(self.timer.progress(), 0.0, places=3)

    def test_reset_returns_to_the_full_duration(self):
        self.timer.start()
        self.clock.advance(30)
        self.timer.reset()
        self.assertEqual(self.timer.state, IDLE)
        self.assertEqual(self.timer.remaining(), 60.0)

    def test_restart_after_finishing_runs_the_whole_duration(self):
        self.timer.start()
        self.clock.advance(61)
        self.timer.tick()
        self.timer.start()
        self.assertAlmostEqual(self.timer.remaining(), 60.0, places=3)

    def test_progress_runs_zero_to_one(self):
        self.timer.start()
        self.assertAlmostEqual(self.timer.progress(), 0.0, places=3)
        self.clock.advance(30)
        self.assertAlmostEqual(self.timer.progress(), 0.5, places=3)
        self.clock.advance(60)
        self.assertAlmostEqual(self.timer.progress(), 1.0, places=3)

    def test_zero_duration_will_not_start(self):
        timer = Countdown(0, clock=self.clock)
        timer.start()
        self.assertEqual(timer.state, IDLE)
        self.assertEqual(timer.progress(), 0.0)

    def test_toggle_cycles_properly(self):
        self.timer.toggle()
        self.assertEqual(self.timer.state, RUNNING)
        self.timer.toggle()
        self.assertEqual(self.timer.state, PAUSED)
        self.timer.toggle()
        self.assertEqual(self.timer.state, RUNNING)


class StopwatchBehaviour(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.watch = Stopwatch(clock=self.clock)

    def test_counts_up(self):
        self.watch.start()
        self.clock.advance(12.5)
        self.assertAlmostEqual(self.watch.elapsed(), 12.5, places=3)
        self.assertEqual(self.watch.text(), "0:12.5")

    def test_stop_and_restart_accumulates(self):
        self.watch.start()
        self.clock.advance(10)
        self.watch.stop()
        self.clock.advance(100)
        self.assertAlmostEqual(self.watch.elapsed(), 10.0, places=3)
        self.watch.start()
        self.clock.advance(5)
        self.assertAlmostEqual(self.watch.elapsed(), 15.0, places=3)

    def test_laps_measure_each_split(self):
        self.watch.start()
        self.clock.advance(5.0)
        self.assertAlmostEqual(self.watch.lap(), 5.0, places=3)
        self.clock.advance(7.0)
        self.assertAlmostEqual(self.watch.lap(), 7.0, places=3)
        self.assertEqual(len(self.watch.laps), 2)

    def test_lap_rows_are_newest_first_and_cumulative(self):
        self.watch.start()
        self.clock.advance(5.0)
        self.watch.lap()
        self.clock.advance(7.0)
        self.watch.lap()
        rows = self.watch.lap_rows()
        self.assertEqual(rows[0][0], 2)
        self.assertAlmostEqual(rows[0][2], 12.0, places=3)
        self.assertAlmostEqual(rows[1][2], 5.0, places=3)

    def test_best_and_worst(self):
        self.watch.start()
        for step in (5.0, 9.0, 6.0):
            self.clock.advance(step)
            self.watch.lap()
        self.assertEqual(self.watch.best_and_worst(), (1, 2))

    def test_best_and_worst_needs_two_laps(self):
        self.watch.start()
        self.clock.advance(4.0)
        self.watch.lap()
        self.assertEqual(self.watch.best_and_worst(), (None, None))

    def test_lap_does_nothing_while_stopped(self):
        self.assertIsNone(self.watch.lap())
        self.watch.start()
        self.clock.advance(3)
        self.watch.stop()
        self.assertIsNone(self.watch.lap())

    def test_reset_clears_everything(self):
        self.watch.start()
        self.clock.advance(10)
        self.watch.lap()
        self.watch.reset()
        self.assertEqual(self.watch.elapsed(), 0.0)
        self.assertEqual(self.watch.laps, [])
        self.assertEqual(self.watch.state, IDLE)

    def test_lap_cap_is_respected(self):
        self.watch.start()
        for _ in range(Stopwatch.MAX_LAPS + 20):
            self.clock.advance(0.5)
            self.watch.lap()
        self.assertEqual(len(self.watch.laps), Stopwatch.MAX_LAPS)


def suite():
    loader = unittest.TestLoader()
    return unittest.TestSuite([
        loader.loadTestsFromTestCase(Formatting),
        loader.loadTestsFromTestCase(CountdownBehaviour),
        loader.loadTestsFromTestCase(StopwatchBehaviour),
    ])


if __name__ == "__main__":
    unittest.TextTestRunner(verbosity=2).run(suite())

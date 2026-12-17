"""Tests for the alarm engine: windows, decisions, ringing, snoozing."""

from __future__ import annotations

import os
import sys
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import config
from core.alarms import Alarm, AlarmList, WEEKDAYS
from core.decide import Decision
from core.engine import Engine, fetch_span

THURSDAY_2AM = datetime(2026, 12, 10, 2, 0)


def build(alarms=None, **overrides):
    settings = config.Settings()
    for key, value in overrides.items():
        setattr(settings, key, value)
    if alarms is not None:
        settings.alarms = AlarmList(alarms).to_list()
    return Engine(settings)


def snow(extra=0, trigger=True, ok=True):
    return Decision(trigger=trigger, severity="heavy" if trigger else "none",
                    reasons=["test"], extra_minutes=extra, data_ok=ok,
                    headline="test")


class Windows(unittest.TestCase):
    def test_window_runs_from_the_evening_before(self):
        engine = build([Alarm(hour=6, minute=30, days=list(WEEKDAYS),
                              snow_aware=True, early_offset_minutes=30)])
        start, end = engine.forecast_window(THURSDAY_2AM)
        self.assertEqual(start, datetime(2026, 12, 9, 20, 0))
        self.assertEqual(end, datetime(2026, 12, 10, 5, 40))  # 30 lead + 20 bonus

    def test_window_uses_the_earliest_snow_aware_alarm(self):
        engine = build([
            Alarm(id="a", hour=7, minute=0, days=list(WEEKDAYS),
                  snow_aware=True, early_offset_minutes=30),
            Alarm(id="b", hour=6, minute=0, days=list(WEEKDAYS),
                  snow_aware=True, early_offset_minutes=30),
        ])
        self.assertEqual(engine.forecast_window(THURSDAY_2AM)[1],
                         datetime(2026, 12, 10, 5, 10))

    def test_no_window_without_a_snow_aware_alarm(self):
        engine = build([Alarm(hour=6, minute=30, days=list(WEEKDAYS),
                              snow_aware=False)])
        self.assertIsNone(engine.forecast_window(THURSDAY_2AM))
        self.assertIsNone(engine.first_check_at(THURSDAY_2AM))

    def test_a_far_off_alarm_does_not_get_a_30_hour_window(self):
        """A Monday-only alarm looked at on Thursday still gets a sane window."""
        engine = build([Alarm(hour=6, minute=0, days=[0], snow_aware=True)])
        start, end = engine.forecast_window(THURSDAY_2AM)
        self.assertLessEqual(end - start, timedelta(hours=26))

    def test_check_lead_sets_the_first_check(self):
        engine = build([Alarm(hour=6, minute=30, days=list(WEEKDAYS),
                              snow_aware=True, early_offset_minutes=30)],
                       check_lead_minutes=90)
        self.assertEqual(engine.first_check_at(THURSDAY_2AM),
                         datetime(2026, 12, 10, 4, 10))

    def test_bonus_is_dropped_when_scaling_is_off(self):
        engine = build([Alarm(hour=6, minute=30, days=list(WEEKDAYS),
                              snow_aware=True, early_offset_minutes=30)],
                       scale_with_severity=False)
        self.assertEqual(engine.forecast_window(THURSDAY_2AM)[1],
                         datetime(2026, 12, 10, 6, 0))


class Checking(unittest.TestCase):
    def setUp(self):
        self.engine = build([Alarm(hour=6, minute=30, days=list(WEEKDAYS),
                                   snow_aware=True, early_offset_minutes=30)])

    def test_not_before_the_lead_time(self):
        self.assertFalse(self.engine.should_check(THURSDAY_2AM))

    def test_yes_once_the_lead_time_arrives(self):
        self.assertTrue(self.engine.should_check(datetime(2026, 12, 10, 4, 0)))

    def test_not_while_a_check_is_in_flight(self):
        self.engine.note_check_started(datetime(2026, 12, 10, 4, 0))
        self.assertFalse(self.engine.should_check(datetime(2026, 12, 10, 4, 1)))

    def test_rechecks_after_the_interval(self):
        at_four = datetime(2026, 12, 10, 4, 0)
        window = self.engine.forecast_window(at_four)
        self.engine.note_check_started(at_four)
        self.engine.note_decision(snow(), window)
        self.assertFalse(self.engine.should_check(at_four + timedelta(minutes=5)))
        self.assertTrue(self.engine.should_check(at_four + timedelta(minutes=25)))

    def test_no_checks_after_the_window_closes(self):
        self.assertFalse(self.engine.should_check(datetime(2026, 12, 10, 6, 0)))

    def test_changing_settings_forces_a_fresh_check(self):
        at_four = datetime(2026, 12, 10, 4, 0)
        window = self.engine.forecast_window(at_four)
        self.engine.note_check_started(at_four)
        self.engine.note_decision(snow(), window)
        self.engine.invalidate()
        self.assertTrue(self.engine.should_check(at_four + timedelta(minutes=1)))


class Targets(unittest.TestCase):
    def setUp(self):
        self.engine = build([
            Alarm(id="work", label="Work", hour=6, minute=30,
                  days=list(WEEKDAYS), snow_aware=True, early_offset_minutes=30),
            Alarm(id="gym", label="Gym", hour=5, minute=0, days=list(WEEKDAYS),
                  snow_aware=False),
        ])
        self.window = self.engine.forecast_window(THURSDAY_2AM)

    def test_no_decision_means_normal_times(self):
        times = {t.alarm.id: t.target_at for t in self.engine.targets(THURSDAY_2AM)}
        self.assertEqual(times["work"], datetime(2026, 12, 10, 6, 30))
        self.assertFalse(any(t.early for t in self.engine.targets(THURSDAY_2AM)))

    def test_snow_pulls_the_snow_aware_alarm_earlier(self):
        self.engine.note_decision(snow(extra=20), self.window)
        work = [t for t in self.engine.targets(THURSDAY_2AM) if t.alarm.id == "work"][0]
        self.assertEqual(work.target_at, datetime(2026, 12, 10, 5, 40))
        self.assertTrue(work.early)
        self.assertEqual(work.minutes_earlier, 50)

    def test_a_fixed_alarm_is_never_moved(self):
        self.engine.note_decision(snow(extra=20), self.window)
        gym = [t for t in self.engine.targets(THURSDAY_2AM) if t.alarm.id == "gym"][0]
        self.assertEqual(gym.target_at, datetime(2026, 12, 10, 5, 0))
        self.assertFalse(gym.early)

    def test_a_clear_forecast_leaves_times_alone(self):
        self.engine.note_decision(snow(trigger=False), self.window)
        work = [t for t in self.engine.targets(THURSDAY_2AM) if t.alarm.id == "work"][0]
        self.assertEqual(work.target_at, datetime(2026, 12, 10, 6, 30))

    def test_a_stale_decision_is_not_applied_to_a_later_day(self):
        self.engine.note_decision(snow(extra=20), self.window)
        next_week = THURSDAY_2AM + timedelta(days=4)
        work = [t for t in self.engine.targets(next_week) if t.alarm.id == "work"][0]
        self.assertFalse(work.early)

    def test_soonest_is_the_first_to_ring(self):
        self.assertEqual(self.engine.soonest(THURSDAY_2AM).alarm.id, "gym")
        self.engine.note_decision(snow(extra=20), self.window)
        # Work now rings at 5:40, still after the 5:00 gym alarm.
        self.assertEqual(self.engine.soonest(THURSDAY_2AM).alarm.id, "gym")


class Ringing(unittest.TestCase):
    def setUp(self):
        self.engine = build([
            Alarm(id="work", label="Work", hour=6, minute=30,
                  days=list(WEEKDAYS), snow_aware=True,
                  early_offset_minutes=30, snooze_minutes=9),
        ], scale_with_severity=False)
        self.window = self.engine.forecast_window(THURSDAY_2AM)
        self.engine.note_decision(snow(), self.window)

    def test_rings_at_the_early_time(self):
        due = self.engine.due(datetime(2026, 12, 10, 6, 0))
        self.assertEqual([t.alarm.id for t in due], ["work"])

    def test_does_not_ring_before_its_time(self):
        self.assertEqual(self.engine.due(datetime(2026, 12, 10, 5, 59)), [])

    def test_will_not_ring_twice(self):
        at_six = datetime(2026, 12, 10, 6, 0)
        self.engine.mark_fired(self.engine.due(at_six)[0])
        self.assertEqual(self.engine.due(at_six), [])

    def test_a_long_sleep_past_the_grace_period_is_not_rung(self):
        """Better the normal alarm than one shouting an hour late."""
        self.assertEqual(self.engine.due(datetime(2026, 12, 10, 6, 50)), [])

    def test_within_the_grace_period_it_still_rings(self):
        due = self.engine.due(datetime(2026, 12, 10, 6, 20))
        self.assertEqual([t.alarm.id for t in due], ["work"])

    def test_a_plain_alarm_rings_at_its_time(self):
        """The plainest case there is, and for a long time it never worked.

        next_occurrence only ever returns a moment in the future, so a
        plain alarm's target_at was always ahead of now and due() was
        empty at every instant. The Ringing tests all set up a snow
        decision first, which moves target_at earlier and hides it.
        """
        engine = build([
            Alarm(id="plain", label="Plain", hour=6, minute=30,
                  days=list(WEEKDAYS), snow_aware=False),
        ])
        at = datetime(2026, 12, 10, 6, 30)
        self.assertEqual([t.alarm.id for t in engine.due(at)], ["plain"])
        self.assertEqual(engine.due(at - timedelta(seconds=1)), [])

    def test_a_plain_alarm_is_still_due_a_few_minutes_late(self):
        engine = build([
            Alarm(id="plain", hour=6, minute=30, days=list(WEEKDAYS),
                  snow_aware=False),
        ])
        at = datetime(2026, 12, 10, 6, 30)
        for minutes in (1, 5, 20, 44):
            self.assertEqual(
                [t.alarm.id for t in engine.due(at + timedelta(minutes=minutes))],
                ["plain"], "should still be due %d min late" % minutes)
        self.assertEqual(engine.due(at + timedelta(minutes=46)), [])

    def test_a_plain_alarm_only_rings_once(self):
        engine = build([
            Alarm(id="plain", hour=6, minute=30, days=list(WEEKDAYS),
                  snow_aware=False),
        ])
        at = datetime(2026, 12, 10, 6, 30)
        engine.mark_fired(engine.due(at)[0])
        self.assertEqual(engine.due(at), [])
        self.assertEqual(engine.due(at + timedelta(minutes=10)), [])

    def test_a_snow_aware_alarm_on_a_clear_night_still_rings(self):
        """No decision, or a clear one, means target_at == normal_at."""
        engine = build([
            Alarm(id="work", hour=6, minute=30, days=list(WEEKDAYS),
                  snow_aware=True, early_offset_minutes=30),
        ])
        at = datetime(2026, 12, 10, 6, 30)
        self.assertEqual([t.alarm.id for t in engine.due(at)], ["work"])
        self.assertEqual(engine.due(datetime(2026, 12, 10, 6, 0)), [])

    def test_looking_back_does_not_ring_tomorrow_early(self):
        """The look-back must not pull the next day's alarm into view."""
        engine = build([
            Alarm(id="plain", hour=6, minute=30, days=list(WEEKDAYS),
                  snow_aware=False),
        ])
        # Late on Thursday: tomorrow's 6:30 is the next occurrence, and
        # nothing should be due.
        self.assertEqual(engine.due(datetime(2026, 12, 10, 23, 50)), [])
        self.assertEqual(engine.due(datetime(2026, 12, 11, 0, 10)), [])

    def test_snooze_comes_back(self):
        at_six = datetime(2026, 12, 10, 6, 0)
        until = self.engine.snooze("work", 9, at_six)
        self.assertEqual(until, datetime(2026, 12, 10, 6, 9))
        self.assertEqual(self.engine.snoozed_due(at_six), [])
        self.assertEqual(self.engine.snoozed_due(datetime(2026, 12, 10, 6, 10)),
                         ["work"])

    def test_clearing_a_snooze(self):
        self.engine.snooze("work", 9, THURSDAY_2AM)
        self.engine.clear_snooze("work")
        self.assertIsNone(self.engine.snooze_until("work"))

    def test_old_firings_are_forgotten(self):
        at_six = datetime(2026, 12, 10, 6, 0)
        self.engine.mark_fired(self.engine.due(at_six)[0])
        self.engine.forget_old_firings(at_six + timedelta(days=5))
        self.assertEqual(self.engine._fired, {})


class FetchSpan(unittest.TestCase):
    """How much forecast to ask for.

    A fixed 18-back-18-forward is fine at 4am and wrong at 9am, when the
    window for tomorrow's alarm ends past the end of the data. CI caught
    this as a test that passed overnight and failed after breakfast.
    """

    WINDOW = (datetime(2026, 12, 11, 20, 0), datetime(2026, 12, 12, 5, 40))

    def test_the_request_always_reaches_the_window_end(self):
        for hour in range(0, 24):
            now = datetime(2026, 12, 11, hour, 11)
            window = self.WINDOW
            if window[1] <= now:
                continue
            _past, ahead = fetch_span(window, now)
            reach = now + timedelta(hours=ahead)
            with self.subTest(hour=hour):
                self.assertGreaterEqual(reach, window[1])

    def test_the_request_always_reaches_the_window_start(self):
        for hour in range(0, 24):
            now = datetime(2026, 12, 12, hour, 11)
            past, _ahead = fetch_span(self.WINDOW, now)
            with self.subTest(hour=hour):
                self.assertLessEqual(now - timedelta(hours=past),
                                     self.WINDOW[0])

    def test_it_stays_inside_what_a_provider_will_serve(self):
        far = (datetime(2026, 1, 1, 20, 0), datetime(2027, 1, 1, 5, 40))
        past, ahead = fetch_span(far, datetime(2026, 6, 1, 12, 0))
        self.assertLessEqual(past, 48)
        self.assertLessEqual(ahead, 48)

    def test_it_never_asks_for_a_useless_sliver(self):
        tight = (datetime(2026, 12, 11, 20, 0), datetime(2026, 12, 11, 20, 30))
        past, ahead = fetch_span(tight, datetime(2026, 12, 11, 20, 10))
        self.assertGreaterEqual(past, 6)
        self.assertGreaterEqual(ahead, 6)


class StatusLine(unittest.TestCase):
    def setUp(self):
        self.engine = build([Alarm(id="work", label="Work", hour=6, minute=30,
                                   days=list(WEEKDAYS), snow_aware=True,
                                   early_offset_minutes=30)],
                            scale_with_severity=False)
        self.window = self.engine.forecast_window(THURSDAY_2AM)

    def test_before_a_check(self):
        self.assertIn("Forecast check at", self.engine.status_line(THURSDAY_2AM))

    def test_snow_day(self):
        self.engine.note_decision(snow(), self.window)
        line = self.engine.status_line(THURSDAY_2AM)
        self.assertIn("Snow day", line)
        self.assertIn("30 min early", line)

    def test_clear(self):
        self.engine.note_decision(snow(trigger=False), self.window)
        self.assertIn("Clear overnight", self.engine.status_line(THURSDAY_2AM))

    def test_unavailable(self):
        self.engine.note_decision(snow(trigger=False, ok=False), self.window)
        self.assertIn("unavailable", self.engine.status_line(THURSDAY_2AM))

    def test_no_alarms(self):
        engine = build([])
        self.assertEqual(engine.status_line(THURSDAY_2AM), "No alarms set")

    def test_snow_checks_all_off(self):
        engine = build([Alarm(hour=6, minute=0, days=list(WEEKDAYS),
                              snow_aware=False)])
        self.assertIn("Snow checks off", engine.status_line(THURSDAY_2AM))


def suite():
    loader = unittest.TestLoader()
    return unittest.TestSuite([
        loader.loadTestsFromTestCase(Windows),
        loader.loadTestsFromTestCase(Checking),
        loader.loadTestsFromTestCase(Targets),
        loader.loadTestsFromTestCase(Ringing),
        loader.loadTestsFromTestCase(FetchSpan),
        loader.loadTestsFromTestCase(StatusLine),
    ])


if __name__ == "__main__":
    unittest.TextTestRunner(verbosity=2).run(suite())

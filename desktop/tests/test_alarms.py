"""Tests for the alarm model: repeats, calendar dates, one-shots."""

from __future__ import annotations

import os
import sys
import unittest
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.alarms import (DEFAULT_SNOOZE, SNOOZE_CHOICES, Alarm, AlarmList,
                         WEEKDAYS, WEEKEND, nearest_snooze)

THURSDAY_3AM = datetime(2026, 12, 10, 3, 0)


class Scheduling(unittest.TestCase):
    def test_weekday_repeat_finds_today(self):
        alarm = Alarm(hour=6, minute=30, days=list(WEEKDAYS))
        self.assertEqual(alarm.next_occurrence(THURSDAY_3AM),
                         datetime(2026, 12, 10, 6, 30))

    def test_weekday_repeat_rolls_past_a_time_gone_by(self):
        alarm = Alarm(hour=2, minute=0, days=list(WEEKDAYS))
        self.assertEqual(alarm.next_occurrence(THURSDAY_3AM),
                         datetime(2026, 12, 11, 2, 0))

    def test_weekend_alarm_skips_to_saturday(self):
        alarm = Alarm(hour=9, minute=0, days=list(WEEKEND))
        self.assertEqual(alarm.next_occurrence(THURSDAY_3AM).weekday(), 5)

    def test_calendar_date_alone(self):
        alarm = Alarm(hour=4, minute=15, days=[], dates=["2026-12-24"])
        self.assertEqual(alarm.next_occurrence(THURSDAY_3AM),
                         datetime(2026, 12, 24, 4, 15))

    def test_repeat_and_date_take_whichever_is_sooner(self):
        alarm = Alarm(hour=5, minute=0, days=[0], dates=["2026-12-11"])
        # Next Monday is the 14th; the dated Friday the 11th wins.
        self.assertEqual(alarm.next_occurrence(THURSDAY_3AM),
                         datetime(2026, 12, 11, 5, 0))

    def test_one_shot_with_no_repeat_or_date(self):
        alarm = Alarm(hour=7, minute=0, days=[], dates=[])
        self.assertTrue(alarm.is_one_shot)
        self.assertEqual(alarm.next_occurrence(THURSDAY_3AM),
                         datetime(2026, 12, 10, 7, 0))

    def test_one_shot_already_past_goes_to_tomorrow(self):
        alarm = Alarm(hour=1, minute=0, days=[], dates=[])
        self.assertEqual(alarm.next_occurrence(THURSDAY_3AM),
                         datetime(2026, 12, 11, 1, 0))

    def test_disabled_alarm_never_rings(self):
        alarm = Alarm(hour=6, minute=0, days=list(WEEKDAYS), enabled=False)
        self.assertIsNone(alarm.next_occurrence(THURSDAY_3AM))

    def test_past_dates_are_ignored_and_retired(self):
        alarm = Alarm(hour=6, minute=0, days=[],
                      dates=["2026-12-01", "2026-12-25"])
        self.assertEqual(alarm.next_occurrence(THURSDAY_3AM),
                         datetime(2026, 12, 25, 6, 0))
        self.assertTrue(alarm.retire_past_dates(THURSDAY_3AM))
        self.assertEqual(alarm.dates, ["2026-12-25"])

    def test_earliest_possible_applies_the_snow_lead(self):
        alarm = Alarm(hour=6, minute=30, days=list(WEEKDAYS),
                      snow_aware=True, early_offset_minutes=45)
        self.assertEqual(alarm.earliest_possible(THURSDAY_3AM),
                         datetime(2026, 12, 10, 5, 45))

    def test_earliest_possible_ignores_lead_when_not_snow_aware(self):
        alarm = Alarm(hour=6, minute=30, days=list(WEEKDAYS),
                      snow_aware=False, early_offset_minutes=45)
        self.assertEqual(alarm.earliest_possible(THURSDAY_3AM),
                         datetime(2026, 12, 10, 6, 30))


class Formatting(unittest.TestCase):
    def test_twelve_and_twenty_four_hour(self):
        alarm = Alarm(hour=17, minute=5)
        self.assertEqual(alarm.time_text(), "5:05")
        self.assertEqual(alarm.time_text(True), "17:05")
        self.assertEqual(alarm.meridiem(), "PM")

    def test_midnight_and_noon_read_properly(self):
        self.assertEqual(Alarm(hour=0, minute=0).time_text(), "12:00")
        self.assertEqual(Alarm(hour=0, minute=0).meridiem(), "AM")
        self.assertEqual(Alarm(hour=12, minute=0).time_text(), "12:00")
        self.assertEqual(Alarm(hour=12, minute=0).meridiem(), "PM")

    def test_schedule_text(self):
        self.assertEqual(Alarm(days=list(WEEKDAYS)).schedule_text(), "Mon-Fri")
        self.assertEqual(Alarm(days=list(WEEKEND)).schedule_text(), "Weekends")
        self.assertEqual(Alarm(days=list(range(7))).schedule_text(), "Every day")
        self.assertEqual(Alarm(days=[]).schedule_text(), "Once")
        self.assertIn("Mon", Alarm(days=[0, 2]).schedule_text())
        self.assertIn("Dec 25", Alarm(days=[], dates=["2026-12-25"]).schedule_text())

    def test_many_dates_are_summarised(self):
        alarm = Alarm(days=[], dates=["2026-12-20", "2026-12-21",
                                      "2026-12-22", "2026-12-23"])
        self.assertIn("+2", alarm.schedule_text())


class Snooze(unittest.TestCase):
    def test_the_default_is_five_minutes(self):
        self.assertEqual(DEFAULT_SNOOZE, 5)
        self.assertEqual(Alarm().snooze_minutes, 5)

    def test_only_the_offered_choices_can_be_stored(self):
        for minutes in (1, 5, 10, 30):
            self.assertEqual(Alarm(snooze_minutes=minutes).snooze_minutes,
                             minutes)

    def test_anything_else_snaps_to_the_nearest_choice(self):
        """An old config, or a hand-edited one, must not break the picker."""
        for given, expected in ((9, 10), (7, 5), (3, 1), (12, 10), (45, 30),
                                (0, 1), (-5, 1), (1000, 30)):
            with self.subTest(given=given):
                self.assertEqual(Alarm(snooze_minutes=given).snooze_minutes,
                                 expected)

    def test_rubbish_falls_back_to_the_default(self):
        self.assertEqual(nearest_snooze("soon"), DEFAULT_SNOOZE)
        self.assertEqual(nearest_snooze(None), DEFAULT_SNOOZE)

    def test_every_stored_value_has_a_button(self):
        for minutes in (1, 4, 6, 9, 11, 29, 31):
            self.assertIn(Alarm(snooze_minutes=minutes).snooze_minutes,
                          SNOOZE_CHOICES)

    def test_it_survives_a_round_trip(self):
        for minutes in SNOOZE_CHOICES:
            alarm = Alarm(snooze_minutes=minutes)
            self.assertEqual(Alarm.from_dict(alarm.to_dict()).snooze_minutes,
                             minutes)


class Validation(unittest.TestCase):
    def test_out_of_range_values_are_clamped(self):
        alarm = Alarm(hour=47, minute=99, days=[0, 9, -2, 3],
                      early_offset_minutes=-5, snooze_minutes=0)
        self.assertEqual(alarm.hour, 23)
        self.assertEqual(alarm.minute, 59)
        self.assertEqual(alarm.days, [0, 3])
        self.assertEqual(alarm.early_offset_minutes, 0)
        self.assertEqual(alarm.snooze_minutes, 1)

    def test_rubbish_dates_are_dropped(self):
        alarm = Alarm(dates=["2026-12-25", "not-a-date", "2026-13-45", ""])
        self.assertEqual(alarm.dates, ["2026-12-25"])

    def test_round_trip_through_a_dict(self):
        alarm = Alarm(label="School", hour=5, minute=45, days=[0, 1],
                      dates=["2027-01-04"], snow_aware=True,
                      early_offset_minutes=40, snooze_minutes=6)
        self.assertEqual(Alarm.from_dict(alarm.to_dict()).to_dict(),
                         alarm.to_dict())

    def test_from_dict_survives_junk(self):
        self.assertIsInstance(Alarm.from_dict({"nonsense": 1}), Alarm)
        self.assertIsInstance(Alarm.from_dict({}), Alarm)

    def test_toggles(self):
        alarm = Alarm(days=[0], dates=[])
        self.assertTrue(alarm.toggle_day(3))
        self.assertEqual(alarm.days, [0, 3])
        self.assertFalse(alarm.toggle_day(0))
        self.assertEqual(alarm.days, [3])
        day = date(2027, 1, 4)
        self.assertTrue(alarm.toggle_date(day))
        self.assertEqual(alarm.dates, ["2027-01-04"])
        self.assertFalse(alarm.toggle_date(day))
        self.assertEqual(alarm.dates, [])


class TheList(unittest.TestCase):
    def setUp(self):
        self.alarms = AlarmList([
            Alarm(id="a", label="Work", hour=6, minute=30, days=list(WEEKDAYS)),
            Alarm(id="b", label="Gym", hour=5, minute=0, days=[1, 3]),
            Alarm(id="c", label="Off", hour=4, minute=0, days=[0], enabled=False),
        ])

    def test_sorted_by_clock_time(self):
        self.assertEqual([a.label for a in self.alarms.sorted()],
                         ["Off", "Gym", "Work"])

    def test_next_due_picks_the_soonest(self):
        alarm, when = self.alarms.next_due(THURSDAY_3AM)
        self.assertEqual(alarm.label, "Gym")
        self.assertEqual(when, datetime(2026, 12, 10, 5, 0))

    def test_disabled_alarms_are_excluded(self):
        self.assertEqual(len(self.alarms.enabled_alarms()), 2)

    def test_add_and_remove(self):
        added = self.alarms.add(Alarm(id="d", label="Nap"))
        self.assertEqual(len(self.alarms), 4)
        self.assertIs(self.alarms.get("d"), added)
        self.assertTrue(self.alarms.remove("d"))
        self.assertFalse(self.alarms.remove("d"))
        self.assertIsNone(self.alarms.get("d"))

    def test_tidy_switches_off_a_spent_dated_alarm(self):
        spent = Alarm(id="e", label="Flight", hour=4, minute=0, days=[],
                      dates=["2026-12-01"])
        alarms = AlarmList([spent])
        self.assertTrue(alarms.tidy(THURSDAY_3AM))
        self.assertFalse(spent.enabled)

    def test_spent_dated_alarm_does_not_become_a_daily_one(self):
        """The 4am airport alarm must not start ringing every morning."""
        spent = Alarm(id="g", label="Flight", hour=4, minute=0, days=[],
                      dates=["2026-12-01"])
        alarms = AlarmList([spent])
        alarms.tidy(THURSDAY_3AM)
        self.assertIsNone(spent.next_occurrence(THURSDAY_3AM))

    def test_tidy_leaves_a_live_alarm_alone(self):
        alarms = AlarmList([Alarm(id="f", hour=6, minute=0, days=list(WEEKDAYS))])
        self.assertFalse(alarms.tidy(THURSDAY_3AM))
        self.assertTrue(alarms.alarms[0].enabled)

    def test_round_trip_through_a_list(self):
        restored = AlarmList.from_list(self.alarms.to_list())
        self.assertEqual([a.label for a in restored.sorted()],
                         [a.label for a in self.alarms.sorted()])

    def test_from_list_survives_junk(self):
        self.assertEqual(len(AlarmList.from_list([None, "x", {}, 3])), 1)


def suite():
    loader = unittest.TestLoader()
    return unittest.TestSuite([
        loader.loadTestsFromTestCase(Scheduling),
        loader.loadTestsFromTestCase(Formatting),
        loader.loadTestsFromTestCase(Snooze),
        loader.loadTestsFromTestCase(Validation),
        loader.loadTestsFromTestCase(TheList),
    ])


if __name__ == "__main__":
    unittest.TextTestRunner(verbosity=2).run(suite())

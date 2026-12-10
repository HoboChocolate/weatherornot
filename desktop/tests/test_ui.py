"""
Tests that build and click the real interface, headlessly.

Tk is not installed everywhere this runs (and there is no display in CI), so
``faketk`` stands in for tkinter. It draws nothing, but it records every
canvas item, runs every event handler and queues every ``after`` callback -
enough to catch the whole class of bugs that would otherwise only appear on
a real machine: a typo in a handler, a widget built with the wrong argument,
a screen that blows up on its first tick.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

# Never touch the real settings file.
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="weatherornot-tests-")

import faketk  # noqa: E402

faketk.install()

import core.weather as weather  # noqa: E402
from core.alarms import Alarm, AlarmList  # noqa: E402
from core.decide import Decision, HourSample  # noqa: E402
from core.engine import Target  # noqa: E402


def _fake_forecast(self, latitude, longitude, **kw):
    base = datetime.now().replace(minute=0, second=0, microsecond=0) \
        - timedelta(hours=12)
    return [HourSample(time=base + timedelta(hours=index), temperature_c=-4.0,
                       precipitation_mm=1.0, snowfall_cm=1.0,
                       snow_depth_cm=6.0, weather_code=75)
            for index in range(30)]


def _fake_conditions(latitude, longitude, timeout=12.0):
    return weather.Conditions(temperature_c=-7.0, feels_like_c=-14.0,
                              wind_kph=19.0, weather_code=75, is_day=False,
                              observed_at=datetime.now())


weather.OpenMeteoProvider.fetch = _fake_forecast
weather.fetch_conditions = _fake_conditions

import ui.app as appmod  # noqa: E402

appmod.fetch_conditions = _fake_conditions

from ui.app import PhoneApp  # noqa: E402


def build_app(fresh: bool = True) -> PhoneApp:
    """An app with its self-rescheduling clock disarmed.

    ``fresh`` wipes the settings file first, so one test's saved preferences
    can't become the next test's starting state.
    """
    from core import config
    if fresh and os.path.exists(config.config_path()):
        os.unlink(config.config_path())
    faketk.clear_pending()
    app = PhoneApp()
    faketk.run_pending(300)
    faketk.clear_pending()
    return app


def settle(app, until=None, timeout: float = 5.0) -> None:
    """Keep draining background results until ``until`` is true, or time out.

    Several threads can be in flight at once (forecast and conditions), so
    draining once is not enough - the one a test cares about may still be
    on its way.
    """
    import time
    deadline = time.time() + timeout
    while time.time() < deadline:
        app._drain()
        if until is None:
            if not app.results.empty():
                continue
            if until is None:
                break
        elif until():
            break
        time.sleep(0.02)
    app._drain()


def tap(widget, x: int = 5, y: int = 5) -> None:
    """Press and release, the way a finger does."""
    widget.fire("<ButtonPress-1>", x=x, y=y)
    widget.fire("<ButtonRelease-1>", x=x, y=y)


def find(root, class_name: str, **attrs):
    """Every widget of a class in a subtree, optionally matching attributes."""
    found = []
    for widget in faketk.walk(root):
        if type(widget).__name__ != class_name:
            continue
        if all(getattr(widget, key, None) == value
               for key, value in attrs.items()):
            found.append(widget)
    return found


class AppShell(unittest.TestCase):
    def setUp(self):
        self.app = build_app()

    def tearDown(self):
        faketk.clear_pending()

    def test_every_screen_builds(self):
        self.assertEqual(sorted(self.app.screens),
                         ["alarm", "settings", "stopwatch", "timer", "world"])

    def test_every_screen_shows_and_ticks(self):
        for key in ("alarm", "timer", "stopwatch", "world", "settings"):
            self.app.show_screen(key)
            faketk.run_pending(200)
            self.app._frame = 9
            self.app._tick()
            self.assertEqual(self.app.current, key)
            self.assertEqual(self.app.nav.active, key)
            self.assertEqual(self.app.screen_title.cget("text"),
                             self.app.screens[key].title)

    def test_nav_bar_switches_screens(self):
        self.app.nav.fire("<Button-1>", x=self.app.nav.w * 0.3, y=30)
        faketk.run_pending(200)
        self.assertEqual(self.app.current, "timer")

    def test_header_clock_fills_in(self):
        self.app._frame = 9
        self.app._tick()
        self.assertRegex(self.app.header_clock.cget("text"), r"\d{1,2}:\d{2}")

    def test_toast_appears_and_hides(self):
        self.app.toast("hello there")
        self.assertEqual(self.app.toast_label.cget("text"), "hello there")
        self.app._hide_toast()
        self.assertFalse(self.app.toast_bar._packed)

    def test_many_ticks_do_not_raise(self):
        for key in ("alarm", "timer", "stopwatch", "world", "settings"):
            self.app.show_screen(key)
            for _ in range(15):
                self.app._frame += 9
                self.app._tick()
            faketk.run_pending(300)


class AlarmFlow(unittest.TestCase):
    def setUp(self):
        self.app = build_app()
        self.screen = self.app.screens["alarm"]
        self.app.show_screen("alarm")
        faketk.run_pending(200)

    def tearDown(self):
        faketk.clear_pending()

    def test_default_alarm_is_listed(self):
        self.assertIn("Work", faketk.all_text(self.screen.list_view))

    def test_adding_an_alarm_opens_the_editor(self):
        before = len(self.app.engine.alarms)
        self.screen.add_alarm()
        faketk.run_pending(200)
        self.assertEqual(len(self.app.engine.alarms), before + 1)
        self.assertIsNotNone(self.screen.editing)
        self.assertTrue(self.screen.editor_view._packed)

    def test_editing_time_label_and_days(self):
        self.screen.add_alarm()
        faketk.run_pending(200)
        alarm = self.screen.editing
        self.screen.picker.set_time(5, 15, notify=True)
        self.screen.label_var.set("School run")
        self.screen._set_days([0, 1, 2, 3, 4])
        self.assertEqual((alarm.hour, alarm.minute), (5, 15))
        self.assertEqual(alarm.label, "School run")
        self.assertEqual(alarm.schedule_text(), "Mon-Fri")

    def test_calendar_adds_and_removes_a_one_off(self):
        self.screen.add_alarm()
        faketk.run_pending(200)
        alarm = self.screen.editing
        cell = self.screen.calendar._cells[2]
        self.screen.calendar.fire("<Button-1>", x=cell[0], y=cell[1])
        self.assertEqual(alarm.dates, [cell[3].isoformat()])
        self.screen.calendar.fire("<Button-1>", x=cell[0], y=cell[1])
        self.assertEqual(alarm.dates, [])

    def test_snow_switch_and_sliders(self):
        self.screen.add_alarm()
        faketk.run_pending(200)
        alarm = self.screen.editing
        self.assertTrue(alarm.snow_aware)
        tap(self.screen.snow_switch)
        faketk.run_pending(200)
        self.assertFalse(alarm.snow_aware)
        self.screen.offset_slider.set_value(45, notify=True)
        self.screen.snooze_slider.set_value(5, notify=True)
        self.assertEqual(alarm.early_offset_minutes, 45)
        self.assertEqual(alarm.snooze_minutes, 5)
        self.assertIn("45 minutes", self.screen.offset_label.cget("text"))

    def test_list_switch_disables_an_alarm(self):
        switches = find(self.screen.rows, "Switch")
        self.assertTrue(switches)
        tap(switches[0])
        faketk.run_pending(200)
        self.assertFalse(all(a.enabled for a in self.app.engine.alarms))

    def test_deleting_an_alarm(self):
        self.screen.add_alarm()
        faketk.run_pending(200)
        before = len(self.app.engine.alarms)
        self.screen.delete_alarm()
        faketk.run_pending(200)
        self.assertEqual(len(self.app.engine.alarms), before - 1)
        self.assertTrue(self.screen.list_view._packed)

    def test_status_card_fills_in(self):
        self.app._frame = 9
        self.app._tick()
        self.assertRegex(self.screen.next_time.cget("text"), r"\d{1,2}:\d{2}")
        self.assertIn("Work", self.screen.next_label.cget("text"))

    def test_empty_list_says_so(self):
        for alarm in list(self.app.engine.alarms.alarms):
            self.app.engine.alarms.remove(alarm.id)
        self.screen.refresh_rows()
        self.assertIn("No alarms yet", faketk.all_text(self.screen.rows))

    def test_weather_art_shows_the_conditions(self):
        self.screen.update_weather()
        text = faketk.all_text(self.screen.art)
        self.assertIn("snow", text.lower())


class TimerFlow(unittest.TestCase):
    def setUp(self):
        self.app = build_app()
        self.app.show_screen("timer")
        faketk.run_pending(200)
        self.screen = self.app.screens["timer"]
        self.clock = {"t": 0.0}
        self.app.countdown.clock = lambda: self.clock["t"]

    def tearDown(self):
        faketk.clear_pending()

    def test_preset_sets_the_duration(self):
        self.screen._use_preset(180)
        self.assertEqual(self.screen.picker.total_seconds, 180)
        self.assertEqual(self.app.settings.last_timer_seconds, 180)

    def test_starting_switches_to_the_dial(self):
        self.screen._use_preset(60)
        self.screen.toggle()
        self.assertTrue(self.app.countdown.running)
        self.assertEqual(self.screen._showing, "running")
        self.assertEqual(self.screen.main_button.icon, "pause")

    def test_dial_counts_down(self):
        self.screen._use_preset(60)
        self.screen.toggle()
        self.clock["t"] = 20
        self.app._tick()
        self.assertEqual(self.screen.ring.text, "0:40")

    def test_pause_and_resume(self):
        self.screen._use_preset(60)
        self.screen.toggle()
        self.clock["t"] = 10
        self.screen.toggle()
        self.app._tick()
        self.assertEqual(self.screen.ring.subtext, "paused")
        self.screen.toggle()
        self.assertTrue(self.app.countdown.running)

    def test_finishing_rings_and_shows_done(self):
        self.screen._use_preset(5)
        self.screen.toggle()
        self.clock["t"] = 10
        self.app._tick()
        # The sound runs for twelve seconds, so flush only short callbacks.
        faketk.run_pending(100, max_delay=1000)
        self.assertEqual(self.app.current, "timer")
        self.assertTrue(self.app.alarm_sound.ringing)
        self.app._tick()
        self.assertEqual(self.screen.ring.text, "Done")
        self.assertEqual(self.screen.ring.colour_role, "warning")
        self.app.stop_alarm_sound()

    def test_cancel_returns_to_the_picker(self):
        self.screen._use_preset(60)
        self.screen.toggle()
        self.screen.cancel()
        self.assertEqual(self.screen._showing, "idle")
        self.assertEqual(self.app.countdown.state, "idle")


class StopwatchFlow(unittest.TestCase):
    def setUp(self):
        self.app = build_app()
        self.app.show_screen("stopwatch")
        faketk.run_pending(200)
        self.screen = self.app.screens["stopwatch"]
        self.clock = {"t": 0.0}
        self.app.stopwatch.clock = lambda: self.clock["t"]

    def tearDown(self):
        faketk.clear_pending()

    def test_start_and_read(self):
        self.screen.toggle()
        self.clock["t"] = 12.5
        self.app._tick()
        self.assertEqual(self.screen.elapsed.cget("text"), "0:12.5")
        self.assertEqual(self.screen.main_button.kind, "danger")

    def test_laps_render_with_best_and_worst(self):
        self.screen.toggle()
        for step in (5.0, 9.0, 6.0):
            self.clock["t"] += step
            self.screen.lap()
        self.app._tick()
        self.assertEqual(len(self.screen._lap_widgets), 3)
        text = faketk.all_text(self.screen.laps_body)
        self.assertIn("fastest", text)
        self.assertIn("slowest", text)

    def test_stop_then_reset(self):
        self.screen.toggle()
        self.clock["t"] = 10
        self.screen.lap()
        self.screen.toggle()
        self.screen.lap()          # the button is Reset once stopped
        self.assertEqual(self.app.stopwatch.elapsed(), 0.0)
        self.assertEqual(self.app.stopwatch.laps, [])


class WorldClockFlow(unittest.TestCase):
    def setUp(self):
        self.app = build_app()
        self.app.show_screen("world")
        faketk.run_pending(200)
        self.screen = self.app.screens["world"]

    def tearDown(self):
        faketk.clear_pending()

    def test_default_cities_are_listed(self):
        names = [clock.name for clock in self.app.clocks]
        self.assertIn("London", names)
        self.assertIn("Tokyo", names)

    def test_times_are_drawn(self):
        self.app._tick()
        self.assertRegex(faketk.all_text(self.screen.rows), r"\d{1,2}:\d{2}")

    def test_searching_and_adding_a_city(self):
        self.screen.search_var.set("paris")
        faketk.run_pending(100)
        chips = find(self.screen.suggestions, "Chip")
        self.assertTrue(any(chip.text == "Paris" for chip in chips))
        tap([chip for chip in chips if chip.text == "Paris"][0])
        faketk.run_pending(200)
        self.assertIn("Europe/Paris", self.app.clocks.zones())
        self.assertIn("Europe/Paris", self.app.settings.world_clocks)

    def test_removing_a_city_in_edit_mode(self):
        self.screen.toggle_edit()
        faketk.run_pending(200)
        self.assertTrue(self.screen.editing)
        bins = find(self.screen.rows, "RoundButton", icon="trash")
        self.assertTrue(bins)
        before = len(self.app.clocks)
        tap(bins[0])
        faketk.run_pending(200)
        self.assertEqual(len(self.app.clocks), before - 1)

    def test_an_unknown_zone_does_not_crash_the_row(self):
        self.app.clocks.add("Mars/Olympus")
        self.screen._refresh_rows()
        self.app._tick()
        self.assertIn("--:--", faketk.all_text(self.screen.rows))


class SettingsFlow(unittest.TestCase):
    def setUp(self):
        self.app = build_app()
        self.app.show_screen("settings")
        faketk.run_pending(200)
        self.screen = self.app.screens["settings"]

    def tearDown(self):
        faketk.clear_pending()

    def test_theme_switches_both_ways(self):
        for choice, expected in (("Light", "light"), ("Dark", "dark")):
            self.screen.theme_control.set_value(choice, notify=True)
            faketk.run_pending(400)
            self.assertEqual(self.app.settings.theme, expected)
            self.assertEqual(self.app.style.p.name, expected)
            self.assertEqual(self.app.cget("bg"), self.app.style.p.bg)

    def test_twenty_four_hour_toggle(self):
        tap(self.screen.hour_switch)
        faketk.run_pending(300)
        self.assertTrue(self.app.settings.twenty_four_hour)

    def test_units_toggle(self):
        self.screen.units_control.set_value("Metric", notify=True)
        faketk.run_pending(300)
        self.assertEqual(self.app.settings.units, "metric")

    def test_snow_sliders_update_settings_and_labels(self):
        self.screen.threshold_slider.set_value(1.2, notify=True)
        self.screen.lead_slider.set_value(180, notify=True)
        self.screen.volume_slider.set_value(0.8, notify=True)
        self.assertAlmostEqual(self.app.settings.snow_threshold_inches, 1.2)
        self.assertEqual(self.app.settings.check_lead_minutes, 180)
        self.assertAlmostEqual(self.app.settings.volume, 0.8)
        self.assertIn("1.2 in", self.screen.threshold_label.cget("text"))
        self.assertIn("180", self.screen.lead_label.cget("text"))
        self.assertIn("80%", self.screen.volume_label.cget("text"))

    def test_rule_switches(self):
        for switch, attribute in (
                (self.screen.ice_switch, "ice_triggers_alone"),
                (self.screen.scale_switch, "scale_with_severity"),
                (self.screen.failsafe_switch, "wake_early_on_data_failure")):
            before = getattr(self.app.settings, attribute)
            tap(switch)
            faketk.run_pending(200)
            self.assertNotEqual(getattr(self.app.settings, attribute), before)

    def test_location_lookup_and_choice(self):
        captured = {}

        def fake_lookup(name, callback):
            captured["name"] = name
            callback([("Laurel, Montana, United States", 45.6716, -108.7746)], None)

        self.app.lookup_place = fake_lookup
        self.screen.place_var.set("laurel")
        self.screen._lookup()
        self.assertEqual(captured["name"], "laurel")
        chips = find(self.screen.place_options, "Chip")
        self.assertTrue(chips)
        tap(chips[0])
        faketk.run_pending(200)
        self.assertIn("Laurel", self.app.settings.location_label)
        self.assertAlmostEqual(self.app.settings.latitude, 45.6716, places=3)

    def test_failed_lookup_is_reported(self):
        self.screen._show_places([], "Could not reach the weather service")
        self.assertIn("Could not reach", self.screen.place_status.cget("text"))

    def test_check_now_runs_a_forecast(self):
        self.screen._check_now()
        settle(self.app, until=lambda: self.app.engine.decision is not None)
        self.assertIsNotNone(self.app.engine.decision)
        self.screen.on_tick(datetime.now())
        self.assertIn("snow", self.screen.forecast_text.cget("text").lower())

    def test_about_names_everyone(self):
        text = faketk.all_text(self.screen)
        self.assertIn("Ryan", text)
        self.assertIn("Claude", text)


class RingFlow(unittest.TestCase):
    def setUp(self):
        self.app = build_app()
        self.app.settings.scale_with_severity = False
        self.now = datetime.now()
        soon = self.now + timedelta(minutes=20)
        self.app.engine.alarms = AlarmList([
            Alarm(id="t1", label="Work", hour=soon.hour, minute=soon.minute,
                  days=list(range(7)), snow_aware=True,
                  early_offset_minutes=30, snooze_minutes=2),
        ])
        window = self.app.engine.forecast_window(self.now)
        self.app.engine.note_decision(
            Decision(trigger=True, severity="heavy", extra_minutes=0,
                     reasons=['10.0 cm (3.9") of new snow forecast overnight.'],
                     headline="Heavy snow overnight"), window)

    def tearDown(self):
        self.app.stop_alarm_sound()
        faketk.clear_pending()

    def test_an_early_alarm_rings_with_its_reason(self):
        self.app._maybe_ring(self.now)
        faketk.run_pending(200)
        self.assertIsNotNone(self.app.ring_window)
        self.assertTrue(self.app.alarm_sound.ringing)
        text = faketk.all_text(self.app.ring_window)
        self.assertIn("Snow day", text)
        self.assertIn("new snow", text)
        self.assertIn("Normal alarm was", text)

    def test_only_one_ring_window_at_a_time(self):
        self.app._maybe_ring(self.now)
        faketk.run_pending(200)
        first = self.app.ring_window
        self.app._maybe_ring(self.now)
        self.assertIs(self.app.ring_window, first)

    def test_snooze_closes_and_comes_back(self):
        self.app._maybe_ring(self.now)
        faketk.run_pending(200)
        button = [b for b in find(self.app.ring_window, "RoundButton")
                  if "Snooze" in b.text][0]
        tap(button)
        faketk.run_pending(200)
        self.assertIsNone(self.app.ring_window)
        self.assertFalse(self.app.alarm_sound.ringing)
        later = self.now + timedelta(minutes=3)
        self.assertEqual(self.app.engine.snoozed_due(later), ["t1"])
        self.app._maybe_ring(later)
        faketk.run_pending(200)
        self.assertIn("Snoozed alarm", faketk.all_text(self.app.ring_window))

    def test_dismiss_clears_everything(self):
        self.app._maybe_ring(self.now)
        faketk.run_pending(200)
        button = [b for b in find(self.app.ring_window, "RoundButton")
                  if b.text == "I'm up"][0]
        tap(button)
        faketk.run_pending(200)
        self.assertIsNone(self.app.ring_window)
        self.assertFalse(self.app.alarm_sound.ringing)
        self.assertIsNone(self.app.engine.snooze_until("t1"))
        self.assertEqual(self.app.engine.due(self.now), [])

    def test_a_one_shot_switches_itself_off_when_dismissed(self):
        once = Alarm(id="once", label="Nap", hour=self.now.hour,
                     minute=self.now.minute, days=[], dates=[], snow_aware=False)
        self.app.engine.alarms = AlarmList([once])
        self.app._ring(Target(alarm=once, normal_at=self.now,
                              target_at=self.now, early=False))
        faketk.run_pending(200)
        self.app.dismiss_alarm()
        faketk.run_pending(200)
        self.assertFalse(once.enabled)

    def test_suspend_is_noticed(self):
        self.app._frame = 9
        self.app.watcher._last = self.now - timedelta(hours=5)
        self.app._tick()
        faketk.run_pending(200)
        self.assertIn("asleep", self.app.toast_label.cget("text"))


class Persistence(unittest.TestCase):
    def tearDown(self):
        faketk.clear_pending()

    def test_settings_survive_a_restart(self):
        app = build_app()
        app.settings.theme = "light"
        app.settings.twenty_four_hour = True
        app.engine.alarms.add(Alarm(id="zz", label="Night shift", hour=22,
                                    minute=15, days=[4, 5]))
        app.persist()
        faketk.clear_pending()

        again = build_app(fresh=False)
        self.assertEqual(again.settings.theme, "light")
        self.assertTrue(again.settings.twenty_four_hour)
        labels = [alarm.label for alarm in again.engine.alarms]
        self.assertIn("Night shift", labels)


def suite():
    loader = unittest.TestLoader()
    return unittest.TestSuite([
        loader.loadTestsFromTestCase(AppShell),
        loader.loadTestsFromTestCase(AlarmFlow),
        loader.loadTestsFromTestCase(TimerFlow),
        loader.loadTestsFromTestCase(StopwatchFlow),
        loader.loadTestsFromTestCase(WorldClockFlow),
        loader.loadTestsFromTestCase(SettingsFlow),
        loader.loadTestsFromTestCase(RingFlow),
        loader.loadTestsFromTestCase(Persistence),
    ])


if __name__ == "__main__":
    unittest.TextTestRunner(verbosity=2).run(suite())

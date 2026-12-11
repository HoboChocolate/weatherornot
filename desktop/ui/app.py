"""
The phone shell: a title bar, a screen area, and a tab bar along the bottom.

The window is deliberately phone-shaped. Everything the mobile builds will
need is here in the same arrangement, so the Android and iOS versions are a
translation of this rather than a fresh design.
"""

from __future__ import annotations

import json
import os
import queue
import threading
import tkinter as tk
import traceback
from datetime import datetime, timedelta
from typing import Callable, Dict, Optional

from core import __version__, alarmsound, config, geocode
from core.decide import Decision, decide
from core.engine import Engine, Target, fetch_span, thresholds_from
from core.scheduler import SuspendWatcher
from core.timers import Countdown, Stopwatch
from core.weather import WeatherError, fetch_conditions, get_provider
from core.worldclock import ClockList

from . import icons
from .screens import (NAV_ITEMS, SCREEN_CLASSES, clock_text, meridiem)
from .theme import Style, pick_fonts, resolve
from .widgets import NavBar, RoundButton, make_frame, make_label, walk_styles

PHONE_WIDTH = 390
PHONE_HEIGHT = 720
MIN_WIDTH = 360
MIN_HEIGHT = 540
FAST_MS = 100
SLOW_EVERY = 10          # engine work runs once a second


class PhoneApp(tk.Tk):
    version = __version__

    def __init__(self):
        super().__init__()
        self.settings = config.load()
        self.style = Style(palette=resolve(self.settings.theme),
                           fonts=pick_fonts(self))
        self.config_path = config.config_path()

        self.engine = Engine(self.settings)
        self.countdown = Countdown(self.settings.last_timer_seconds)
        self.stopwatch = Stopwatch()
        self.clocks = ClockList(self.settings.world_clocks)
        self.conditions = None

        self.alarm_sound = alarmsound.Alarm(
            volume=self.settings.volume,
            fade_seconds=self.settings.fade_in_seconds)
        self._preview_after: Optional[str] = None
        self.alarm_sound.set_fallback_bell(lambda: self.results.put(("bell",)))
        self.results: "queue.Queue" = queue.Queue()
        self.watcher = SuspendWatcher(expected_interval=FAST_MS / 1000.0,
                                      tolerance=20.0)

        self.screens: Dict[str, object] = {}
        self.current: Optional[str] = None
        self.ring_window: Optional[tk.Toplevel] = None
        self.ringing_target: Optional[Target] = None
        self._snooze_targets: Dict[str, Target] = {}
        self._frame = 0
        self._toast_after: Optional[str] = None
        self._conditions_at: Optional[datetime] = None

        self.title("Weather Or Not")
        self.geometry("%dx%d" % (PHONE_WIDTH, PHONE_HEIGHT))
        self.minsize(MIN_WIDTH, MIN_HEIGHT)
        self.configure(bg=self.style.p.bg)
        self._role = "bg"

        self._build()
        self.show_screen("alarm")
        self.protocol("WM_DELETE_WINDOW", self.quit_app)

        self.request_conditions()
        self.after(FAST_MS, self._tick)

    # ------------------------------------------------------------------
    # layout
    # ------------------------------------------------------------------
    def _build(self) -> None:
        style = self.style

        self.header = make_frame(self, style, "nav_bg", height=56)
        self.header.pack(fill="x", side="top")
        self.header.pack_propagate(False)
        head_pad = make_frame(self.header, style, "nav_bg")
        head_pad.pack(fill="both", expand=True, padx=16)
        self.screen_title = make_label(head_pad, style, "Alarm", bg_role="nav_bg",
                                       font=style.f.title(18))
        self.screen_title.pack(side="left", pady=12)
        self.header_clock = make_label(head_pad, style, "", bg_role="nav_bg",
                                       fg_role="text_dim", font=style.f.body(12),
                                       anchor="e")
        self.header_clock.pack(side="right", pady=12)

        self.toast_bar = make_frame(self, style, "accent", height=0)
        self.toast_label = make_label(self.toast_bar, style, "",
                                      bg_role="accent", fg_role="accent_text",
                                      font=style.f.small(11), anchor="center")
        self.toast_label.pack(fill="x", pady=6)

        self.body = make_frame(self, style, "bg")
        self.body.pack(fill="both", expand=True)

        self.nav = NavBar(self, style, NAV_ITEMS, active="alarm",
                          command=self.show_screen, height=64)
        self.nav.pack(fill="x", side="bottom")

        for screen_class in SCREEN_CLASSES:
            screen = screen_class(self.body, self)
            self.screens[screen_class.key] = screen

    def show_screen(self, key: str) -> None:
        screen = self.screens.get(key)
        if screen is None:
            return
        if self.current and self.current in self.screens:
            self.screens[self.current].pack_forget()
        self.current = key
        screen.pack(fill="both", expand=True)
        self.screen_title.configure(text=screen.title)
        self.nav.set_active(key)
        try:
            screen.on_show()
            screen.on_tick(datetime.now())
        except Exception:
            traceback.print_exc()

    # ------------------------------------------------------------------
    # settings, theme
    # ------------------------------------------------------------------
    def persist(self) -> None:
        self.engine.commit()
        self.settings.world_clocks = self.clocks.zones()
        error = config.save(self.settings)
        if error:
            self.toast("Couldn't save settings")

    def apply_theme(self) -> None:
        self.style = Style(palette=resolve(self.settings.theme),
                           fonts=self.style.fonts)
        try:
            self.configure(bg=self.style.p.bg)
        except tk.TclError:
            pass
        walk_styles(self, self.style)
        for screen in self.screens.values():
            screen.style = self.style
        self.refresh_all()

    def refresh_all(self) -> None:
        for key, screen in self.screens.items():
            try:
                if hasattr(screen, "refresh_rows"):
                    screen.refresh_rows()
                if hasattr(screen, "_refresh_rows"):
                    screen._refresh_rows()
                if hasattr(screen, "_refresh_labels"):
                    screen._refresh_labels()
            except Exception:
                traceback.print_exc()
        alarm_screen = self.screens.get("alarm")
        if alarm_screen is not None:
            alarm_screen.art.set_animate(self.settings.animate_weather)
            alarm_screen.update_weather()

    def set_volume(self, volume: float) -> None:
        self.alarm_sound.configure(volume=max(0.05, min(1.0, float(volume))))

    # ------------------------------------------------------------------
    # background work
    # ------------------------------------------------------------------
    def request_weather_check(self, manual: bool = False) -> None:
        window = self.engine.forecast_window(datetime.now())
        if window is None:
            if manual:
                self.toast("No snow-aware alarm to check for")
            return
        if self.engine.checking:
            return
        self.engine.note_check_started()
        settings = self.settings
        past_hours, forecast_hours = fetch_span(window)

        def work() -> None:
            try:
                provider = get_provider(settings.provider)
                samples = provider.fetch(settings.latitude, settings.longitude,
                                         past_hours=past_hours,
                                         forecast_hours=forecast_hours)
                result = decide(samples, window[0], window[1],
                                thresholds_from(settings), data_ok=True)
            except WeatherError as exc:
                result = decide([], window[0], window[1],
                                thresholds_from(settings), data_ok=False)
                result.reasons = [str(exc)]
            except BaseException as exc:
                result = decide([], window[0], window[1],
                                thresholds_from(settings), data_ok=False)
                result.reasons = ["Check failed: %s" % exc]
            self.results.put(("decision", result, window, manual))

        threading.Thread(target=work, name="forecast", daemon=True).start()

    def request_conditions(self) -> None:
        settings = self.settings

        def work() -> None:
            conditions = fetch_conditions(settings.latitude, settings.longitude)
            self.results.put(("conditions", conditions))

        threading.Thread(target=work, name="conditions", daemon=True).start()

    def lookup_place(self, name: str, callback: Callable) -> None:
        def work() -> None:
            try:
                self.results.put(("places", geocode.search(name), None, callback))
            except WeatherError as exc:
                self.results.put(("places", [], str(exc), callback))
            except BaseException as exc:
                self.results.put(("places", [], "Lookup failed: %s" % exc, callback))

        threading.Thread(target=work, name="geocode", daemon=True).start()

    def _drain(self) -> None:
        while True:
            try:
                message = self.results.get_nowait()
            except queue.Empty:
                return
            kind = message[0]
            try:
                if kind == "decision":
                    _, result, window, manual = message
                    self.engine.note_decision(result, window)
                    self._log_decision(result, window)
                    if manual:
                        self.toast(result.headline)
                elif kind == "conditions":
                    self.conditions = message[1]
                    self._conditions_at = datetime.now()
                    alarm_screen = self.screens.get("alarm")
                    if alarm_screen is not None:
                        alarm_screen.update_weather()
                elif kind == "places":
                    _, results, error, callback = message
                    callback(results, error)
                elif kind == "bell":
                    self.bell()
            except Exception:
                traceback.print_exc()

    def _log_decision(self, decision: Decision, window) -> None:
        entry = decision.as_dict()
        entry["checked_at"] = datetime.now().isoformat(timespec="seconds")
        entry["window_start"] = window[0].isoformat(timespec="minutes")
        entry["window_end"] = window[1].isoformat(timespec="minutes")
        try:
            os.makedirs(config.config_dir(), exist_ok=True)
            with open(config.log_path(), "a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry) + "\n")
        except OSError:
            pass

    # ------------------------------------------------------------------
    # the clock
    # ------------------------------------------------------------------
    def _tick(self) -> None:
        try:
            self._frame += 1
            now = datetime.now()
            self._drain()

            screen = self.screens.get(self.current) if self.current else None
            fast_screen = self.current in ("timer", "stopwatch")
            if screen is not None and (fast_screen or self._frame % SLOW_EVERY == 0):
                screen.on_tick(now)

            if self.countdown.tick():
                self._timer_finished()

            if self._frame % SLOW_EVERY == 0:
                self._slow_work(now)
        except Exception:
            traceback.print_exc()
        finally:
            self.after(FAST_MS, self._tick)

    def _slow_work(self, now: datetime) -> None:
        self.header_clock.configure(
            text=clock_text(now, self.settings.twenty_four_hour)
                 + ("" if self.settings.twenty_four_hour else " " + meridiem(now)))

        gap = self.watcher.tick(now)
        if gap is not None and gap > timedelta(minutes=2):
            self.toast("Machine was asleep for about %d min - catching up"
                       % int(gap.total_seconds() // 60))
            self.engine.invalidate()

        if self._frame % (SLOW_EVERY * 300) == 0:
            self.engine.forget_old_firings(now)
            if self.engine.alarms.tidy(now):
                self.persist()
                self.refresh_all()

        stale = (self._conditions_at is None
                 or (now - self._conditions_at) > timedelta(minutes=20))
        if stale:
            self._conditions_at = now      # claim the slot before the thread
            self.request_conditions()

        if self.engine.should_check(now):
            self.request_weather_check()

        self._maybe_ring(now)

    def _maybe_ring(self, now: datetime) -> None:
        if self.ring_window is not None and self.ring_window.winfo_exists():
            return

        for alarm_id in self.engine.snoozed_due(now):
            target = self._snooze_targets.get(alarm_id)
            self.engine.clear_snooze(alarm_id)
            if target is not None:
                self._ring(target, snoozed=True)
                return

        due = self.engine.due(now)
        if due:
            target = due[0]
            self.engine.mark_fired(target)
            self._ring(target)

    # ------------------------------------------------------------------
    # ringing
    # ------------------------------------------------------------------
    def _ring(self, target: Target, snoozed: bool = False) -> None:
        self.ringing_target = target
        self.alarm_sound.configure(volume=self.settings.volume,
                                   tone=target.alarm.sound,
                                   fade_seconds=self.settings.fade_in_seconds)
        self.alarm_sound.start()

        style = self.style
        top = tk.Toplevel(self)
        self.ring_window = top
        top.title("Wake up")
        top.geometry("360x460")
        top.configure(bg=style.p.bg)
        top._role = "bg"
        try:
            top.attributes("-topmost", True)
        except tk.TclError:
            pass
        top.protocol("WM_DELETE_WINDOW", self.dismiss_alarm)

        wrap = make_frame(top, style, "bg")
        wrap.pack(fill="both", expand=True, padx=22, pady=24)

        decision = self.engine.decision
        early = target.early

        badge = tk.Canvas(wrap, width=62, height=62, bd=0, highlightthickness=0,
                          bg=style.p.bg)
        badge._role = "bg"
        badge.pack(anchor="w")
        icons.draw(badge, "snowflake" if early else "alarm", 31, 31, 56,
                   style.p.accent, width=2)

        make_label(wrap, style,
                   "Snow day" if early else "Good morning",
                   font=style.f.title(26)).pack(anchor="w", pady=(10, 0))
        make_label(wrap, style, target.alarm.label, fg_role="text_dim",
                   font=style.f.body(13)).pack(anchor="w")

        now = datetime.now()
        make_label(wrap, style,
                   clock_text(now, self.settings.twenty_four_hour)
                   + ("" if self.settings.twenty_four_hour else " " + meridiem(now)),
                   font=style.f.display(46)).pack(anchor="w", pady=(10, 6))

        if snoozed:
            make_label(wrap, style, "Snoozed alarm", fg_role="warning",
                       font=style.f.heading(12)).pack(anchor="w")

        if early:
            make_label(wrap, style,
                       "Up %d minutes early. Normal alarm was %s."
                       % (target.minutes_earlier,
                          clock_text(target.normal_at,
                                     self.settings.twenty_four_hour)),
                       fg_role="accent", font=style.f.heading(12),
                       wraplength=300, justify="left").pack(anchor="w", pady=(4, 0))

        if decision is not None and decision.reasons and early:
            for reason in decision.reasons[:3]:
                make_label(wrap, style, "- " + reason, fg_role="text_dim",
                           font=style.f.small(10), wraplength=300,
                           justify="left").pack(anchor="w")

        buttons = make_frame(wrap, style, "bg")
        buttons.pack(side="bottom", fill="x")
        RoundButton(buttons, style,
                    text="Snooze %d min" % target.alarm.snooze_minutes,
                    kind="secondary", width=150, height=52, bg="bg",
                    command=self.snooze_alarm).pack(side="left")
        RoundButton(buttons, style, text="I'm up", kind="primary",
                    width=130, height=52, bg="bg",
                    command=self.dismiss_alarm).pack(side="right")

        try:
            top.lift()
            top.focus_force()
        except tk.TclError:
            pass

    def snooze_alarm(self) -> None:
        target = self.ringing_target
        self.stop_alarm_sound()
        if target is not None:
            self._snooze_targets[target.alarm.id] = target
            until = self.engine.snooze(target.alarm.id,
                                       target.alarm.snooze_minutes)
            self.toast("Snoozed until %s"
                       % clock_text(until, self.settings.twenty_four_hour))
        self._close_ring()

    def dismiss_alarm(self) -> None:
        target = self.ringing_target
        self.stop_alarm_sound()
        if target is not None:
            self.engine.clear_snooze(target.alarm.id)
            self._snooze_targets.pop(target.alarm.id, None)
            if target.alarm.is_one_shot:
                target.alarm.enabled = False
                self.persist()
                self.refresh_all()
        self._close_ring()

    def _close_ring(self) -> None:
        self.ringing_target = None
        if self.ring_window is not None and self.ring_window.winfo_exists():
            self.ring_window.destroy()
        self.ring_window = None

    def stop_alarm_sound(self) -> None:
        self.alarm_sound.stop()

    def test_sound(self) -> None:
        """Full volume, no fade - this is for judging tone and loudness."""
        if self.alarm_sound.ringing:
            self.alarm_sound.stop()
            return
        self.preview_tone(self.settings.timer_sound, milliseconds=2600)

    def preview_tone(self, key: str, milliseconds: int = 2200) -> None:
        """A short listen at full volume, so a fade doesn't hide the tone."""
        if self._preview_after is not None:
            try:
                self.after_cancel(self._preview_after)
            except Exception:
                pass
            self._preview_after = None
        self.alarm_sound.stop()
        self.alarm_sound.configure(volume=self.settings.volume, tone=key,
                                   fade_seconds=0)
        self.alarm_sound.start(fade=False)
        self._preview_after = self.after(milliseconds, self._end_preview)

    def _end_preview(self) -> None:
        self._preview_after = None
        self.alarm_sound.stop()

    def _timer_finished(self) -> None:
        # No fade on a timer: you set it because you wanted to know *now*.
        self.alarm_sound.configure(volume=self.settings.volume,
                                   tone=self.settings.timer_sound,
                                   fade_seconds=0)
        self.alarm_sound.start(fade=False)
        self.after(12000, self.alarm_sound.stop)
        self.toast("Timer finished")
        if self.current != "timer":
            self.show_screen("timer")

    # ------------------------------------------------------------------
    # toast
    # ------------------------------------------------------------------
    def toast(self, message: str, milliseconds: int = 3200) -> None:
        self.toast_label.configure(text=message)
        self.toast_bar.pack(fill="x", after=self.header)
        if self._toast_after is not None:
            try:
                self.after_cancel(self._toast_after)
            except Exception:
                pass
        self._toast_after = self.after(milliseconds, self._hide_toast)

    def _hide_toast(self) -> None:
        self._toast_after = None
        try:
            self.toast_bar.pack_forget()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    def quit_app(self) -> None:
        self.stop_alarm_sound()
        try:
            self.persist()
        except Exception:
            pass
        self.destroy()


def run() -> int:
    try:
        import tkinter  # noqa: F401
    except ImportError:
        import sys
        sys.stderr.write(
            "Tkinter isn't installed. On Linux Mint or Ubuntu:\n"
            "    sudo apt install python3-tk\n")
        return 1
    PhoneApp().mainloop()
    return 0

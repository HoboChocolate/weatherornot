#!/usr/bin/env python3
"""
Weather Or Not - an alarm clock that wakes you earlier only when it snowed.

Desktop version for Linux (built and tested against Linux Mint). Standard
library only: no pip install, no API key.

    ./weatherornot.py              start the app
    ./weatherornot.py --check-now  ask the weather service once and print
    ./weatherornot.py --selftest   run the decision rules against sample data

Idea: Ryan. Project direction: Randolph J Johnson. Code: Claude.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import threading
import traceback
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core import __version__, alarmsound, config, geocode, scheduler
from core.decide import CM_PER_INCH, Thresholds, decide
from core.weather import WeatherError, get_provider

DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def clock(when: datetime) -> str:
    """'6:30 am' - portable, unlike strftime's glibc-only %-I."""
    hour = when.hour % 12 or 12
    return "%d:%02d %s" % (hour, when.minute, "am" if when.hour < 12 else "pm")


def clock_with_day(when: datetime) -> str:
    return when.strftime("%a %b %d, ") + clock(when)


# ---------------------------------------------------------------------------
# The part that does the work, with no GUI attached
# ---------------------------------------------------------------------------

def thresholds_from(settings: config.Settings) -> Thresholds:
    return Thresholds(
        snow_cm=max(0.05, settings.snow_threshold_inches * CM_PER_INCH),
        ice_triggers_alone=settings.ice_triggers_alone,
        wake_early_on_data_failure=settings.wake_early_on_data_failure,
        moderate_bonus_minutes=10 if settings.scale_with_severity else 0,
        heavy_bonus_minutes=20 if settings.scale_with_severity else 0,
    )


def run_check(settings: config.Settings, plan: scheduler.Plan):
    """Fetch weather and decide. Never raises; returns a Decision."""
    try:
        provider = get_provider(settings.provider)
        samples = provider.fetch(
            settings.latitude,
            settings.longitude,
            past_hours=18,
            forecast_hours=18,
        )
        return decide(
            samples,
            window_start=plan.window_start,
            window_end=plan.early_at,
            thresholds=thresholds_from(settings),
            data_ok=True,
        )
    except WeatherError as exc:
        result = decide([], plan.window_start, plan.early_at,
                        thresholds_from(settings), data_ok=False)
        result.reasons = [str(exc)]
        return result
    except Exception as exc:  # a provider shape change shouldn't kill the alarm
        result = decide([], plan.window_start, plan.early_at,
                        thresholds_from(settings), data_ok=False)
        result.reasons = ["Unexpected problem reading the forecast: %s" % exc]
        return result


def log_decision(decision, plan: scheduler.Plan) -> None:
    """Append one line of JSON so you can see why it woke you."""
    entry = decision.as_dict()
    entry["checked_at"] = datetime.now().isoformat(timespec="seconds")
    entry["normal_alarm"] = plan.normal_at.isoformat(timespec="minutes")
    entry["early_alarm"] = plan.early_at.isoformat(timespec="minutes")
    try:
        os.makedirs(config.config_dir(), exist_ok=True)
        with open(config.log_path(), "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
    except OSError:
        pass


def describe(decision, settings: config.Settings) -> str:
    """Human-readable decision, in the units the user picked."""
    lines = [decision.headline]
    for reason in decision.reasons:
        if settings.units == "metric":
            lines.append("  - " + reason)
        else:
            lines.append("  - " + _to_imperial_text(reason))
    if decision.trigger and decision.extra_minutes:
        lines.append("  - Severity %s: %d extra minutes."
                     % (decision.severity, decision.extra_minutes))
    return "\n".join(lines)


def _to_imperial_text(reason: str) -> str:
    """Drop the metric half of '2.5 cm (1.0")' for imperial display.

    '2.5 cm (1.0") of new snow'  ->  '1.0" of new snow'
    'deepened by 2.7 cm (1.1")'  ->  'deepened by 1.1"'
    """
    for marker in (" cm (", " C ("):
        if marker not in reason:
            continue
        head, _, tail = reason.partition(marker)
        number, _, rest = tail.partition(")")
        # head ends with the metric number; anything before it is real wording.
        parts = head.rsplit(" ", 1)
        prefix = parts[0] if len(parts) == 2 else ""
        joined = (prefix + " " + number + rest) if prefix else (number + rest)
        reason = joined.strip()
    return reason


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

def start_gui() -> int:
    try:
        import tkinter as tk
        from tkinter import messagebox, ttk
    except ImportError:
        sys.stderr.write(
            "Tkinter isn't installed. On Linux Mint / Ubuntu:\n"
            "    sudo apt install python3-tk\n"
        )
        return 1

    class App(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title("Weather Or Not")
            self.geometry("580x680")
            self.minsize(500, 560)

            self.settings = config.load()
            self.alarm = alarmsound.Alarm()
            # The bell must be rung on the main thread, so the worker only
            # posts a request and _drain_results does the ringing.
            self.alarm.set_fallback_bell(lambda: self.results.put(("bell",)))
            self.results: "queue.Queue" = queue.Queue()
            self.watcher = scheduler.SuspendWatcher()

            self.plan = None
            self.decision = None
            self.decision_for = None
            self.last_check_at = None
            self.checking = False
            self.fired_for = None
            self.snooze_until = None
            self.ring_window = None
            self.geo_results = []

            self._build()
            self._load_into_widgets()
            self.protocol("WM_DELETE_WINDOW", self._on_close)
            self.after(500, self._tick)

        # -- layout ------------------------------------------------------
        def _build(self):
            outer = ttk.Frame(self, padding=14)
            outer.pack(fill="both", expand=True)

            header = ttk.Frame(outer)
            header.pack(fill="x", pady=(0, 10))
            ttk.Label(header, text="Weather Or Not",
                      font=("TkDefaultFont", 17, "bold")).pack(side="left")
            self.var_enabled = tk.BooleanVar(value=True)
            ttk.Checkbutton(header, text="Armed", variable=self.var_enabled,
                            command=self._on_arm_toggle).pack(side="right")

            notebook = ttk.Notebook(outer)
            notebook.pack(fill="both", expand=True)
            alarm_tab = ttk.Frame(notebook, padding=12)
            rules_tab = ttk.Frame(notebook, padding=12)
            notebook.add(alarm_tab, text="Alarm")
            notebook.add(rules_tab, text="Snow rules")

            # --- Alarm tab ---
            grid = ttk.Frame(alarm_tab)
            grid.pack(fill="x")
            grid.columnconfigure(1, weight=1)

            ttk.Label(grid, text="Normal wake-up time").grid(row=0, column=0, sticky="w", pady=4)
            self.var_normal = tk.StringVar()
            ttk.Entry(grid, textvariable=self.var_normal, width=8).grid(row=0, column=1, sticky="w", pady=4)

            ttk.Label(grid, text="Wake earlier by (minutes)").grid(row=1, column=0, sticky="w", pady=4)
            self.var_offset = tk.IntVar()
            ttk.Spinbox(grid, from_=5, to=180, increment=5, width=6,
                        textvariable=self.var_offset).grid(row=1, column=1, sticky="w", pady=4)

            ttk.Label(grid, text="Days").grid(row=2, column=0, sticky="nw", pady=4)
            days_frame = ttk.Frame(grid)
            days_frame.grid(row=2, column=1, sticky="w", pady=4)
            self.day_vars = []
            for index, name in enumerate(DAY_NAMES):
                var = tk.BooleanVar()
                self.day_vars.append(var)
                ttk.Checkbutton(days_frame, text=name, variable=var).grid(
                    row=0 if index < 4 else 1, column=index % 4, sticky="w", padx=(0, 6))

            ttk.Separator(alarm_tab).pack(fill="x", pady=10)

            location = ttk.Frame(alarm_tab)
            location.pack(fill="x")
            location.columnconfigure(0, weight=1)
            ttk.Label(location, text="Location").grid(row=0, column=0, sticky="w")
            self.var_place = tk.StringVar()
            ttk.Entry(location, textvariable=self.var_place).grid(row=1, column=0, sticky="ew", pady=4)
            ttk.Button(location, text="Look up", command=self._lookup_place).grid(
                row=1, column=1, padx=(6, 0), pady=4)
            self.lbl_coords = ttk.Label(location, text="", foreground="#666")
            self.lbl_coords.grid(row=2, column=0, columnspan=2, sticky="w")

            # --- Snow rules tab ---
            rules = ttk.Frame(rules_tab)
            rules.pack(fill="x")
            rules.columnconfigure(1, weight=1)

            ttk.Label(rules, text="New snow that counts (inches)").grid(row=0, column=0, sticky="w", pady=4)
            self.var_snow = tk.DoubleVar()
            ttk.Spinbox(rules, from_=0.1, to=12.0, increment=0.1, width=6,
                        textvariable=self.var_snow).grid(row=0, column=1, sticky="w", pady=4)

            self.var_ice = tk.BooleanVar()
            ttk.Checkbutton(rules, text="Freezing rain or ice is enough on its own",
                            variable=self.var_ice).grid(row=1, column=0, columnspan=2, sticky="w", pady=4)

            self.var_scale = tk.BooleanVar()
            ttk.Checkbutton(rules, text="Add more time when it's heavier (up to 20 min)",
                            variable=self.var_scale).grid(row=2, column=0, columnspan=2, sticky="w", pady=4)

            self.var_failsafe = tk.BooleanVar()
            ttk.Checkbutton(rules, text="If the forecast can't be reached, wake me early anyway",
                            variable=self.var_failsafe).grid(row=3, column=0, columnspan=2, sticky="w", pady=4)

            ttk.Label(rules, text="Check the forecast this long before (minutes)").grid(
                row=4, column=0, sticky="w", pady=4)
            self.var_lead = tk.IntVar()
            ttk.Spinbox(rules, from_=15, to=480, increment=15, width=6,
                        textvariable=self.var_lead).grid(row=4, column=1, sticky="w", pady=4)

            ttk.Label(rules, text="Units").grid(row=5, column=0, sticky="w", pady=4)
            self.var_units = tk.StringVar()
            ttk.Combobox(rules, textvariable=self.var_units, width=10, state="readonly",
                         values=("imperial", "metric")).grid(row=5, column=1, sticky="w", pady=4)

            # --- status + buttons (always visible) ---
            status = ttk.LabelFrame(outer, text="Status", padding=10)
            status.pack(fill="both", expand=True, pady=(12, 0))
            self.lbl_next = ttk.Label(status, text="", font=("TkDefaultFont", 11, "bold"))
            self.lbl_next.pack(anchor="w")
            self.lbl_check = ttk.Label(status, text="", foreground="#666")
            self.lbl_check.pack(anchor="w", pady=(2, 8))
            self.txt_decision = tk.Text(status, height=7, wrap="word", relief="flat",
                                        background=self.cget("background"))
            self.txt_decision.pack(fill="both", expand=True)
            self.txt_decision.configure(state="disabled")

            buttons = ttk.Frame(outer)
            buttons.pack(fill="x", pady=(12, 0))
            ttk.Button(buttons, text="Save", command=self._save).pack(side="left")
            ttk.Button(buttons, text="Check now", command=self._manual_check).pack(side="left", padx=6)
            ttk.Button(buttons, text="Test sound", command=self._test_sound).pack(side="left")
            ttk.Button(buttons, text="Quit", command=self._on_close).pack(side="right")

            self.messagebox = messagebox
            self.tk_module = tk
            self.ttk_module = ttk

        # -- settings <-> widgets ---------------------------------------
        def _load_into_widgets(self):
            s = self.settings
            self.var_enabled.set(s.enabled)
            self.var_normal.set(s.normal_alarm)
            self.var_offset.set(s.early_offset_minutes)
            for index, var in enumerate(self.day_vars):
                var.set(index in (s.days or []))
            self.var_place.set(s.location_label)
            self.var_snow.set(s.snow_threshold_inches)
            self.var_ice.set(s.ice_triggers_alone)
            self.var_scale.set(s.scale_with_severity)
            self.var_failsafe.set(s.wake_early_on_data_failure)
            self.var_lead.set(s.check_lead_minutes)
            self.var_units.set(s.units)
            self._show_coords()

        def _show_coords(self):
            self.lbl_coords.configure(
                text="%.4f, %.4f" % (self.settings.latitude, self.settings.longitude))

        def _collect(self) -> bool:
            s = self.settings
            try:
                parsed = scheduler.parse_hhmm(self.var_normal.get())
                s.normal_alarm = "%02d:%02d" % (parsed.hour, parsed.minute)
                self.var_normal.set(s.normal_alarm)
                s.early_offset_minutes = max(5, int(self.var_offset.get()))
                s.snow_threshold_inches = max(0.05, float(self.var_snow.get()))
                s.check_lead_minutes = max(15, int(self.var_lead.get()))
            except (ValueError, TypeError):
                self.messagebox.showerror("Weather Or Not",
                                          "Those numbers didn't make sense - have another look.")
                return False
            s.enabled = bool(self.var_enabled.get())
            s.days = [i for i, var in enumerate(self.day_vars) if var.get()]
            s.location_label = self.var_place.get().strip() or s.location_label
            s.ice_triggers_alone = bool(self.var_ice.get())
            s.scale_with_severity = bool(self.var_scale.get())
            s.wake_early_on_data_failure = bool(self.var_failsafe.get())
            s.units = self.var_units.get() or "imperial"
            return True

        def _save(self):
            if not self._collect():
                return
            error = config.save(self.settings)
            if error:
                self.messagebox.showerror("Weather Or Not", "Couldn't save settings:\n%s" % error)
                return
            self.plan = None          # rebuild against the new settings
            self.decision = None
            self.decision_for = None
            self.last_check_at = None
            self._set_decision_text("Settings saved. Waiting for the next check.")

        def _on_arm_toggle(self):
            self.settings.enabled = bool(self.var_enabled.get())
            config.save(self.settings)

        # -- location ----------------------------------------------------
        def _lookup_place(self):
            name = self.var_place.get().strip()
            if not name:
                return
            self._set_decision_text("Looking up %s ..." % name)

            def work():
                try:
                    self.results.put(("geo", geocode.search(name)))
                except WeatherError as exc:
                    self.results.put(("geo_error", str(exc)))
                except Exception as exc:
                    self.results.put(("geo_error", str(exc)))

            threading.Thread(target=work, daemon=True).start()

        def _choose_place(self, options):
            if len(options) == 1:
                self._apply_place(options[0])
                return
            top = self.tk_module.Toplevel(self)
            top.title("Which one?")
            top.transient(self)
            frame = self.ttk_module.Frame(top, padding=12)
            frame.pack(fill="both", expand=True)
            self.ttk_module.Label(frame, text="Pick your location:").pack(anchor="w", pady=(0, 6))
            listbox = self.tk_module.Listbox(frame, height=min(8, len(options)), width=42)
            for label, _, _ in options:
                listbox.insert("end", label)
            listbox.selection_set(0)
            listbox.pack(fill="both", expand=True)

            def accept():
                selection = listbox.curselection()
                if selection:
                    self._apply_place(options[selection[0]])
                top.destroy()

            self.ttk_module.Button(frame, text="Use this one", command=accept).pack(pady=(8, 0))

        def _apply_place(self, option):
            label, latitude, longitude = option
            self.settings.location_label = label
            self.settings.latitude = latitude
            self.settings.longitude = longitude
            self.var_place.set(label)
            self._show_coords()
            config.save(self.settings)
            self.decision = None
            self.decision_for = None
            self.last_check_at = None
            self._set_decision_text("Location set to %s." % label)

        # -- checking ----------------------------------------------------
        def _manual_check(self):
            if not self._collect():
                return
            plan = self._current_plan(datetime.now())
            self._start_check(plan, manual=True)

        def _start_check(self, plan, manual=False):
            if self.checking:
                return
            self.checking = True
            self.last_check_at = datetime.now()
            self._set_decision_text("Checking the forecast ...")

            def work():
                try:
                    result = run_check(self.settings, plan)
                except BaseException as exc:  # never leave self.checking stuck
                    result = decide([], plan.window_start, plan.early_at,
                                    thresholds_from(self.settings), data_ok=False)
                    result.reasons = ["Check failed: %s" % exc]
                self.results.put(("decision", result, plan, manual))

            threading.Thread(target=work, daemon=True).start()

        def _drain_results(self):
            while True:
                try:
                    message = self.results.get_nowait()
                except queue.Empty:
                    return
                kind = message[0]
                if kind == "decision":
                    _, result, plan, manual = message
                    self.checking = False
                    self.decision = result
                    self.decision_for = plan.normal_at
                    log_decision(result, plan)
                    self._set_decision_text(describe(result, self.settings))
                elif kind == "geo":
                    self.geo_results = message[1]
                    self._choose_place(message[1])
                elif kind == "geo_error":
                    self._set_decision_text("Location lookup failed: %s" % message[1])
                elif kind == "bell":
                    self.bell()

        # -- the clock ---------------------------------------------------
        def _current_plan(self, now):
            grace = timedelta(minutes=self.settings.missed_alarm_grace_minutes)
            if self.plan is None or now > self.plan.normal_at + grace:
                self.plan = scheduler.build_plan(self.settings, now)
                self.decision = None
                self.decision_for = None
                self.last_check_at = None
                self.fired_for = None
            return self.plan

        def _target_wake(self, plan):
            if self.decision and self.decision.trigger and self.decision_for == plan.normal_at:
                return plan.early_at - timedelta(minutes=self.decision.extra_minutes)
            return plan.normal_at

        def _tick(self):
            try:
                self._drain_results()
                now = datetime.now()

                gap = self.watcher.tick(now)
                if gap and gap > timedelta(minutes=2):
                    self._set_decision_text(
                        "The machine was asleep or busy for about %d minutes - "
                        "catching up." % int(gap.total_seconds() // 60))

                if not self.settings.enabled:
                    self.lbl_next.configure(text="Disarmed - no alarm will ring.")
                    self.lbl_check.configure(text="")
                    return

                plan = self._current_plan(now)
                if not plan.on_duty:
                    self.lbl_next.configure(text="No days selected - nothing scheduled.")
                    self.lbl_check.configure(text="")
                    return

                target = self._target_wake(plan)
                grace = timedelta(minutes=self.settings.missed_alarm_grace_minutes)

                self.lbl_next.configure(text="Next alarm: %s" % clock_with_day(target))
                if self.decision and self.decision_for == plan.normal_at:
                    detail = ("Snow day - early alarm armed"
                              if self.decision.trigger else "Clear - normal alarm")
                else:
                    detail = "Forecast check at %s" % clock(plan.first_check_at)
                self.lbl_check.configure(
                    text="%s  |  normal %s, earliest %s"
                         % (detail,
                            clock(plan.normal_at),
                            clock(plan.early_at - timedelta(minutes=20))))

                # time to look at the weather?
                if plan.first_check_at <= now < plan.early_at and not self.checking:
                    due = (self.last_check_at is None or
                           now - self.last_check_at >=
                           timedelta(minutes=max(5, self.settings.recheck_every_minutes)))
                    if due or self.decision_for != plan.normal_at:
                        self._start_check(plan)

                # time to ring?
                if self.snooze_until and now >= self.snooze_until:
                    self.snooze_until = None
                    self._ring(plan, snoozed=True)
                elif self.fired_for != target and target <= now <= target + grace:
                    self.fired_for = target
                    self._ring(plan)
            except Exception:
                traceback.print_exc()
            finally:
                self.after(1000, self._tick)

        # -- ringing -----------------------------------------------------
        def _ring(self, plan, snoozed=False):
            self.alarm.start()
            if self.ring_window is not None and self.ring_window.winfo_exists():
                self.ring_window.lift()
                return

            tk, ttk = self.tk_module, self.ttk_module
            top = tk.Toplevel(self)
            self.ring_window = top
            top.title("Wake up")
            top.geometry("460x300")
            top.attributes("-topmost", True)
            top.protocol("WM_DELETE_WINDOW", lambda: self._dismiss())

            frame = ttk.Frame(top, padding=18)
            frame.pack(fill="both", expand=True)
            early = self.decision is not None and self.decision.trigger
            ttk.Label(frame,
                      text="Snow day - up early" if early else "Good morning",
                      font=("TkDefaultFont", 20, "bold")).pack(anchor="w")
            ttk.Label(frame, text=clock(datetime.now()),
                      font=("TkDefaultFont", 15)).pack(anchor="w", pady=(2, 10))

            body = self.decision.headline if self.decision else "Your alarm."
            if self.decision and self.decision.reasons:
                body += "\n" + "\n".join(
                    "- " + (_to_imperial_text(r) if self.settings.units != "metric" else r)
                    for r in self.decision.reasons)
            if early:
                body += "\n\nNormal alarm was %s." % clock(plan.normal_at)
            message = tk.Message(frame, text=body, width=400, justify="left")
            message.pack(anchor="w", fill="both", expand=True)

            row = ttk.Frame(frame)
            row.pack(fill="x", pady=(10, 0))
            ttk.Button(row, text="Snooze %d min" % self.settings.snooze_minutes,
                       command=self._snooze).pack(side="left")
            ttk.Button(row, text="I'm up", command=self._dismiss).pack(side="right")

        def _snooze(self):
            self.alarm.stop()
            self.snooze_until = datetime.now() + timedelta(minutes=self.settings.snooze_minutes)
            if self.ring_window is not None and self.ring_window.winfo_exists():
                self.ring_window.destroy()
            self.ring_window = None

        def _dismiss(self):
            self.alarm.stop()
            self.snooze_until = None
            if self.ring_window is not None and self.ring_window.winfo_exists():
                self.ring_window.destroy()
            self.ring_window = None

        def _test_sound(self):
            if self.alarm.ringing:
                self.alarm.stop()
                return
            self.alarm.start()
            self.after(3000, self.alarm.stop)

        # -- misc --------------------------------------------------------
        def _set_decision_text(self, text):
            self.txt_decision.configure(state="normal")
            self.txt_decision.delete("1.0", "end")
            self.txt_decision.insert("1.0", text)
            self.txt_decision.configure(state="disabled")

        def _on_close(self):
            self.alarm.stop()
            self.destroy()

    App().mainloop()
    return 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def cli_check(settings) -> int:
    plan = scheduler.build_plan(settings, datetime.now())
    print("Location:      %s (%.4f, %.4f)"
          % (settings.location_label, settings.latitude, settings.longitude))
    print("Normal alarm:  %s" % plan.normal_at.strftime("%a %Y-%m-%d %H:%M"))
    print("Early alarm:   %s" % plan.early_at.strftime("%a %Y-%m-%d %H:%M"))
    print("Window:        %s -> %s"
          % (plan.window_start.strftime("%a %H:%M"), plan.early_at.strftime("%a %H:%M")))
    print("Provider:      %s\n" % settings.provider)
    result = run_check(settings, plan)
    print(describe(result, settings))
    print("\nRaw: %s" % json.dumps(result.as_dict(), indent=2))
    return 0 if result.data_ok else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="weatherornot",
        description="An alarm clock that wakes you earlier only when it snowed.")
    parser.add_argument("--check-now", action="store_true",
                        help="fetch the forecast once, print the decision, and exit")
    parser.add_argument("--selftest", action="store_true",
                        help="run the decision rules against built-in sample data")
    parser.add_argument("--config", action="store_true",
                        help="print where settings and logs live")
    parser.add_argument("--version", action="version", version="Weather Or Not %s" % __version__)
    args = parser.parse_args(argv)

    if args.config:
        print("settings: %s" % config.config_path())
        print("log:      %s" % config.log_path())
        return 0

    if args.selftest:
        import tests.test_decide as suite
        return suite.run()

    settings = config.load()
    if args.check_now:
        return cli_check(settings)
    return start_gui()


if __name__ == "__main__":
    sys.exit(main())

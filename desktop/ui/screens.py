"""
The five screens: Alarm, Timer, Stopwatch, World Clock, Settings.

Laid out for a phone-shaped window, because this is the blueprint for the
Android and iOS builds - same screens, same order in the tab bar, same
controls, so porting is a translation rather than a redesign.
"""

from __future__ import annotations

import tkinter as tk
from datetime import date, datetime, timedelta
from typing import List, Optional

from core.alarms import SNOOZE_CHOICES, Alarm, WEEKDAYS, WEEKEND
from core.alarmsound import FADE_CHOICES, TONE_ORDER, fade_label, tone_label
from core.timers import TIMER_PRESETS, format_duration
from core.worldclock import search_cities

from . import icons
from .theme import Style
from .weatherart import WeatherArt
from .widgets import (Chip, CircleButton, DayPicker, DurationPicker,
                      MonthCalendar, ProgressRing, RoundButton, ScrollArea,
                      SegmentedControl, Slider, Switch, TimePicker,
                      make_entry, make_frame, make_label)


def clock_text(when: datetime, twenty_four: bool = False) -> str:
    if twenty_four:
        return "%02d:%02d" % (when.hour, when.minute)
    return "%d:%02d" % (when.hour % 12 or 12, when.minute)


def meridiem(when: datetime) -> str:
    return "AM" if when.hour < 12 else "PM"


class Screen(tk.Frame):
    """Base class: knows the app, restyles itself, gets ticked once a second."""

    key = ""
    title = ""

    def __init__(self, parent, app):
        self.app = app
        self.style: Style = app.style
        super().__init__(parent, bg=self.style.p.bg, highlightthickness=0, bd=0)
        self._role = "bg"
        self.build()

    def build(self) -> None:
        pass

    def on_show(self) -> None:
        pass

    def on_tick(self, now: datetime) -> None:
        pass

    def set_style(self, style: Style) -> None:
        self.style = style
        try:
            self.configure(bg=style.p.bg)
        except tk.TclError:
            pass


# ==========================================================================
# Alarm screen
# ==========================================================================

class AlarmScreen(Screen):
    key = "alarm"
    title = "Alarm"

    def build(self) -> None:
        self.editing: Optional[Alarm] = None
        self._row_widgets: List[tk.Widget] = []

        self.list_view = make_frame(self, self.style, "bg")
        self.editor_view = make_frame(self, self.style, "bg")
        self._build_list()
        self._build_editor()
        self.show_list()

    # -- list ------------------------------------------------------------
    def _build_list(self) -> None:
        style = self.style
        self.scroll = ScrollArea(self.list_view, style)
        self.scroll.pack(fill="both", expand=True)
        body = self.scroll.body

        self.status_card = make_frame(body, style, "surface")
        self.status_card.pack(fill="x", padx=14, pady=(10, 8))
        inner = make_frame(self.status_card, style, "surface")
        inner.pack(fill="x", padx=14, pady=12)

        self.next_time = make_label(inner, style, "--:--", bg_role="surface",
                                    font=style.f.display(40))
        self.next_time.pack(anchor="w")
        self.next_label = make_label(inner, style, "No alarms set",
                                     fg_role="text_dim", bg_role="surface",
                                     font=style.f.body(12))
        self.next_label.pack(anchor="w")
        self.status_text = make_label(inner, style, "", fg_role="accent",
                                      bg_role="surface", font=style.f.heading(11))
        self.status_text.pack(anchor="w", pady=(6, 0))
        self.reason_text = make_label(inner, style, "", fg_role="text_dim",
                                      bg_role="surface", font=style.f.small(10),
                                      justify="left", wraplength=280)
        self.reason_text.pack(anchor="w", pady=(2, 0))

        header = make_frame(body, style, "bg")
        header.pack(fill="x", padx=14, pady=(8, 4))
        make_label(header, style, "Alarms", fg_role="text_dim",
                   font=self.style.f.heading(11)).pack(side="left")
        RoundButton(header, style, text="New", icon="plus", kind="tonal",
                    width=86, height=32, bg="bg",
                    command=self.add_alarm).pack(side="right")

        self.rows = make_frame(body, style, "bg")
        self.rows.pack(fill="x", padx=14)

        art_wrap = make_frame(body, style, "bg")
        art_wrap.pack(fill="x", padx=14, pady=(12, 14))
        self.art = WeatherArt(art_wrap, style, width=330, height=118,
                              animate=self.app.settings.animate_weather)
        self.art.pack(fill="x")

    def refresh_rows(self) -> None:
        for widget in self._row_widgets:
            widget.destroy()
        self._row_widgets = []

        style = self.style
        alarms = self.app.engine.alarms.sorted()
        if not alarms:
            empty = make_label(self.rows, style,
                               "No alarms yet. Tap New to add one.",
                               fg_role="text_faint", font=style.f.body(11))
            empty.pack(anchor="w", pady=10)
            self._row_widgets.append(empty)
            return

        for alarm in alarms:
            row = make_frame(self.rows, style, "surface")
            row.pack(fill="x", pady=4)
            self._row_widgets.append(row)

            pad = make_frame(row, style, "surface")
            pad.pack(fill="x", padx=14, pady=10)

            left = make_frame(pad, style, "surface")
            left.pack(side="left", fill="both", expand=True)

            time_row = make_frame(left, style, "surface")
            time_row.pack(anchor="w")
            fg = "text" if alarm.enabled else "text_faint"
            big = make_label(time_row, style,
                             alarm.time_text(self.app.settings.twenty_four_hour),
                             fg_role=fg, bg_role="surface",
                             font=style.f.display(28))
            big.pack(side="left")
            if not self.app.settings.twenty_four_hour:
                make_label(time_row, style, " " + alarm.meridiem(),
                           fg_role="text_dim" if alarm.enabled else "text_faint",
                           bg_role="surface",
                           font=style.f.body(12)).pack(side="left", pady=(10, 0))

            detail = "%s  -  %s" % (alarm.label, alarm.schedule_text())
            make_label(left, style, detail,
                       fg_role="text_dim" if alarm.enabled else "text_faint",
                       bg_role="surface", font=style.f.small(10)).pack(anchor="w")

            if alarm.snow_aware:
                flag = make_frame(left, style, "surface")
                flag.pack(anchor="w", pady=(3, 0))
                mark = tk.Canvas(flag, width=14, height=14, bd=0,
                                 highlightthickness=0, bg=style.p.surface)
                mark._role = "surface"
                mark.pack(side="left")
                icons.draw(mark, "snowflake", 7, 7, 13, style.p.accent, width=1)
                make_label(flag, style,
                           " up to %d min early on a snow day"
                           % alarm.early_offset_minutes,
                           fg_role="accent", bg_role="surface",
                           font=style.f.tiny(9)).pack(side="left")

            switch = Switch(pad, style, value=alarm.enabled, bg="surface",
                            command=lambda value, a=alarm: self._toggle(a, value))
            switch.pack(side="right", padx=(8, 0))

            for target in (row, pad, left, big):
                target.bind("<Button-1>", lambda e, a=alarm: self.edit_alarm(a))

    def _toggle(self, alarm: Alarm, value: bool) -> None:
        alarm.enabled = value
        self.app.engine.invalidate()
        self.app.persist()
        self.refresh_rows()

    def add_alarm(self) -> None:
        alarm = Alarm(label="Alarm", hour=7, minute=0, days=list(WEEKDAYS))
        self.app.engine.alarms.add(alarm)
        self.app.persist()
        self.edit_alarm(alarm)

    # -- editor ------------------------------------------------------------
    def _build_editor(self) -> None:
        style = self.style
        bar = make_frame(self.editor_view, style, "bg")
        bar.pack(fill="x", padx=12, pady=(10, 4))
        RoundButton(bar, style, text="Back", kind="ghost", width=64, height=32,
                    bg="bg", command=self.show_list).pack(side="left")
        self.editor_title = make_label(bar, style, "Edit alarm",
                                       font=style.f.heading(13), anchor="center")
        self.editor_title.pack(side="left", expand=True)
        RoundButton(bar, style, text="Delete", kind="ghost", width=70, height=32,
                    bg="bg", command=self.delete_alarm).pack(side="right")

        self.editor_scroll = ScrollArea(self.editor_view, style)
        self.editor_scroll.pack(fill="both", expand=True)
        body = self.editor_scroll.body

        self.picker = TimePicker(body, style, bg="bg", width=330, height=150,
                                 command=self._on_time_change)
        self.picker.pack(fill="x", padx=14, pady=(4, 8))

        name_card = make_frame(body, style, "surface")
        name_card.pack(fill="x", padx=14, pady=4)
        name_inner = make_frame(name_card, style, "surface")
        name_inner.pack(fill="x", padx=14, pady=10)
        make_label(name_inner, style, "Label", fg_role="text_dim",
                   bg_role="surface", font=style.f.small(10)).pack(anchor="w")
        self.label_var = tk.StringVar()
        entry = make_entry(name_inner, style, textvariable=self.label_var)
        entry.pack(fill="x", pady=(4, 0))
        self.label_var.trace_add("write", lambda *a: self._on_label_change())

        repeat_card = make_frame(body, style, "surface")
        repeat_card.pack(fill="x", padx=14, pady=4)
        repeat_inner = make_frame(repeat_card, style, "surface")
        repeat_inner.pack(fill="x", padx=14, pady=10)
        make_label(repeat_inner, style, "Repeat", fg_role="text_dim",
                   bg_role="surface", font=style.f.small(10)).pack(anchor="w")
        self.day_picker = DayPicker(repeat_inner, style, bg="surface",
                                    width=300, height=44,
                                    command=self._on_day_toggle)
        self.day_picker.pack(fill="x", pady=(4, 6))
        quick = make_frame(repeat_inner, style, "surface")
        quick.pack(fill="x")
        for text, days in (("Mon-Fri", WEEKDAYS), ("Weekends", WEEKEND),
                           ("Every day", list(range(7))), ("None", [])):
            Chip(quick, style, text, bg="surface", width=74, height=28,
                 command=lambda d=days: self._set_days(d)).pack(side="left", padx=(0, 5))

        cal_card = make_frame(body, style, "surface")
        cal_card.pack(fill="x", padx=14, pady=4)
        cal_inner = make_frame(cal_card, style, "surface")
        cal_inner.pack(fill="x", padx=14, pady=10)
        make_label(cal_inner, style, "Specific dates", fg_role="text_dim",
                   bg_role="surface", font=style.f.small(10)).pack(anchor="w")
        make_label(cal_inner, style,
                   "Tap a day for a one-off, on top of the repeat above.",
                   fg_role="text_faint", bg_role="surface",
                   font=style.f.tiny(9)).pack(anchor="w", pady=(0, 4))
        self.calendar = MonthCalendar(cal_inner, style, bg="surface",
                                      width=300, height=240,
                                      on_toggle=self._on_date_toggle)
        self.calendar.pack(fill="x")

        snow_card = make_frame(body, style, "surface")
        snow_card.pack(fill="x", padx=14, pady=4)
        snow_inner = make_frame(snow_card, style, "surface")
        snow_inner.pack(fill="x", padx=14, pady=10)

        snow_row = make_frame(snow_inner, style, "surface")
        snow_row.pack(fill="x")
        make_label(snow_row, style, "Wake early when it snows",
                   bg_role="surface", font=style.f.body(12)).pack(side="left")
        self.snow_switch = Switch(snow_row, style, bg="surface",
                                  command=self._on_snow_toggle)
        self.snow_switch.pack(side="right")

        self.offset_label = make_label(snow_inner, style, "",
                                       fg_role="text_dim", bg_role="surface",
                                       font=style.f.small(10))
        self.offset_label.pack(anchor="w", pady=(8, 0))
        self.offset_slider = Slider(snow_inner, style, minimum=5, maximum=120,
                                    value=30, step=5, bg="surface",
                                    width=300, height=38,
                                    command=self._on_offset_change)
        self.offset_slider.pack(fill="x")

        sound_card = make_frame(body, style, "surface")
        sound_card.pack(fill="x", padx=14, pady=4)
        sound_inner = make_frame(sound_card, style, "surface")
        sound_inner.pack(fill="x", padx=14, pady=10)

        make_label(sound_inner, style, "Sound", fg_role="text_dim",
                   bg_role="surface", font=style.f.small(10)).pack(anchor="w")
        make_label(sound_inner, style, "Tap to hear it.", fg_role="text_faint",
                   bg_role="surface",
                   font=style.f.tiny(9)).pack(anchor="w", pady=(0, 4))
        self.tone_chips = {}
        tone_row = make_frame(sound_inner, style, "surface")
        tone_row.pack(fill="x")
        for index, key in enumerate(TONE_ORDER):
            if index and index % 3 == 0:
                tone_row = make_frame(sound_inner, style, "surface")
                tone_row.pack(fill="x", pady=(5, 0))
            chip = Chip(tone_row, style, tone_label(key), bg="surface",
                        width=94, height=32,
                        command=lambda k=key: self._on_tone(k))
            chip.pack(side="left", padx=(0, 5))
            self.tone_chips[key] = chip

        make_label(sound_inner, style, "Snooze", fg_role="text_dim",
                   bg_role="surface",
                   font=style.f.small(10)).pack(anchor="w", pady=(12, 4))
        self.snooze_control = SegmentedControl(
            sound_inner, style, ["%d min" % m for m in SNOOZE_CHOICES],
            bg="surface", width=300, height=34,
            command=self._on_snooze_change)
        self.snooze_control.pack(fill="x")

        make_frame(body, style, "bg").pack(fill="x", pady=8)

    # -- editor plumbing -----------------------------------------------------
    def edit_alarm(self, alarm: Alarm) -> None:
        self.editing = alarm
        self.editor_title.configure(text=alarm.label or "Alarm")
        self.picker.set_twenty_four_hour(self.app.settings.twenty_four_hour)
        self.picker.set_time(alarm.hour, alarm.minute)
        self.label_var.set(alarm.label)
        self.day_picker.set_days(alarm.days)
        self.calendar.set_selected(alarm.dates)
        self.snow_switch.set_value(alarm.snow_aware, animate=False)
        self.offset_slider.set_value(alarm.early_offset_minutes)
        self.snooze_control.set_value("%d min" % alarm.snooze_minutes)
        for key, chip in self.tone_chips.items():
            chip.set_selected(key == alarm.sound)
        self._refresh_slider_labels()
        self.list_view.pack_forget()
        self.editor_view.pack(fill="both", expand=True)
        self.editor_scroll.to_top()

    def show_list(self) -> None:
        self.editing = None
        self.editor_view.pack_forget()
        self.list_view.pack(fill="both", expand=True)
        self.refresh_rows()

    def delete_alarm(self) -> None:
        if self.editing is None:
            self.show_list()
            return
        self.app.engine.alarms.remove(self.editing.id)
        self.app.engine.invalidate()
        self.app.persist()
        self.show_list()

    def _refresh_slider_labels(self) -> None:
        if self.editing is None:
            return
        self.offset_label.configure(
            text="Wake %d minutes early on a snow day"
                 % self.editing.early_offset_minutes)

    def _changed(self) -> None:
        self.app.engine.invalidate()
        self.app.persist()

    def _on_time_change(self, hour: int, minute: int) -> None:
        if self.editing is None:
            return
        self.editing.hour, self.editing.minute = hour, minute
        self._changed()

    def _on_label_change(self) -> None:
        if self.editing is None:
            return
        self.editing.label = self.label_var.get() or "Alarm"
        self.editor_title.configure(text=self.editing.label)
        self.app.persist()

    def _on_day_toggle(self, weekday: int, now_on: bool) -> None:
        if self.editing is None:
            return
        if now_on:
            if weekday not in self.editing.days:
                self.editing.days.append(weekday)
                self.editing.days.sort()
        else:
            if weekday in self.editing.days:
                self.editing.days.remove(weekday)
        self._changed()

    def _set_days(self, days) -> None:
        if self.editing is None:
            return
        self.editing.days = sorted(days)
        self.day_picker.set_days(self.editing.days)
        self._changed()

    def _on_date_toggle(self, day: date) -> None:
        if self.editing is None:
            return
        iso = day.isoformat()
        if iso in self.editing.dates:
            self.editing.dates.remove(iso)
        else:
            self.editing.dates.append(iso)
            self.editing.dates.sort()
        self._changed()

    def _on_snow_toggle(self, value: bool) -> None:
        if self.editing is None:
            return
        self.editing.snow_aware = value
        self._changed()

    def _on_offset_change(self, value: float) -> None:
        if self.editing is None:
            return
        self.editing.early_offset_minutes = int(value)
        self._refresh_slider_labels()
        self._changed()

    def _on_snooze_change(self, value: str) -> None:
        if self.editing is None:
            return
        self.editing.snooze_minutes = int(str(value).split()[0])
        self.app.persist()

    def _on_tone(self, key: str) -> None:
        if self.editing is None:
            return
        self.editing.sound = key
        for name, chip in self.tone_chips.items():
            chip.set_selected(name == key)
        self.app.persist()
        self.app.preview_tone(key)

    # -- live updates ---------------------------------------------------------
    def on_show(self) -> None:
        self.refresh_rows()
        self.update_weather()

    def on_tick(self, now: datetime) -> None:
        if self.editing is not None:
            return
        engine = self.app.engine
        target = engine.soonest(now)
        if target is None:
            self.next_time.configure(text="--:--")
            self.next_label.configure(text="No alarms set")
            self.status_text.configure(text="")
            self.reason_text.configure(text="")
            return

        twenty_four = self.app.settings.twenty_four_hour
        suffix = "" if twenty_four else " " + meridiem(target.target_at)
        self.next_time.configure(
            text=clock_text(target.target_at, twenty_four) + suffix)

        when = target.target_at
        day_word = "Today" if when.date() == now.date() else when.strftime("%A")
        countdown = _until_text(when - now)
        self.next_label.configure(
            text="%s  -  %s  -  in %s" % (target.alarm.label, day_word, countdown))
        self.status_text.configure(text=engine.status_line(now))

        decision = engine.decision
        if decision is not None and decision.trigger and decision.reasons:
            self.reason_text.configure(text=decision.reasons[0])
        elif decision is not None and not decision.data_ok and decision.reasons:
            self.reason_text.configure(text=decision.reasons[0][:90])
        else:
            self.reason_text.configure(text="")

    def update_weather(self) -> None:
        conditions = self.app.conditions
        settings = self.app.settings
        if conditions is None:
            self.art.set_conditions("unknown", True, "",
                                    "Checking the weather", settings.location_label)
            return
        if not conditions.ok:
            self.art.set_conditions("unknown", True, "",
                                    "Weather unavailable", settings.location_label)
            return
        detail = "  -  ".join(part for part in (
            conditions.feels_like_text(settings.units),
            conditions.wind_text(settings.units)) if part)
        self.art.set_conditions(
            conditions.art, conditions.is_day,
            conditions.temperature_text(settings.units),
            conditions.description, detail)

    def set_style(self, style: Style) -> None:
        super().set_style(style)
        self.after(0, self.refresh_rows)


def _until_text(delta: timedelta) -> str:
    total = max(0, int(delta.total_seconds()))
    hours, remainder = divmod(total, 3600)
    minutes = remainder // 60
    if hours >= 24:
        days = hours // 24
        return "%d day%s" % (days, "" if days == 1 else "s")
    if hours:
        return "%dh %dm" % (hours, minutes)
    if minutes:
        return "%d min" % minutes
    return "under a minute"


# ==========================================================================
# Timer screen
# ==========================================================================

class TimerScreen(Screen):
    key = "timer"
    title = "Timer"

    def build(self) -> None:
        style = self.style
        wrap = make_frame(self, style, "bg")
        wrap.pack(fill="both", expand=True, padx=14, pady=10)

        self.idle_view = make_frame(wrap, style, "bg")
        self.picker = DurationPicker(self.idle_view, style, bg="bg",
                                     seconds=self.app.settings.last_timer_seconds,
                                     width=330, height=140,
                                     command=self._on_duration)
        self.picker.pack(fill="x", pady=(16, 10))

        presets = make_frame(self.idle_view, style, "bg")
        presets.pack(fill="x", pady=(0, 6))
        row = make_frame(presets, style, "bg")
        row.pack()
        for index, (text, seconds) in enumerate(TIMER_PRESETS):
            if index == 3:
                row = make_frame(presets, style, "bg")
                row.pack(pady=(6, 0))
            Chip(row, style, text, bg="bg", width=92, height=32,
                 command=lambda s=seconds: self._use_preset(s)).pack(
                side="left", padx=4)

        self.running_view = make_frame(wrap, style, "bg")
        self.ring = ProgressRing(self.running_view, style, diameter=250,
                                 thickness=11, bg="bg", text="0:00")
        self.ring.pack(pady=(10, 6))
        self.ends_label = make_label(self.running_view, style, "",
                                     fg_role="text_dim", anchor="center",
                                     font=style.f.body(11))
        self.ends_label.pack(fill="x")

        controls = make_frame(wrap, style, "bg")
        controls.pack(side="bottom", fill="x", pady=(8, 16))
        inner = make_frame(controls, style, "bg")
        inner.pack()
        self.cancel_button = CircleButton(inner, style, "close", bg="bg",
                                          kind="secondary", diameter=62,
                                          command=self.cancel)
        self.cancel_button.pack(side="left", padx=12)
        self.main_button = CircleButton(inner, style, "play", bg="bg",
                                        kind="primary", diameter=78,
                                        command=self.toggle)
        self.main_button.pack(side="left", padx=12)
        self.add_button = RoundButton(inner, style, text="+1 min", kind="secondary",
                                      width=86, height=62, radius=31, bg="bg",
                                      command=self.add_minute)
        self.add_button.pack(side="left", padx=12)

        self._showing = None
        self._sync_view(force=True)

    # -- actions ----------------------------------------------------------
    def _on_duration(self, seconds: int) -> None:
        self.app.countdown.set_duration(seconds)
        self.app.settings.last_timer_seconds = int(seconds)
        self.app.persist()

    def _use_preset(self, seconds: int) -> None:
        self.picker.set_seconds(seconds)
        self._on_duration(seconds)

    def toggle(self) -> None:
        countdown = self.app.countdown
        if countdown.state in ("idle", "finished"):
            countdown.set_duration(self.picker.total_seconds)
        self.app.stop_alarm_sound()
        countdown.toggle()
        self._sync_view(force=True)

    def cancel(self) -> None:
        self.app.stop_alarm_sound()
        self.app.countdown.reset()
        self.picker.set_seconds(self.app.countdown.duration)
        self._sync_view(force=True)

    def add_minute(self) -> None:
        self.app.countdown.add(60)
        if self.app.countdown.state in ("idle", "finished"):
            self.picker.set_seconds(int(self.app.countdown.duration))
        self._sync_view(force=True)

    # -- display -------------------------------------------------------------
    def _sync_view(self, force: bool = False) -> None:
        countdown = self.app.countdown
        wants = "running" if countdown.state in ("running", "paused", "finished") \
            else "idle"
        if wants != self._showing or force:
            self._showing = wants
            if wants == "idle":
                self.running_view.pack_forget()
                self.idle_view.pack(fill="both", expand=True)
            else:
                self.idle_view.pack_forget()
                self.running_view.pack(fill="both", expand=True)
        self.main_button.set_icon("pause" if countdown.running else "play")
        self.cancel_button.set_enabled(countdown.state != "idle")

    def on_show(self) -> None:
        self._sync_view(force=True)

    def on_tick(self, now: datetime) -> None:
        countdown = self.app.countdown
        self._sync_view()
        if self._showing != "running":
            return
        finished = countdown.state == "finished"
        self.ring.update_values(
            1.0 if finished else countdown.progress(),
            "Done" if finished else countdown.text(),
            "paused" if countdown.state == "paused" else
            ("time's up" if finished else ""),
            colour_role="warning" if finished else "accent")
        if countdown.running:
            ends = now + timedelta(seconds=countdown.remaining())
            self.ends_label.configure(
                text="Ends at %s%s" % (
                    clock_text(ends, self.app.settings.twenty_four_hour),
                    "" if self.app.settings.twenty_four_hour else " " + meridiem(ends)))
        elif finished:
            self.ends_label.configure(text="Tap the cross to clear")
        else:
            self.ends_label.configure(text="Paused")


# ==========================================================================
# Stopwatch screen
# ==========================================================================

class StopwatchScreen(Screen):
    key = "stopwatch"
    title = "Stopwatch"

    def build(self) -> None:
        style = self.style
        wrap = make_frame(self, style, "bg")
        wrap.pack(fill="both", expand=True, padx=14, pady=10)

        self.elapsed = make_label(wrap, style, "0:00.0", anchor="center",
                                  font=(style.f.mono, 46, "normal"))
        self.elapsed.pack(fill="x", pady=(26, 4))
        self.sub = make_label(wrap, style, "", fg_role="text_dim",
                              anchor="center", font=style.f.small(10))
        self.sub.pack(fill="x", pady=(0, 10))

        controls = make_frame(wrap, style, "bg")
        controls.pack(fill="x", pady=(4, 10))
        inner = make_frame(controls, style, "bg")
        inner.pack()
        self.lap_button = CircleButton(inner, style, "flag", bg="bg",
                                       kind="secondary", diameter=62,
                                       command=self.lap)
        self.lap_button.pack(side="left", padx=14)
        self.main_button = CircleButton(inner, style, "play", bg="bg",
                                        kind="primary", diameter=78,
                                        command=self.toggle)
        self.main_button.pack(side="left", padx=14)

        self.laps_scroll = ScrollArea(wrap, style)
        self.laps_scroll.pack(fill="both", expand=True, pady=(6, 0))
        self.laps_body = self.laps_scroll.body
        self._lap_widgets: List[tk.Widget] = []
        self._lap_count = -1
        self._sync_buttons()

    def toggle(self) -> None:
        self.app.stopwatch.toggle()
        self._sync_buttons()

    def lap(self) -> None:
        watch = self.app.stopwatch
        if watch.running:
            watch.lap()
        else:
            watch.reset()
        self._refresh_laps(force=True)
        self._sync_buttons()

    def _sync_buttons(self) -> None:
        watch = self.app.stopwatch
        self.main_button.set_icon("pause" if watch.running else "play")
        self.main_button.set_kind("danger" if watch.running else "primary")
        self.lap_button.set_icon("flag" if watch.running else "close")
        self.lap_button.set_enabled(watch.running or watch.elapsed() > 0)

    def on_show(self) -> None:
        self._sync_buttons()
        self._refresh_laps(force=True)

    def on_tick(self, now: datetime) -> None:
        watch = self.app.stopwatch
        self.elapsed.configure(text=watch.text())
        if watch.laps:
            current = watch.elapsed() - sum(watch.laps)
            self.sub.configure(text="Lap %d  -  %s"
                               % (len(watch.laps) + 1,
                                  format_duration(current, True)))
        else:
            self.sub.configure(text="" if watch.running else "Ready")
        self._refresh_laps()

    def _refresh_laps(self, force: bool = False) -> None:
        watch = self.app.stopwatch
        if not force and len(watch.laps) == self._lap_count:
            return
        self._lap_count = len(watch.laps)
        for widget in self._lap_widgets:
            widget.destroy()
        self._lap_widgets = []

        style = self.style
        best, worst = watch.best_and_worst()
        for number, length, cumulative in watch.lap_rows():
            row = make_frame(self.laps_body, style, "bg")
            row.pack(fill="x", pady=1)
            self._lap_widgets.append(row)
            colour = "text"
            suffix = ""
            if number == best:
                colour, suffix = "success", "  fastest"
            elif number == worst:
                colour, suffix = "danger", "  slowest"
            make_label(row, style, "Lap %d%s" % (number, suffix),
                       fg_role=colour, font=style.f.small(10)).pack(side="left")
            make_label(row, style, format_duration(cumulative, True),
                       fg_role="text_faint",
                       font=(style.f.mono, 10, "normal")).pack(side="right")
            make_label(row, style, format_duration(length, True),
                       fg_role=colour,
                       font=(style.f.mono, 11, "normal")).pack(side="right", padx=10)


# ==========================================================================
# World clock screen
# ==========================================================================

class WorldClockScreen(Screen):
    key = "world"
    title = "World Clock"

    def build(self) -> None:
        style = self.style
        self.editing = False

        bar = make_frame(self, style, "bg")
        bar.pack(fill="x", padx=14, pady=(10, 2))
        make_label(bar, style, "Cities", fg_role="text_dim",
                   font=style.f.heading(11)).pack(side="left")
        self.edit_button = RoundButton(bar, style, text="Edit", kind="ghost",
                                       width=60, height=30, bg="bg",
                                       command=self.toggle_edit)
        self.edit_button.pack(side="right")

        self.scroll = ScrollArea(self, style)
        self.scroll.pack(fill="both", expand=True)
        body = self.scroll.body

        self.rows = make_frame(body, style, "bg")
        self.rows.pack(fill="x", padx=14)
        self._row_widgets: List[tk.Widget] = []

        add_card = make_frame(body, style, "surface")
        add_card.pack(fill="x", padx=14, pady=12)
        inner = make_frame(add_card, style, "surface")
        inner.pack(fill="x", padx=14, pady=12)
        make_label(inner, style, "Add a city", fg_role="text_dim",
                   bg_role="surface", font=style.f.small(10)).pack(anchor="w")
        self.search_var = tk.StringVar()
        entry = make_entry(inner, style, textvariable=self.search_var)
        entry.pack(fill="x", pady=(4, 6))
        self.search_var.trace_add("write", lambda *a: self._refresh_suggestions())
        self.suggestions = make_frame(inner, style, "surface")
        self.suggestions.pack(fill="x")
        self._suggestion_widgets: List[tk.Widget] = []
        self._refresh_suggestions()

    def toggle_edit(self) -> None:
        self.editing = not self.editing
        self.edit_button.set_text("Done" if self.editing else "Edit")
        self._refresh_rows()

    def on_show(self) -> None:
        self._refresh_rows()
        self._refresh_suggestions()

    def _refresh_rows(self) -> None:
        for widget in self._row_widgets:
            widget.destroy()
        self._row_widgets = []
        style = self.style
        clocks = list(self.app.clocks)
        if not clocks:
            empty = make_label(self.rows, style, "No cities yet.",
                               fg_role="text_faint", font=style.f.body(11))
            empty.pack(anchor="w", pady=10)
            self._row_widgets.append(empty)
            return
        for clock in clocks:
            row = make_frame(self.rows, style, "surface")
            row.pack(fill="x", pady=4)
            self._row_widgets.append(row)
            pad = make_frame(row, style, "surface")
            pad.pack(fill="x", padx=14, pady=10)

            if self.editing:
                RoundButton(pad, style, icon="trash", kind="ghost", width=34,
                            height=34, bg="surface",
                            command=lambda z=clock.zone: self._remove(z)).pack(
                    side="left", padx=(0, 8))

            left = make_frame(pad, style, "surface")
            left.pack(side="left", fill="both", expand=True)
            make_label(left, style, clock.offset_text(), fg_role="text_dim",
                       bg_role="surface", font=style.f.tiny(9)).pack(anchor="w")
            make_label(left, style, clock.name, bg_role="surface",
                       font=style.f.heading(14)).pack(anchor="w")

            right = make_frame(pad, style, "surface")
            right.pack(side="right")
            time_label = make_label(
                right, style,
                clock.time_text(twenty_four_hour=self.app.settings.twenty_four_hour),
                bg_role="surface", font=style.f.display(26), anchor="e")
            time_label.pack(side="left")
            if not self.app.settings.twenty_four_hour:
                make_label(right, style, " " + clock.meridiem(),
                           fg_role="text_dim", bg_role="surface",
                           font=style.f.small(10)).pack(side="left", pady=(8, 0))
            row._time_label = time_label
            row._clock = clock

    def _remove(self, zone: str) -> None:
        self.app.clocks.remove(zone)
        self.app.settings.world_clocks = self.app.clocks.zones()
        self.app.persist()
        self._refresh_rows()
        self._refresh_suggestions()

    def _add(self, zone: str) -> None:
        if self.app.clocks.add(zone):
            self.app.settings.world_clocks = self.app.clocks.zones()
            self.app.persist()
            self.search_var.set("")
            self._refresh_rows()
            self._refresh_suggestions()

    def _refresh_suggestions(self) -> None:
        for widget in self._suggestion_widgets:
            widget.destroy()
        self._suggestion_widgets = []
        style = self.style
        existing = set(self.app.clocks.zones())
        matches = [(name, zone) for name, zone in
                   search_cities(self.search_var.get()) if zone not in existing]
        if not matches:
            label = make_label(self.suggestions, style, "Nothing else to add.",
                               fg_role="text_faint", bg_role="surface",
                               font=style.f.tiny(9))
            label.pack(anchor="w")
            self._suggestion_widgets.append(label)
            return
        row = make_frame(self.suggestions, style, "surface")
        row.pack(fill="x")
        self._suggestion_widgets.append(row)
        for index, (name, zone) in enumerate(matches[:6]):
            if index and index % 3 == 0:
                row = make_frame(self.suggestions, style, "surface")
                row.pack(fill="x", pady=(4, 0))
                self._suggestion_widgets.append(row)
            Chip(row, style, name, bg="surface", width=96, height=30,
                 command=lambda z=zone: self._add(z)).pack(side="left", padx=(0, 5))

    def on_tick(self, now: datetime) -> None:
        twenty_four = self.app.settings.twenty_four_hour
        for row in self._row_widgets:
            clock = getattr(row, "_clock", None)
            label = getattr(row, "_time_label", None)
            if clock is None or label is None:
                continue
            try:
                label.configure(text=clock.time_text(twenty_four_hour=twenty_four))
            except tk.TclError:
                pass


# ==========================================================================
# Settings screen
# ==========================================================================

class SettingsScreen(Screen):
    key = "settings"
    title = "Settings"

    def build(self) -> None:
        style = self.style
        self.scroll = ScrollArea(self, style)
        self.scroll.pack(fill="both", expand=True)
        body = self.scroll.body

        # --- Appearance ---------------------------------------------------
        appearance = self._card(body, "Appearance")
        theme_row = self._row(appearance, "Theme")
        self.theme_control = SegmentedControl(
            theme_row, style, ["System", "Light", "Dark"],
            value=self.app.settings.theme.capitalize(), bg="surface",
            width=190, height=32, command=self._on_theme)
        self.theme_control.pack(side="right")

        clock_row = self._row(appearance, "24-hour clock")
        self.hour_switch = Switch(clock_row, style, bg="surface",
                                  value=self.app.settings.twenty_four_hour,
                                  command=self._on_twenty_four)
        self.hour_switch.pack(side="right")

        units_row = self._row(appearance, "Units")
        self.units_control = SegmentedControl(
            units_row, style, ["Imperial", "Metric"],
            value=self.app.settings.units.capitalize(), bg="surface",
            width=150, height=32, command=self._on_units)
        self.units_control.pack(side="right")

        animate_row = self._row(appearance, "Animate the weather")
        self.animate_switch = Switch(animate_row, style, bg="surface",
                                     value=self.app.settings.animate_weather,
                                     command=self._on_animate)
        self.animate_switch.pack(side="right")

        # --- Location ------------------------------------------------------
        location = self._card(body, "Location")
        self.location_label = make_label(
            location, style, self.app.settings.location_label,
            bg_role="surface", font=style.f.heading(13))
        self.location_label.pack(anchor="w")
        self.coords_label = make_label(
            location, style, self._coords_text(), fg_role="text_faint",
            bg_role="surface", font=style.f.tiny(9))
        self.coords_label.pack(anchor="w", pady=(0, 6))
        search_row = make_frame(location, style, "surface")
        search_row.pack(fill="x")
        self.place_var = tk.StringVar()
        make_entry(search_row, style, textvariable=self.place_var).pack(
            side="left", fill="x", expand=True)
        RoundButton(search_row, style, text="Find", kind="tonal", width=66,
                    height=32, bg="surface", command=self._lookup).pack(
            side="right", padx=(8, 0))
        self.place_status = make_label(location, style, "", fg_role="text_dim",
                                       bg_role="surface", font=style.f.tiny(9),
                                       wraplength=280, justify="left")
        self.place_status.pack(anchor="w", pady=(4, 0))
        self.place_options = make_frame(location, style, "surface")
        self.place_options.pack(fill="x")
        self._place_widgets: List[tk.Widget] = []

        # --- Snow rules -----------------------------------------------------
        rules = self._card(body, "Snow rules")
        self.threshold_label = make_label(rules, style, "", fg_role="text_dim",
                                          bg_role="surface", font=style.f.small(10))
        self.threshold_label.pack(anchor="w")
        self.threshold_slider = Slider(
            rules, style, minimum=0.1, maximum=4.0, step=0.1, bg="surface",
            value=self.app.settings.snow_threshold_inches, width=300, height=38,
            command=self._on_threshold)
        self.threshold_slider.pack(fill="x")

        ice_row = self._row(rules, "Ice alone is enough")
        self.ice_switch = Switch(ice_row, style, bg="surface",
                                 value=self.app.settings.ice_triggers_alone,
                                 command=self._on_ice)
        self.ice_switch.pack(side="right")

        scale_row = self._row(rules, "More time when it's heavier")
        self.scale_switch = Switch(scale_row, style, bg="surface",
                                   value=self.app.settings.scale_with_severity,
                                   command=self._on_scale)
        self.scale_switch.pack(side="right")

        failsafe_row = self._row(rules, "No forecast? Wake early anyway")
        self.failsafe_switch = Switch(failsafe_row, style, bg="surface",
                                      value=self.app.settings.wake_early_on_data_failure,
                                      command=self._on_failsafe)
        self.failsafe_switch.pack(side="right")

        self.lead_label = make_label(rules, style, "", fg_role="text_dim",
                                     bg_role="surface", font=style.f.small(10))
        self.lead_label.pack(anchor="w", pady=(8, 0))
        self.lead_slider = Slider(
            rules, style, minimum=30, maximum=360, step=15, bg="surface",
            value=self.app.settings.check_lead_minutes, width=300, height=38,
            command=self._on_lead)
        self.lead_slider.pack(fill="x")

        # --- Sound -----------------------------------------------------------
        sound = self._card(body, "Sound")
        self.volume_label = make_label(sound, style, "", fg_role="text_dim",
                                       bg_role="surface", font=style.f.small(10))
        self.volume_label.pack(anchor="w")
        self.volume_slider = Slider(
            sound, style, minimum=0.1, maximum=1.0, step=0.05, bg="surface",
            value=self.app.settings.volume, width=300, height=38,
            command=self._on_volume)
        self.volume_slider.pack(fill="x")

        make_label(sound, style, "Fade in", fg_role="text_dim",
                   bg_role="surface",
                   font=style.f.small(10)).pack(anchor="w", pady=(10, 0))
        make_label(sound, style,
                   "Start quiet and climb to full volume over this long.",
                   fg_role="text_faint", bg_role="surface",
                   font=style.f.tiny(9)).pack(anchor="w", pady=(0, 4))
        self.fade_control = SegmentedControl(
            sound, style, [fade_label(choice) for choice in FADE_CHOICES],
            value=fade_label(self.app.settings.fade_in_seconds), bg="surface",
            width=300, height=34, command=self._on_fade)
        self.fade_control.pack(fill="x")

        make_label(sound, style, "Timer sound", fg_role="text_dim",
                   bg_role="surface",
                   font=style.f.small(10)).pack(anchor="w", pady=(12, 4))
        self.timer_chips = {}
        timer_row = make_frame(sound, style, "surface")
        timer_row.pack(fill="x")
        for index, key in enumerate(TONE_ORDER):
            if index and index % 3 == 0:
                timer_row = make_frame(sound, style, "surface")
                timer_row.pack(fill="x", pady=(5, 0))
            chip = Chip(timer_row, style, tone_label(key), bg="surface",
                        width=94, height=32,
                        selected=key == self.app.settings.timer_sound,
                        command=lambda k=key: self._on_timer_tone(k))
            chip.pack(side="left", padx=(0, 5))
            self.timer_chips[key] = chip

        RoundButton(sound, style, text="Test the alarm sound", kind="secondary",
                    width=300, height=40, bg="surface",
                    command=self.app.test_sound).pack(fill="x", pady=(12, 0))

        # --- Forecast --------------------------------------------------------
        forecast = self._card(body, "Forecast")
        self.forecast_text = make_label(
            forecast, style, "", fg_role="text_dim", bg_role="surface",
            font=style.f.small(10), wraplength=290, justify="left")
        self.forecast_text.pack(anchor="w", pady=(0, 8))
        RoundButton(forecast, style, text="Check the forecast now",
                    kind="primary", width=300, height=42, bg="surface",
                    command=self._check_now).pack(fill="x")

        # --- About ------------------------------------------------------------
        about = self._card(body, "About")
        make_label(about, style,
                   "Weather Or Not %s\nAn alarm clock that wakes you earlier "
                   "only when it snowed." % self.app.version,
                   fg_role="text_dim", bg_role="surface",
                   font=style.f.small(10), justify="left").pack(anchor="w")
        make_label(about, style,
                   "Idea: Ryan L Johnson.  Direction: Randolph J Johnson.  "
                   "Code: Claude.",
                   fg_role="text_faint", bg_role="surface",
                   font=style.f.tiny(9), wraplength=290, justify="left").pack(anchor="w", pady=(4, 0))
        make_label(about, style, "Settings: %s" % self.app.config_path,
                   fg_role="text_faint", bg_role="surface",
                   font=style.f.tiny(9), wraplength=290,
                   justify="left").pack(anchor="w", pady=(4, 0))

        make_frame(body, style, "bg").pack(fill="x", pady=10)
        self._refresh_labels()

    # -- little layout helpers ------------------------------------------------
    def _card(self, parent, heading: str) -> tk.Frame:
        style = self.style
        make_label(parent, style, heading.upper(), fg_role="text_faint",
                   font=style.f.tiny(9)).pack(anchor="w", padx=18, pady=(12, 4))
        card = make_frame(parent, style, "surface")
        card.pack(fill="x", padx=14)
        inner = make_frame(card, style, "surface")
        inner.pack(fill="x", padx=14, pady=12)
        return inner

    def _row(self, parent, text: str) -> tk.Frame:
        style = self.style
        row = make_frame(parent, style, "surface")
        row.pack(fill="x", pady=4)
        make_label(row, style, text, bg_role="surface",
                   font=style.f.body(12)).pack(side="left")
        return row

    def _coords_text(self) -> str:
        return "%.4f, %.4f" % (self.app.settings.latitude,
                               self.app.settings.longitude)

    def _refresh_labels(self) -> None:
        settings = self.app.settings
        self.threshold_label.configure(
            text="New snow that counts: %.1f in" % settings.snow_threshold_inches)
        self.lead_label.configure(
            text="Start checking %d minutes before the early alarm"
                 % settings.check_lead_minutes)
        self.volume_label.configure(
            text="Alarm volume: %d%%" % int(settings.volume * 100))

    # -- handlers --------------------------------------------------------------
    def _on_theme(self, value: str) -> None:
        self.app.settings.theme = value.lower()
        self.app.persist()
        self.app.apply_theme()

    def _on_twenty_four(self, value: bool) -> None:
        self.app.settings.twenty_four_hour = value
        self.app.persist()
        self.app.refresh_all()

    def _on_units(self, value: str) -> None:
        self.app.settings.units = value.lower()
        self.app.persist()
        self.app.refresh_all()

    def _on_animate(self, value: bool) -> None:
        self.app.settings.animate_weather = value
        self.app.persist()
        self.app.refresh_all()

    def _on_threshold(self, value: float) -> None:
        self.app.settings.snow_threshold_inches = round(float(value), 1)
        self.app.engine.invalidate()
        self.app.persist()
        self._refresh_labels()

    def _on_ice(self, value: bool) -> None:
        self.app.settings.ice_triggers_alone = value
        self.app.engine.invalidate()
        self.app.persist()

    def _on_scale(self, value: bool) -> None:
        self.app.settings.scale_with_severity = value
        self.app.engine.invalidate()
        self.app.persist()

    def _on_failsafe(self, value: bool) -> None:
        self.app.settings.wake_early_on_data_failure = value
        self.app.engine.invalidate()
        self.app.persist()

    def _on_lead(self, value: float) -> None:
        self.app.settings.check_lead_minutes = int(value)
        self.app.engine.invalidate()
        self.app.persist()
        self._refresh_labels()

    def _on_volume(self, value: float) -> None:
        self.app.settings.volume = round(float(value), 2)
        self.app.set_volume(self.app.settings.volume)
        self.app.persist()
        self._refresh_labels()

    def _on_fade(self, value: str) -> None:
        for choice in FADE_CHOICES:
            if fade_label(choice) == value:
                self.app.settings.fade_in_seconds = choice
                break
        self.app.persist()

    def _on_timer_tone(self, key: str) -> None:
        self.app.settings.timer_sound = key
        for name, chip in self.timer_chips.items():
            chip.set_selected(name == key)
        self.app.persist()
        self.app.preview_tone(key)

    def _check_now(self) -> None:
        self.forecast_text.configure(text="Checking ...")
        self.app.request_weather_check(manual=True)
        self.app.request_conditions()

    def _lookup(self) -> None:
        name = self.place_var.get().strip()
        if not name:
            return
        self.place_status.configure(text="Looking up %s ..." % name)
        self.app.lookup_place(name, self._show_places)

    def _show_places(self, results, error: Optional[str]) -> None:
        for widget in self._place_widgets:
            widget.destroy()
        self._place_widgets = []
        if error:
            self.place_status.configure(text=error)
            return
        if not results:
            self.place_status.configure(text="Nothing found.")
            return
        self.place_status.configure(text="Pick one:")
        style = self.style
        for label, latitude, longitude in results[:5]:
            chip = Chip(self.place_options, style, label[:26], bg="surface",
                        width=290, height=30,
                        command=lambda l=label, la=latitude, lo=longitude:
                        self._choose_place(l, la, lo))
            chip.pack(anchor="w", pady=2)
            self._place_widgets.append(chip)

    def _choose_place(self, label: str, latitude: float, longitude: float) -> None:
        settings = self.app.settings
        settings.location_label = label
        settings.latitude = latitude
        settings.longitude = longitude
        self.app.engine.invalidate()
        self.app.persist()
        self.location_label.configure(text=label)
        self.coords_label.configure(text=self._coords_text())
        self.place_status.configure(text="Set to %s." % label)
        for widget in self._place_widgets:
            widget.destroy()
        self._place_widgets = []
        self.place_var.set("")
        self.app.request_conditions()
        self.app.request_weather_check(manual=True)

    # -- live ------------------------------------------------------------------
    def on_show(self) -> None:
        self._refresh_labels()
        self.on_tick(datetime.now())

    def on_tick(self, now: datetime) -> None:
        decision = self.app.engine.decision
        if self.app.engine.checking:
            self.forecast_text.configure(text="Checking the forecast ...")
            return
        if decision is None:
            window = self.app.engine.forecast_window(now)
            first = self.app.engine.first_check_at(now)
            if first is not None:
                self.forecast_text.configure(
                    text="Next automatic check at %s, covering %s to %s."
                         % (clock_text(first), clock_text(window[0]),
                            clock_text(window[1])))
            else:
                self.forecast_text.configure(
                    text="No snow-aware alarm is set, so nothing is being checked.")
            return
        lines = [decision.headline]
        lines.extend("- " + reason for reason in decision.reasons[:3])
        if self.app.engine.last_check_at is not None:
            lines.append("Checked at %s."
                         % clock_text(self.app.engine.last_check_at))
        self.forecast_text.configure(text="\n".join(lines))


SCREEN_CLASSES = (AlarmScreen, TimerScreen, StopwatchScreen,
                  WorldClockScreen, SettingsScreen)

NAV_ITEMS = (
    ("alarm", "alarm", "Alarm"),
    ("timer", "timer", "Timer"),
    ("stopwatch", "stopwatch", "Stopwatch"),
    ("world", "globe", "World"),
    ("settings", "gear", "Settings"),
)

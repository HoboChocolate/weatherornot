"""
Phone-style controls, drawn on canvases.

Tk's own widgets look like 1995, and the point of this app is to be the
blueprint for the Android and iOS builds - so the controls here are the ones
a phone uses: toggle switches, sliders with round thumbs, pill-shaped
segmented controls, a bottom tab bar, a month calendar and a tap-friendly
time picker. Everything is drawn with canvas primitives, so there are no
image assets and the whole look follows the palette.

Each control takes a ``Style`` (palette + fonts) and re-reads it on
``set_style``, which is how light/dark switching works without rebuilding
the window.
"""

from __future__ import annotations

import calendar as _calendar
import tkinter as tk
from datetime import date
from typing import Callable, List, Optional, Sequence, Tuple

from . import icons
from .theme import Style, mix, pressed

TOUCH = 44  # the smallest comfortable tap target, in pixels


def round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float,
               radius: float, **kw) -> int:
    """A rounded rectangle, as a smoothed polygon."""
    radius = max(0.0, min(radius, abs(x2 - x1) / 2.0, abs(y2 - y1) / 2.0))
    points = [
        x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kw)


class Control(tk.Canvas):
    """Shared plumbing: a canvas that knows its style and redraws itself."""

    def __init__(self, parent, style: Style, width: int, height: int,
                 bg: Optional[str] = None, **kw):
        self.style = style
        self._bg_role = bg or "surface"
        super().__init__(parent, width=width, height=height,
                         highlightthickness=0, bd=0, takefocus=0,
                         bg=self._resolve_bg(), **kw)
        self._width = width
        self._height = height
        self.bind("<Configure>", self._on_configure, add="+")

    # -- style -----------------------------------------------------------
    def _resolve_bg(self) -> str:
        return getattr(self.style.p, self._bg_role, self.style.p.surface)

    def set_style(self, style: Style) -> None:
        self.style = style
        try:
            self.configure(bg=self._resolve_bg())
        except tk.TclError:
            return
        self.redraw()

    def set_surface(self, role: str) -> None:
        """Sit on a different background (e.g. 'bg' instead of 'surface')."""
        self._bg_role = role
        try:
            self.configure(bg=self._resolve_bg())
        except tk.TclError:
            return
        self.redraw()

    # -- geometry --------------------------------------------------------
    def _on_configure(self, event) -> None:
        if event.width <= 1 or event.height <= 1:
            return
        if event.width == self._width and event.height == self._height:
            return
        self._width, self._height = event.width, event.height
        self.redraw()

    @property
    def w(self) -> int:
        return self._width

    @property
    def h(self) -> int:
        return self._height

    def redraw(self) -> None:          # overridden by every subclass
        pass

    # -- animation helper ------------------------------------------------
    def animate(self, frames: int, step: Callable[[float], None],
                interval: int = 16, done: Optional[Callable[[], None]] = None) -> None:
        """Call ``step(progress)`` ``frames`` times, 0.0 -> 1.0."""
        frames = max(1, frames)

        def frame(index: int) -> None:
            if not self.winfo_exists():
                return
            step(index / float(frames))
            if index < frames:
                self.after(interval, frame, index + 1)
            elif done:
                done()

        frame(0)


# ==========================================================================
# Buttons
# ==========================================================================

class RoundButton(Control):
    """A pill button. kind: primary | secondary | ghost | danger | tonal."""

    def __init__(self, parent, style: Style, text: str = "",
                 command: Optional[Callable[[], None]] = None,
                 kind: str = "primary", width: int = 140, height: int = 44,
                 radius: Optional[float] = None, icon: Optional[str] = None,
                 font: Optional[tuple] = None, bg: Optional[str] = None, **kw):
        super().__init__(parent, style, width, height, bg=bg, **kw)
        self.text = text
        self.command = command
        self.kind = kind
        self.icon = icon
        self.radius = radius
        self.font = font
        self._pressed = False
        self._enabled = True
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Leave>", self._on_leave)
        self.redraw()

    # -- appearance ------------------------------------------------------
    def _colours(self) -> Tuple[str, str, str]:
        """(fill, text colour, outline)"""
        p = self.style.p
        if not self._enabled:
            return (p.surface_alt, p.text_faint, "")
        return {
            "primary": (p.accent, p.accent_text, ""),
            "danger": (p.danger, "#FFFFFF", ""),
            "secondary": (p.surface_alt, p.text, ""),
            "tonal": (mix(p.surface, p.accent, 0.18), p.accent, ""),
            "ghost": ("", p.accent, ""),
        }.get(self.kind, (p.accent, p.accent_text, ""))

    def redraw(self) -> None:
        self.delete("all")
        fill, text_colour, outline = self._colours()
        if self._pressed and fill:
            fill = pressed(fill, self.style.p)
        elif self._pressed and not fill:
            text_colour = pressed(text_colour, self.style.p)

        radius = self.radius if self.radius is not None else self.h / 2.0
        if fill:
            round_rect(self, 1, 1, self.w - 1, self.h - 1, radius,
                       fill=fill, outline=outline or fill)

        font = self.font or self.style.f.heading(13)
        if self.icon and self.text:
            icons.draw(self, self.icon, self.h * 0.52, self.h / 2.0,
                       self.h * 0.52, text_colour, width=2)
            self.create_text(self.h * 0.92, self.h / 2.0, text=self.text,
                             anchor="w", fill=text_colour, font=font)
        elif self.icon:
            icons.draw(self, self.icon, self.w / 2.0, self.h / 2.0,
                       min(self.w, self.h) * 0.58, text_colour, width=2)
        else:
            self.create_text(self.w / 2.0, self.h / 2.0, text=self.text,
                             fill=text_colour, font=font)

    # -- behaviour -------------------------------------------------------
    def set_text(self, text: str) -> None:
        self.text = text
        self.redraw()

    def set_icon(self, name: Optional[str]) -> None:
        self.icon = name
        self.redraw()

    def set_kind(self, kind: str) -> None:
        self.kind = kind
        self.redraw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        self.configure(cursor="" if not enabled else "hand2")
        self.redraw()

    def _on_press(self, _event) -> None:
        if not self._enabled:
            return
        self._pressed = True
        self.redraw()

    def _on_release(self, event) -> None:
        if not self._enabled or not self._pressed:
            return
        self._pressed = False
        self.redraw()
        inside = 0 <= event.x <= self.w and 0 <= event.y <= self.h
        if inside and self.command:
            self.command()

    def _on_leave(self, _event) -> None:
        if self._pressed:
            self._pressed = False
            self.redraw()


class CircleButton(RoundButton):
    """A round icon button, the kind that sits under a timer dial."""

    def __init__(self, parent, style: Style, icon: str,
                 command: Optional[Callable[[], None]] = None,
                 kind: str = "secondary", diameter: int = 64, **kw):
        super().__init__(parent, style, text="", command=command, kind=kind,
                         width=diameter, height=diameter,
                         radius=diameter / 2.0, icon=icon, **kw)


# ==========================================================================
# Switch
# ==========================================================================

class Switch(Control):
    """The toggle every phone settings screen uses."""

    def __init__(self, parent, style: Style, value: bool = False,
                 command: Optional[Callable[[bool], None]] = None,
                 width: int = 52, height: int = 30, bg: Optional[str] = None, **kw):
        super().__init__(parent, style, width, height, bg=bg, **kw)
        self.value = bool(value)
        self.command = command
        self._knob = 1.0 if self.value else 0.0
        self.configure(cursor="hand2")
        self.bind("<Button-1>", self._on_click)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        p = self.style.p
        inset = 2
        track = mix(p.switch_off, p.accent, self._knob)
        round_rect(self, inset, inset, self.w - inset, self.h - inset,
                   (self.h - inset * 2) / 2.0, fill=track, outline=track)
        knob_r = (self.h - inset * 2) / 2.0 - 2
        travel = self.w - inset * 2 - knob_r * 2 - 4
        cx = inset + 2 + knob_r + travel * self._knob
        cy = self.h / 2.0
        self.create_oval(cx - knob_r, cy - knob_r, cx + knob_r, cy + knob_r,
                         fill="#FFFFFF", outline="")

    def set_value(self, value: bool, animate: bool = True) -> None:
        value = bool(value)
        if value == self.value:
            return
        self.value = value
        target = 1.0 if value else 0.0
        start = self._knob
        if not animate:
            self._knob = target
            self.redraw()
            return

        def step(progress: float) -> None:
            eased = progress * progress * (3.0 - 2.0 * progress)  # smoothstep
            self._knob = start + (target - start) * eased
            self.redraw()

        self.animate(8, step, interval=14,
                     done=lambda: (setattr(self, "_knob", target), self.redraw()))

    def _on_click(self, _event) -> None:
        self.set_value(not self.value)
        if self.command:
            self.command(self.value)


# ==========================================================================
# Slider
# ==========================================================================

class Slider(Control):
    """Track, filled portion, round thumb. Drag it or click along it."""

    def __init__(self, parent, style: Style, minimum: float = 0.0,
                 maximum: float = 100.0, value: float = 0.0, step: float = 1.0,
                 command: Optional[Callable[[float], None]] = None,
                 width: int = 240, height: int = 40, bg: Optional[str] = None, **kw):
        super().__init__(parent, style, width, height, bg=bg, **kw)
        self.minimum = float(minimum)
        self.maximum = max(float(maximum), self.minimum + 1e-9)
        self.step = max(0.0, float(step))
        self.value = self._quantise(float(value))
        self.command = command
        self._dragging = False
        self.configure(cursor="hand2")
        self.bind("<Button-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_drop)
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Button-4>", lambda e: self._nudge(+1))
        self.bind("<Button-5>", lambda e: self._nudge(-1))
        self.redraw()

    # -- maths -----------------------------------------------------------
    def _quantise(self, value: float) -> float:
        value = max(self.minimum, min(self.maximum, value))
        if self.step > 0:
            steps = round((value - self.minimum) / self.step)
            value = self.minimum + steps * self.step
        return max(self.minimum, min(self.maximum, value))

    @property
    def fraction(self) -> float:
        return (self.value - self.minimum) / (self.maximum - self.minimum)

    def _margin(self) -> float:
        return max(12.0, self.h * 0.32)

    def _value_at(self, x: float) -> float:
        margin = self._margin()
        span = max(1.0, self.w - margin * 2)
        return self.minimum + (self.maximum - self.minimum) * \
            max(0.0, min(1.0, (x - margin) / span))

    # -- drawing ---------------------------------------------------------
    def redraw(self) -> None:
        self.delete("all")
        p = self.style.p
        margin = self._margin()
        cy = self.h / 2.0
        thickness = max(4.0, self.h * 0.14)
        round_rect(self, margin, cy - thickness / 2, self.w - margin,
                   cy + thickness / 2, thickness / 2,
                   fill=p.switch_off, outline=p.switch_off)
        knob_x = margin + (self.w - margin * 2) * self.fraction
        if knob_x > margin:
            round_rect(self, margin, cy - thickness / 2, knob_x,
                       cy + thickness / 2, thickness / 2,
                       fill=p.accent, outline=p.accent)
        knob_r = max(8.0, self.h * 0.30)
        self.create_oval(knob_x - knob_r, cy - knob_r, knob_x + knob_r, cy + knob_r,
                         fill="#FFFFFF", outline=p.accent, width=2)

    # -- behaviour -------------------------------------------------------
    def set_value(self, value: float, notify: bool = False) -> None:
        new = self._quantise(value)
        if abs(new - self.value) < 1e-9:
            return
        self.value = new
        self.redraw()
        if notify and self.command:
            self.command(self.value)

    def _apply(self, x: float) -> None:
        self.set_value(self._value_at(x), notify=True)

    def _on_press(self, event) -> None:
        self._dragging = True
        self._apply(event.x)

    def _on_drag(self, event) -> None:
        if self._dragging:
            self._apply(event.x)

    def _on_drop(self, _event) -> None:
        self._dragging = False

    def _nudge(self, direction: int) -> None:
        increment = self.step if self.step > 0 else (self.maximum - self.minimum) / 20.0
        self.set_value(self.value + direction * increment, notify=True)

    def _on_wheel(self, event) -> None:
        self._nudge(1 if getattr(event, "delta", 0) > 0 else -1)


# ==========================================================================
# Segmented control
# ==========================================================================

class SegmentedControl(Control):
    """A pill split into choices, with the selected one highlighted."""

    def __init__(self, parent, style: Style, options: Sequence[str],
                 value: Optional[str] = None,
                 command: Optional[Callable[[str], None]] = None,
                 width: int = 260, height: int = 36, bg: Optional[str] = None, **kw):
        super().__init__(parent, style, width, height, bg=bg, **kw)
        self.options = list(options) or ["-"]
        self.value = value if value in self.options else self.options[0]
        self.command = command
        self.configure(cursor="hand2")
        self.bind("<Button-1>", self._on_click)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        p = self.style.p
        round_rect(self, 0, 0, self.w, self.h, self.h / 2.0,
                   fill=p.surface_alt, outline=p.surface_alt)
        count = len(self.options)
        segment = self.w / float(count)
        index = self.options.index(self.value)
        pad = 3
        round_rect(self, index * segment + pad, pad,
                   (index + 1) * segment - pad, self.h - pad,
                   (self.h - pad * 2) / 2.0, fill=p.accent, outline=p.accent)
        for position, label in enumerate(self.options):
            colour = p.accent_text if position == index else p.text_dim
            self.create_text(segment * (position + 0.5), self.h / 2.0,
                             text=label, fill=colour, font=self.style.f.body(11))

    def set_value(self, value: str, notify: bool = False) -> None:
        if value not in self.options or value == self.value:
            return
        self.value = value
        self.redraw()
        if notify and self.command:
            self.command(value)

    def set_options(self, options: Sequence[str], value: Optional[str] = None) -> None:
        self.options = list(options) or ["-"]
        self.value = value if value in self.options else self.options[0]
        self.redraw()

    def _on_click(self, event) -> None:
        segment = self.w / float(len(self.options))
        index = max(0, min(len(self.options) - 1, int(event.x // segment)))
        self.set_value(self.options[index], notify=True)


# ==========================================================================
# Day picker  (M T W T F S S)
# ==========================================================================

class DayPicker(Control):
    """Seven tappable circles for the weekly repeat pattern."""

    def __init__(self, parent, style: Style, days: Optional[Sequence[int]] = None,
                 command: Optional[Callable[[int, bool], None]] = None,
                 width: int = 320, height: int = 46, bg: Optional[str] = None, **kw):
        super().__init__(parent, style, width, height, bg=bg, **kw)
        self.days = set(int(d) for d in (days or []))
        self.command = command
        self.configure(cursor="hand2")
        self.bind("<Button-1>", self._on_click)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        p = self.style.p
        slot = self.w / 7.0
        radius = min(slot * 0.40, self.h * 0.40)
        for index in range(7):
            cx = slot * (index + 0.5)
            cy = self.h / 2.0
            on = index in self.days
            fill = p.accent if on else p.surface_alt
            self.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                             fill=fill, outline=fill)
            self.create_text(cx, cy, text="MTWTFSS"[index],
                             fill=p.accent_text if on else p.text_dim,
                             font=self.style.f.heading(11))

    def set_days(self, days: Sequence[int]) -> None:
        self.days = set(int(d) for d in (days or []))
        self.redraw()

    def _on_click(self, event) -> None:
        index = max(0, min(6, int(event.x // (self.w / 7.0))))
        now_on = index not in self.days
        if now_on:
            self.days.add(index)
        else:
            self.days.discard(index)
        self.redraw()
        if self.command:
            self.command(index, now_on)


# ==========================================================================
# Month calendar
# ==========================================================================

class MonthCalendar(Control):
    """A month grid for picking one-off alarm dates.

    Past days are dimmed and can't be chosen - an alarm for last Tuesday is
    never what anyone meant.
    """

    HEADER = 34
    WEEKDAY_ROW = 20

    def __init__(self, parent, style: Style,
                 selected: Optional[Sequence[str]] = None,
                 on_toggle: Optional[Callable[[date], None]] = None,
                 width: int = 320, height: int = 250,
                 bg: Optional[str] = None, **kw):
        super().__init__(parent, style, width, height, bg=bg, **kw)
        self.selected = set(selected or [])
        self.on_toggle = on_toggle
        today = date.today()
        self.year, self.month = today.year, today.month
        self._cells: List[Tuple[float, float, float, date]] = []
        self.configure(cursor="hand2")
        self.bind("<Button-1>", self._on_click)
        self.redraw()

    # -- drawing ---------------------------------------------------------
    def redraw(self) -> None:
        self.delete("all")
        self._cells = []
        p, f = self.style.p, self.style.f
        today = date.today()

        title = "%s %d" % (_calendar.month_name[self.month], self.year)
        self.create_text(self.w / 2.0, self.HEADER / 2.0, text=title,
                         fill=p.text, font=f.heading(13))
        icons.draw(self, "chevron_left", 18, self.HEADER / 2.0, 22, p.accent, width=2)
        icons.draw(self, "chevron_right", self.w - 18, self.HEADER / 2.0, 22,
                   p.accent, width=2)

        column = self.w / 7.0
        for index in range(7):
            self.create_text(column * (index + 0.5), self.HEADER + self.WEEKDAY_ROW / 2.0,
                             text="MTWTFSS"[index], fill=p.text_faint, font=f.tiny(9))

        weeks = _calendar.Calendar(firstweekday=0).monthdatescalendar(self.year, self.month)
        grid_top = self.HEADER + self.WEEKDAY_ROW
        row_height = max(22.0, (self.h - grid_top - 4) / max(1, len(weeks)))
        radius = min(column * 0.36, row_height * 0.38)

        for row, week in enumerate(weeks):
            for col, day in enumerate(week):
                cx = column * (col + 0.5)
                cy = grid_top + row_height * (row + 0.5)
                in_month = day.month == self.month
                past = day < today
                chosen = day.isoformat() in self.selected

                if chosen:
                    self.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                                     fill=p.accent, outline=p.accent)
                    colour = p.accent_text
                elif day == today:
                    self.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                                     fill="", outline=p.accent, width=2)
                    colour = p.accent
                elif not in_month or past:
                    colour = p.text_faint
                else:
                    colour = p.text

                self.create_text(cx, cy, text=str(day.day), fill=colour,
                                 font=self.style.f.body(11))
                if in_month and not past:
                    self._cells.append((cx, cy, radius + 4, day))

    # -- behaviour -------------------------------------------------------
    def set_selected(self, selected: Sequence[str]) -> None:
        self.selected = set(selected or [])
        self.redraw()

    def shift_month(self, delta: int) -> None:
        month = self.month + delta
        year = self.year
        while month > 12:
            month -= 12
            year += 1
        while month < 1:
            month += 12
            year -= 1
        self.year, self.month = year, month
        self.redraw()

    def _on_click(self, event) -> None:
        if event.y <= self.HEADER:
            if event.x < self.w * 0.25:
                self.shift_month(-1)
            elif event.x > self.w * 0.75:
                self.shift_month(1)
            return
        for cx, cy, reach, day in self._cells:
            if abs(event.x - cx) <= reach and abs(event.y - cy) <= reach:
                iso = day.isoformat()
                if iso in self.selected:
                    self.selected.discard(iso)
                else:
                    self.selected.add(iso)
                self.redraw()
                if self.on_toggle:
                    self.on_toggle(day)
                return


# ==========================================================================
# Time picker
# ==========================================================================

class TimePicker(Control):
    """Big hour:minute with chevrons, plus AM/PM. Tap, scroll or drag.

    A drum-roll picker is what a phone really uses, but chevrons plus the
    scroll wheel are unambiguous with a mouse and keep the same shape, so
    the mobile build can swap in a drum without moving anything else.
    """

    def __init__(self, parent, style: Style, hour: int = 6, minute: int = 30,
                 twenty_four_hour: bool = False,
                 command: Optional[Callable[[int, int], None]] = None,
                 width: int = 320, height: int = 150,
                 bg: Optional[str] = None, **kw):
        super().__init__(parent, style, width, height, bg=bg, **kw)
        self.hour = max(0, min(23, int(hour)))
        self.minute = max(0, min(59, int(minute)))
        self.twenty_four_hour = twenty_four_hour
        self.command = command
        self._zones: List[Tuple[float, float, float, float, str, int]] = []
        self.bind("<Button-1>", self._on_click)
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Button-4>", lambda e: self._wheel_at(e, +1))
        self.bind("<Button-5>", lambda e: self._wheel_at(e, -1))
        self.redraw()

    # -- drawing ---------------------------------------------------------
    def redraw(self) -> None:
        self.delete("all")
        self._zones = []
        p, f = self.style.p, self.style.f
        cy = self.h * 0.52
        digits = f.display(max(34, int(self.h * 0.40)))

        if self.twenty_four_hour:
            hour_x, minute_x = self.w * 0.34, self.w * 0.66
            hour_text = "%02d" % self.hour
        else:
            hour_x, minute_x = self.w * 0.28, self.w * 0.56
            hour_text = "%d" % (self.hour % 12 or 12)

        self.create_text(hour_x, cy, text=hour_text, fill=p.text, font=digits)
        self.create_text((hour_x + minute_x) / 2.0, cy - self.h * 0.02,
                         text=":", fill=p.text_dim, font=digits)
        self.create_text(minute_x, cy, text="%02d" % self.minute,
                         fill=p.text, font=digits)

        chevron_up_y = cy - self.h * 0.33
        chevron_down_y = cy + self.h * 0.33
        for x, field in ((hour_x, "hour"), (minute_x, "minute")):
            icons.draw(self, "chevron_up", x, chevron_up_y, 26, p.accent, width=2)
            icons.draw(self, "chevron_down", x, chevron_down_y, 26, p.accent, width=2)
            self._zones.append((x - 34, chevron_up_y - 18, x + 34, chevron_up_y + 18,
                                field, +1))
            self._zones.append((x - 34, chevron_down_y - 18, x + 34, chevron_down_y + 18,
                                field, -1))

        if not self.twenty_four_hour:
            pm = self.hour >= 12
            box_x = self.w * 0.84
            for index, label in enumerate(("AM", "PM")):
                active = (index == 1) == pm
                top = cy - self.h * 0.26 + index * self.h * 0.26
                bottom = top + self.h * 0.22
                fill = p.accent if active else p.surface_alt
                round_rect(self, box_x - 26, top, box_x + 26, bottom, 10,
                           fill=fill, outline=fill)
                self.create_text(box_x, (top + bottom) / 2.0, text=label,
                                 fill=p.accent_text if active else p.text_dim,
                                 font=f.heading(11))
                self._zones.append((box_x - 26, top, box_x + 26, bottom,
                                    "meridiem", index))

    # -- behaviour -------------------------------------------------------
    def set_time(self, hour: int, minute: int, notify: bool = False) -> None:
        self.hour = max(0, min(23, int(hour)))
        self.minute = max(0, min(59, int(minute)))
        self.redraw()
        if notify and self.command:
            self.command(self.hour, self.minute)

    def set_twenty_four_hour(self, value: bool) -> None:
        self.twenty_four_hour = bool(value)
        self.redraw()

    def _adjust(self, field: str, direction: int) -> None:
        if field == "hour":
            self.hour = (self.hour + direction) % 24
        elif field == "minute":
            self.minute = (self.minute + direction) % 60
        elif field == "meridiem":
            want_pm = direction == 1
            if want_pm and self.hour < 12:
                self.hour += 12
            elif not want_pm and self.hour >= 12:
                self.hour -= 12
        self.redraw()
        if self.command:
            self.command(self.hour, self.minute)

    def _on_click(self, event) -> None:
        for x1, y1, x2, y2, field, payload in self._zones:
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self._adjust(field, payload)
                return

    def _field_at(self, x: float) -> str:
        if not self.twenty_four_hour and x > self.w * 0.72:
            return "meridiem"
        middle = self.w * 0.42 if not self.twenty_four_hour else self.w * 0.50
        return "hour" if x < middle else "minute"

    def _wheel_at(self, event, direction: int) -> None:
        field = self._field_at(event.x)
        if field == "meridiem":
            self._adjust("meridiem", 1 if self.hour < 12 else 0)
        else:
            self._adjust(field, direction)

    def _on_wheel(self, event) -> None:
        self._wheel_at(event, 1 if getattr(event, "delta", 0) > 0 else -1)


# ==========================================================================
# Progress ring  (the timer dial)
# ==========================================================================

class ProgressRing(Control):
    """A circular countdown dial with text in the middle."""

    def __init__(self, parent, style: Style, progress: float = 0.0,
                 text: str = "", subtext: str = "", diameter: int = 240,
                 thickness: int = 10, bg: Optional[str] = None, **kw):
        super().__init__(parent, style, diameter, diameter, bg=bg, **kw)
        self.progress = max(0.0, min(1.0, progress))
        self.text = text
        self.subtext = subtext
        self.thickness = thickness
        self.colour_role = "accent"
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        p, f = self.style.p, self.style.f
        inset = self.thickness / 2.0 + 2
        box = (inset, inset, self.w - inset, self.h - inset)
        self.create_oval(*box, outline=p.surface_alt, width=self.thickness)
        colour = getattr(p, self.colour_role, p.accent)
        extent = -359.999 * self.progress
        if abs(extent) > 0.2:
            self.create_arc(*box, start=90, extent=extent, style="arc",
                            outline=colour, width=self.thickness)
        size = max(22, int(self.w * 0.19))
        self.create_text(self.w / 2.0, self.h / 2.0 - (8 if self.subtext else 0),
                         text=self.text, fill=p.text, font=f.display(size))
        if self.subtext:
            self.create_text(self.w / 2.0, self.h / 2.0 + size * 0.75,
                             text=self.subtext, fill=p.text_dim, font=f.small(11))

    def update_values(self, progress: float, text: str,
                      subtext: Optional[str] = None,
                      colour_role: Optional[str] = None) -> None:
        self.progress = max(0.0, min(1.0, progress))
        self.text = text
        if subtext is not None:
            self.subtext = subtext
        if colour_role is not None:
            self.colour_role = colour_role
        self.redraw()


# ==========================================================================
# Bottom tab bar
# ==========================================================================

class NavBar(Control):
    """The bottom tab bar: icon over label, active tab in the accent colour."""

    def __init__(self, parent, style: Style,
                 items: Sequence[Tuple[str, str, str]],
                 active: Optional[str] = None,
                 command: Optional[Callable[[str], None]] = None,
                 height: int = 62, **kw):
        super().__init__(parent, style, 360, height, bg="nav_bg", **kw)
        self.items = list(items)        # (key, icon name, label)
        self.active = active or (self.items[0][0] if self.items else "")
        self.command = command
        self.configure(cursor="hand2")
        self.bind("<Button-1>", self._on_click)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        if not self.items:
            return
        p, f = self.style.p, self.style.f
        self.create_line(0, 0, self.w, 0, fill=p.divider, width=1)
        slot = self.w / float(len(self.items))
        for index, (key, icon_name, label) in enumerate(self.items):
            cx = slot * (index + 0.5)
            on = key == self.active
            colour = p.accent if on else p.nav_inactive
            icons.draw(self, icon_name, cx, self.h * 0.38, 26, colour,
                       width=2 if not on else 2)
            self.create_text(cx, self.h * 0.78, text=label, fill=colour,
                             font=f.tiny(9) if not on else f.heading(9))

    def set_active(self, key: str, notify: bool = False) -> None:
        if key == self.active:
            return
        self.active = key
        self.redraw()
        if notify and self.command:
            self.command(key)

    def _on_click(self, event) -> None:
        if not self.items:
            return
        slot = self.w / float(len(self.items))
        index = max(0, min(len(self.items) - 1, int(event.x // slot)))
        self.set_active(self.items[index][0], notify=True)


# ==========================================================================
# Plain containers
# ==========================================================================

class Card(tk.Frame):
    """A flat panel in the surface colour, with comfortable padding."""

    def __init__(self, parent, style: Style, padding: int = 14,
                 role: str = "surface", **kw):
        self.style = style
        self.role = role
        super().__init__(parent, bg=getattr(style.p, role, style.p.surface),
                         highlightthickness=0, bd=0, **kw)
        self.inner = tk.Frame(self, bg=self.cget("bg"),
                              highlightthickness=0, bd=0)
        self.inner.pack(fill="both", expand=True, padx=padding, pady=padding)

    def set_style(self, style: Style) -> None:
        self.style = style
        colour = getattr(style.p, self.role, style.p.surface)
        try:
            self.configure(bg=colour)
            self.inner.configure(bg=colour)
        except tk.TclError:
            pass


class Divider(tk.Frame):
    def __init__(self, parent, style: Style, **kw):
        self.style = style
        super().__init__(parent, height=1, bg=style.p.divider,
                         highlightthickness=0, bd=0, **kw)

    def set_style(self, style: Style) -> None:
        self.style = style
        try:
            self.configure(bg=style.p.divider)
        except tk.TclError:
            pass


def walk_styles(widget, style: Style) -> None:
    """Re-style a whole subtree after a theme change.

    Anything with ``set_style`` is asked to restyle itself; plain Tk frames
    and labels get their colours nudged so nothing is left on the old
    background.
    """
    import tkinter as _tk

    children = []
    try:
        children = widget.winfo_children()
    except Exception:
        children = []

    if hasattr(widget, "set_style") and widget is not None:
        try:
            widget.set_style(style)
        except Exception:
            pass
    else:
        try:
            if isinstance(widget, (_tk.Frame, _tk.Toplevel, _tk.Tk)):
                role = getattr(widget, "_role", None)
                widget.configure(bg=getattr(style.p, role or "bg", style.p.bg))
            elif isinstance(widget, _tk.Label):
                role = getattr(widget, "_role", "bg")
                fg_role = getattr(widget, "_fg_role", "text")
                widget.configure(bg=getattr(style.p, role, style.p.bg),
                                 fg=getattr(style.p, fg_role, style.p.text))
        except Exception:
            pass

    for child in children:
        walk_styles(child, style)


# ==========================================================================
# Plain-Tk helpers that follow the palette
# ==========================================================================

def make_frame(parent, style: Style, role: str = "bg", **kw) -> tk.Frame:
    frame = tk.Frame(parent, bg=getattr(style.p, role, style.p.bg),
                     highlightthickness=0, bd=0, **kw)
    frame._role = role
    return frame


def make_label(parent, style: Style, text: str = "", fg_role: str = "text",
               bg_role: str = "bg", font: Optional[tuple] = None,
               anchor: str = "w", **kw) -> tk.Label:
    label = tk.Label(parent, text=text,
                     bg=getattr(style.p, bg_role, style.p.bg),
                     fg=getattr(style.p, fg_role, style.p.text),
                     font=font or style.f.body(12), anchor=anchor,
                     highlightthickness=0, bd=0, **kw)
    label._role = bg_role
    label._fg_role = fg_role
    return label


def make_entry(parent, style: Style, textvariable=None, **kw) -> tk.Entry:
    entry = tk.Entry(parent, textvariable=textvariable,
                     bg=style.p.surface_alt, fg=style.p.text,
                     insertbackground=style.p.text,
                     relief="flat", highlightthickness=1,
                     highlightbackground=style.p.divider,
                     highlightcolor=style.p.accent,
                     font=style.f.body(12), **kw)
    entry._role = "surface_alt"
    entry._fg_role = "text"
    return entry


class ScrollArea(tk.Frame):
    """A vertically scrolling region - phone screens are taller than windows.

    No visible scrollbar, the way a phone does it: the wheel and a drag on
    the content are enough.
    """

    def __init__(self, parent, style: Style, role: str = "bg", **kw):
        self.style = style
        self.role = role
        colour = getattr(style.p, role, style.p.bg)
        super().__init__(parent, bg=colour, highlightthickness=0, bd=0, **kw)
        self._role = role

        self.canvas = tk.Canvas(self, bg=colour, highlightthickness=0, bd=0,
                                takefocus=0)
        self.canvas._role = role
        self.body = tk.Frame(self.canvas, bg=colour, highlightthickness=0, bd=0)
        self.body._role = role
        self._window = self.canvas.create_window((0, 0), window=self.body,
                                                 anchor="nw")
        self.canvas.pack(fill="both", expand=True)

        self.body.bind("<Configure>", self._on_body)
        self.canvas.bind("<Configure>", self._on_canvas)
        for target in (self.canvas, self.body):
            target.bind("<MouseWheel>", self._on_wheel)
            target.bind("<Button-4>", lambda e: self._scroll(-2))
            target.bind("<Button-5>", lambda e: self._scroll(+2))

    def _on_body(self, _event=None) -> None:
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        except tk.TclError:
            pass

    def _on_canvas(self, event) -> None:
        try:
            self.canvas.itemconfigure(self._window, width=event.width)
        except tk.TclError:
            pass

    def _scroll(self, units: int) -> None:
        try:
            self.canvas.yview_scroll(units, "units")
        except tk.TclError:
            pass

    def _on_wheel(self, event) -> None:
        self._scroll(-2 if getattr(event, "delta", 0) > 0 else 2)

    def to_top(self) -> None:
        try:
            self.canvas.yview_moveto(0.0)
        except tk.TclError:
            pass

    def set_style(self, style: Style) -> None:
        self.style = style
        colour = getattr(style.p, self.role, style.p.bg)
        for widget in (self, self.canvas, self.body):
            try:
                widget.configure(bg=colour)
            except tk.TclError:
                pass


class DurationPicker(Control):
    """Hours / minutes / seconds, the way a phone timer is set."""

    FIELDS = (("hours", 99), ("minutes", 59), ("seconds", 59))
    LABELS = ("hr", "min", "sec")

    def __init__(self, parent, style: Style, seconds: int = 300,
                 command: Optional[Callable[[int], None]] = None,
                 width: int = 320, height: int = 140,
                 bg: Optional[str] = None, **kw):
        super().__init__(parent, style, width, height, bg=bg, **kw)
        self.command = command
        total = max(0, int(seconds))
        self.hours, remainder = divmod(total, 3600)
        self.minutes, self.seconds = divmod(remainder, 60)
        self.hours = min(99, self.hours)
        self._zones: List[Tuple[float, float, float, float, str, int]] = []
        self.bind("<Button-1>", self._on_click)
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Button-4>", lambda e: self._wheel_at(e, +1))
        self.bind("<Button-5>", lambda e: self._wheel_at(e, -1))
        self.redraw()

    @property
    def total_seconds(self) -> int:
        return self.hours * 3600 + self.minutes * 60 + self.seconds

    def redraw(self) -> None:
        self.delete("all")
        self._zones = []
        p, f = self.style.p, self.style.f
        cy = self.h * 0.50
        digits = f.display(max(26, int(self.h * 0.30)))
        columns = (self.w * 0.22, self.w * 0.50, self.w * 0.78)
        values = (self.hours, self.minutes, self.seconds)

        for index, (x, value) in enumerate(zip(columns, values)):
            field = self.FIELDS[index][0]
            self.create_text(x, cy, text="%02d" % value, fill=p.text, font=digits)
            self.create_text(x + self.w * 0.09, cy + self.h * 0.06,
                             text=self.LABELS[index], fill=p.text_faint,
                             font=f.tiny(9), anchor="w")
            up_y, down_y = cy - self.h * 0.30, cy + self.h * 0.30
            icons.draw(self, "chevron_up", x, up_y, 24, p.accent, width=2)
            icons.draw(self, "chevron_down", x, down_y, 24, p.accent, width=2)
            self._zones.append((x - 30, up_y - 18, x + 30, up_y + 18, field, +1))
            self._zones.append((x - 30, down_y - 18, x + 30, down_y + 18, field, -1))
            if index < 2:
                self.create_text((x + columns[index + 1]) / 2.0, cy,
                                 text=":", fill=p.text_dim, font=digits)

    def set_seconds(self, seconds: int, notify: bool = False) -> None:
        total = max(0, min(99 * 3600 + 59 * 60 + 59, int(seconds)))
        self.hours, remainder = divmod(total, 3600)
        self.minutes, self.seconds = divmod(remainder, 60)
        self.redraw()
        if notify and self.command:
            self.command(self.total_seconds)

    def _adjust(self, field: str, direction: int) -> None:
        limits = dict(self.FIELDS)
        current = getattr(self, field)
        ceiling = limits[field]
        setattr(self, field, (current + direction) % (ceiling + 1))
        self.redraw()
        if self.command:
            self.command(self.total_seconds)

    def _on_click(self, event) -> None:
        for x1, y1, x2, y2, field, direction in self._zones:
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self._adjust(field, direction)
                return

    def _wheel_at(self, event, direction: int) -> None:
        if event.x < self.w * 0.36:
            field = "hours"
        elif event.x < self.w * 0.64:
            field = "minutes"
        else:
            field = "seconds"
        self._adjust(field, direction)

    def _on_wheel(self, event) -> None:
        self._wheel_at(event, 1 if getattr(event, "delta", 0) > 0 else -1)


class Chip(Control):
    """A small tappable pill - timer presets, city suggestions."""

    def __init__(self, parent, style: Style, text: str,
                 command: Optional[Callable[[], None]] = None,
                 width: int = 78, height: int = 32, selected: bool = False,
                 bg: Optional[str] = None, **kw):
        super().__init__(parent, style, width, height, bg=bg, **kw)
        self.text = text
        self.command = command
        self.selected = bool(selected)
        self._pressed = False
        self.configure(cursor="hand2")
        self.bind("<ButtonPress-1>", lambda e: self._set_pressed(True))
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Leave>", lambda e: self._set_pressed(False))
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        p = self.style.p
        fill = p.accent if self.selected else p.surface_alt
        if self._pressed:
            fill = pressed(fill, p)
        round_rect(self, 1, 1, self.w - 1, self.h - 1, (self.h - 2) / 2.0,
                   fill=fill, outline=fill)
        self.create_text(self.w / 2.0, self.h / 2.0, text=self.text,
                         fill=p.accent_text if self.selected else p.accent,
                         font=self.style.f.body(11))

    def set_selected(self, value: bool) -> None:
        value = bool(value)
        if value != self.selected:
            self.selected = value
            self.redraw()

    def set_text(self, text: str) -> None:
        self.text = text
        self.redraw()

    def _set_pressed(self, value: bool) -> None:
        self._pressed = value
        self.redraw()

    def _on_release(self, event) -> None:
        was = self._pressed
        self._set_pressed(False)
        if was and self.command and 0 <= event.x <= self.w and 0 <= event.y <= self.h:
            self.command()

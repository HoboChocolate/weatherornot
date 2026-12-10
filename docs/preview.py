#!/usr/bin/env python3
"""
Draw an SVG preview of the app's screens, using the real palette.

This is a drawing of the design, not a screenshot - it imports
``ui.theme`` so every colour and measurement comes from the app itself, and
is regenerated rather than hand-maintained:

    python3 docs/preview.py > docs/preview.svg
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "desktop"))

from core import moon  # noqa: E402
from ui.theme import DARK, LIGHT, mix  # noqa: E402

W, H = 390, 720          # the real window size
HEADER, NAV = 56, 64
GAP, PAD = 34, 26
SCALE = 0.50

out = []


def e(tag, **kw):
    body = kw.pop("_body", None)
    attrs = " ".join('%s="%s"' % (k.replace("_", "-"), v) for k, v in kw.items())
    if body is None:
        out.append("<%s %s/>" % (tag, attrs))
    else:
        out.append("<%s %s>%s</%s>" % (tag, attrs, body, tag))


def rect(x, y, w, h, fill, r=0, **kw):
    e("rect", x=x, y=y, width=w, height=h, rx=r, fill=fill, **kw)


def text(x, y, body, fill, size=12, weight="normal", anchor="start", op=1.0):
    e("text", x=x, y=y, fill=fill, font_size=size, font_weight=weight,
      text_anchor=anchor, opacity=op,
      font_family="Inter, Ubuntu, DejaVu Sans, sans-serif",
      _body=body.replace("&", "&amp;").replace("<", "&lt;"))


def circle(cx, cy, r, fill, **kw):
    e("circle", cx=cx, cy=cy, r=r, fill=fill, **kw)


def pill(x, y, w, h, fill):
    rect(x, y, w, h, fill, r=h / 2.0)


# --------------------------------------------------------------------------
# shared chrome
# --------------------------------------------------------------------------

def moon_badge(p, cx, cy, radius, when=None):
    """The phase indicator, using core.moon so it matches the app exactly."""
    lit = moon.illumination(when)
    waxing = moon.is_waxing(when)
    halo = mix(p.sky_top, "#000000", 0.42)
    circle(cx, cy, radius + 5, halo)
    unlit = mix(halo, "#FFFFFF", 0.24)
    glow = mix(halo, "#FFFFFF", 0.92)
    drawn = 0.07 if 0.004 < lit < 0.07 else lit
    circle(cx, cy, radius, unlit)
    points = moon.outline(cx, cy, radius, drawn, waxing)
    if points:
        if drawn > 0.985:
            circle(cx, cy, radius, glow)
        else:
            e("polygon", points=" ".join(
                "%.2f,%.2f" % (points[i], points[i + 1])
                for i in range(0, len(points), 2)), fill=glow)
    circle(cx, cy, radius, "none", stroke=mix(unlit, glow, 0.18),
           stroke_width=1)


def chrome(p, title, active_index, clock="3:14 AM"):
    rect(0, 0, W, H, p.bg)
    rect(0, 0, W, HEADER, p.nav_bg)
    text(PAD - 10, 36, title, p.text, 19, "bold")
    text(W - PAD + 10, 36, clock, p.text_dim, 12, anchor="end")

    rect(0, H - NAV, W, NAV, p.nav_bg)
    e("line", x1=0, y1=H - NAV, x2=W, y2=H - NAV, stroke=p.divider, stroke_width=1)
    labels = ("Alarm", "Timer", "Stopwatch", "World", "Settings")
    slot = W / 5.0
    for index, label in enumerate(labels):
        cx = slot * (index + 0.5)
        on = index == active_index
        colour = p.accent if on else p.nav_inactive
        cy = H - NAV + 24
        if index == 0:
            circle(cx, cy + 2, 9, "none", stroke=colour, stroke_width=2)
            e("line", x1=cx, y1=cy + 2, x2=cx, y2=cy - 3, stroke=colour,
              stroke_width=2, stroke_linecap="round")
            e("line", x1=cx, y1=cy + 2, x2=cx + 5, y2=cy + 2, stroke=colour,
              stroke_width=2, stroke_linecap="round")
            for side in (-1, 1):
                e("line", x1=cx + side * 7, y1=cy - 8, x2=cx + side * 11,
                  y2=cy - 13, stroke=colour, stroke_width=2,
                  stroke_linecap="round")
        elif index == 1:
            circle(cx, cy + 2, 9, "none", stroke=colour, stroke_width=2)
            e("line", x1=cx - 4, y1=cy - 11, x2=cx + 4, y2=cy - 11,
              stroke=colour, stroke_width=2, stroke_linecap="round")
            e("line", x1=cx, y1=cy + 2, x2=cx + 5, y2=cy - 4, stroke=colour,
              stroke_width=2, stroke_linecap="round")
        elif index == 2:
            circle(cx, cy + 3, 9, "none", stroke=colour, stroke_width=2)
            e("line", x1=cx, y1=cy - 12, x2=cx, y2=cy - 7, stroke=colour,
              stroke_width=2, stroke_linecap="round")
            e("line", x1=cx, y1=cy + 3, x2=cx, y2=cy - 3, stroke=colour,
              stroke_width=2, stroke_linecap="round")
        elif index == 3:
            circle(cx, cy, 10, "none", stroke=colour, stroke_width=2)
            e("ellipse", cx=cx, cy=cy, rx=4.5, ry=10, fill="none",
              stroke=colour, stroke_width=1.5)
            e("line", x1=cx - 10, y1=cy, x2=cx + 10, y2=cy, stroke=colour,
              stroke_width=1.5)
        else:
            circle(cx, cy, 6, "none", stroke=colour, stroke_width=2)
            for step in range(8):
                import math
                angle = step * math.pi / 4.0
                e("line", x1=cx + math.cos(angle) * 7, y1=cy + math.sin(angle) * 7,
                  x2=cx + math.cos(angle) * 11, y2=cy + math.sin(angle) * 11,
                  stroke=colour, stroke_width=2, stroke_linecap="round")
        text(cx, H - NAV + 48, label, colour, 9, "bold" if on else "normal",
             anchor="middle")


def switch(x, y, on, p, w=52, h=30):
    pill(x, y, w, h, p.accent if on else p.switch_off)
    circle(x + (w - h / 2.0 - 2 if on else h / 2.0 + 2), y + h / 2.0,
           h / 2.0 - 3, "#FFFFFF")


def slider(x, y, w, fraction, p):
    cy = y + 6
    pill(x, cy - 3, w, 6, p.switch_off)
    if fraction > 0:
        pill(x, cy - 3, w * fraction, 6, p.accent)
    circle(x + w * fraction, cy, 11, "#FFFFFF", stroke=p.accent, stroke_width=2)


# --------------------------------------------------------------------------
# screens
# --------------------------------------------------------------------------

def alarm_screen(p):
    chrome(p, "Alarm", 0)
    y = HEADER + 12

    rect(PAD - 12, y, W - (PAD - 12) * 2, 128, p.surface, r=14)
    text(PAD + 2, y + 50, "5:40 AM", p.text, 40, "bold")
    text(PAD + 2, y + 72, "Work  -  Today  -  in 2h 26m", p.text_dim, 11)
    text(PAD + 2, y + 95, "Snow day - Work rings 50 min early", p.accent, 11, "bold")
    text(PAD + 2, y + 113, '10.0 cm (3.9") of new snow forecast overnight.',
         p.text_dim, 9.5)
    y += 128 + 18

    text(PAD - 12, y + 4, "ALARMS", p.text_faint, 9, "bold")
    pill(W - PAD - 74, y - 12, 86, 32, mix(p.surface, p.accent, 0.18))
    text(W - PAD - 31, y + 9, "+ New", p.accent, 11, "bold", anchor="middle")
    y += 22

    rows = [("6:30", "AM", "Work", "Mon-Fri", True, True, 30),
            ("5:15", "AM", "School run", "Mon-Fri  -  Dec 24", True, True, 45),
            ("5:00", "AM", "Gym", "Tue Thu", False, False, 0)]
    for time_text, half, label, schedule, on, snow, lead in rows:
        height = 74 if snow else 60
        rect(PAD - 12, y, W - (PAD - 12) * 2, height, p.surface, r=14)
        fg = p.text if on else p.text_faint
        text(PAD + 2, y + 34, time_text, fg, 27, "bold")
        text(PAD + 68, y + 34, half, p.text_dim if on else p.text_faint, 12)
        text(PAD + 2, y + 52, "%s  -  %s" % (label, schedule),
             p.text_dim if on else p.text_faint, 9.5)
        if snow:
            import math as _m
            fx, fy, arm = PAD + 8, y + 65, 5.0
            for spoke in range(3):
                a = spoke * _m.pi / 3.0
                e("line", x1=fx - _m.cos(a) * arm, y1=fy - _m.sin(a) * arm,
                  x2=fx + _m.cos(a) * arm, y2=fy + _m.sin(a) * arm,
                  stroke=p.accent, stroke_width=1.2, stroke_linecap="round")
            text(PAD + 18, y + 68,
                 "up to %d min early on a snow day" % lead, p.accent, 9)
        switch(W - PAD - 42, y + height / 2.0 - 15, on, p)
        y += height + 8

    # the weather picture
    art_h = 118
    y = H - NAV - art_h - 16
    e("defs", _body=(
        '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%%" stop-color="%s"/>'
        '<stop offset="100%%" stop-color="%s"/></linearGradient>'
        % (p.sky_top, p.sky_bottom)))
    e("clipPath", id="artclip",
      _body='<rect x="%d" y="%d" width="%d" height="%d" rx="14"/>'
            % (PAD - 12, y, W - (PAD - 12) * 2, art_h))
    out.append('<g clip-path="url(#artclip)">')
    rect(PAD - 12, y, W - (PAD - 12) * 2, art_h, "url(#sky)")
    rect(PAD - 12, y + art_h * 0.82, W - (PAD - 12) * 2, art_h * 0.18, p.snow)
    e("ellipse", cx=W * 0.20, cy=y + art_h * 0.84, rx=70, ry=16, fill=p.snow)
    e("ellipse", cx=W * 0.78, cy=y + art_h * 0.86, rx=72, ry=15, fill=p.snow)
    moon_badge(p, PAD - 12 + (W - (PAD - 12) * 2) - 25, y + 24, 13)
    cx, cy, size = W * 0.46, y + art_h * 0.30, art_h * 0.26
    e("ellipse", cx=cx - size * 0.7, cy=cy + size * 0.2, rx=size * 0.62,
      ry=size * 0.5, fill=p.cloud)
    e("ellipse", cx=cx, cy=cy - size * 0.15, rx=size * 0.68, ry=size * 0.6,
      fill=p.cloud)
    e("ellipse", cx=cx + size * 0.65, cy=cy + size * 0.2, rx=size * 0.58,
      ry=size * 0.48, fill=p.cloud)
    rect(cx - size * 1.2, cy + size * 0.15, size * 2.4, size * 0.55, p.cloud,
         r=size * 0.27)
    flakes = [(0.10, 0.52, 2.6), (0.22, 0.70, 1.9), (0.31, 0.40, 2.2),
              (0.40, 0.74, 1.7), (0.52, 0.56, 2.8), (0.61, 0.78, 2.0),
              (0.70, 0.46, 2.4), (0.80, 0.66, 1.8), (0.88, 0.54, 2.5),
              (0.17, 0.86, 1.6), (0.45, 0.90, 1.9), (0.74, 0.88, 1.7)]
    for fx, fy, fr in flakes:
        circle(PAD - 12 + (W - (PAD - 12) * 2) * fx, y + art_h * fy, fr, p.snow)
    scrim = mix(p.sky_bottom, "#000000", 0.45 if p.is_dark else 0.35)
    rect(PAD - 4, y + art_h - 44, 224, 38, scrim, r=10)
    text(PAD + 6, y + art_h - 19, "19°", "#FFFFFF", 19, "bold")
    text(PAD + 56, y + art_h - 26, "Heavy snow", "#FFFFFF", 11, "bold")
    text(PAD + 56, y + art_h - 12, "feels 4°F  -  12 mph",
         mix("#FFFFFF", p.sky_bottom, 0.35), 9)
    out.append('</g>')


def timer_screen(p):
    chrome(p, "Timer", 1)
    cx, cy, r = W / 2.0, HEADER + 230, 118
    circle(cx, cy, r, "none", stroke=p.surface_alt, stroke_width=11)
    import math
    fraction = 0.68
    angle = -math.pi / 2 + 2 * math.pi * fraction
    large = 1 if fraction > 0.5 else 0
    e("path", d="M %f %f A %f %f 0 %d 1 %f %f" % (
        cx, cy - r, r, r, large, cx + r * math.cos(angle), cy + r * math.sin(angle)),
      fill="none", stroke=p.accent, stroke_width=11, stroke_linecap="round")
    text(cx, cy + 12, "3:12", p.text, 46, "bold", anchor="middle")
    text(cx, cy + 40, "ends at 3:17 AM", p.text_dim, 11, anchor="middle")

    by = H - NAV - 100
    circle(W * 0.26, by, 31, p.surface_alt)
    for sign in (-1, 1):
        e("line", x1=W * 0.26 - 7 * sign, y1=by - 7, x2=W * 0.26 + 7 * sign,
          y2=by + 7, stroke=p.text, stroke_width=2, stroke_linecap="round")
    circle(W * 0.50, by, 39, p.accent)
    rect(W * 0.50 - 11, by - 13, 7, 26, p.accent_text, r=2)
    rect(W * 0.50 + 4, by - 13, 7, 26, p.accent_text, r=2)
    pill(W * 0.70, by - 31, 86, 62, p.surface_alt)
    text(W * 0.70 + 43, by + 5, "+1 min", p.text, 13, "bold", anchor="middle")

    text(W / 2.0, HEADER + 56, "Kitchen timer", p.text_dim, 12, anchor="middle")


def world_screen(p):
    chrome(p, "World Clock", 3)
    y = HEADER + 16
    text(PAD - 12, y + 4, "CITIES", p.text_faint, 9, "bold")
    y += 18
    cities = [("Today, same time", "Billings", "3:14", "AM"),
              ("Today, +2HRS", "New York", "5:14", "AM"),
              ("Today, +7HRS", "London", "10:14", "AM"),
              ("Today, +16HRS", "Tokyo", "7:14", "PM"),
              ("Today, +18HRS", "Sydney", "9:14", "PM")]
    for offset, name, time_text, half in cities:
        rect(PAD - 12, y, W - (PAD - 12) * 2, 66, p.surface, r=14)
        text(PAD + 2, y + 24, offset, p.text_dim, 9.5)
        text(PAD + 2, y + 46, name, p.text, 15, "bold")
        text(W - PAD - 24, y + 42, time_text, p.text, 26, "bold", anchor="end")
        text(W - PAD - 18, y + 42, half, p.text_dim, 10)
        y += 74


def settings_screen(p):
    chrome(p, "Settings", 4)
    y = HEADER + 18

    text(PAD - 12, y, "APPEARANCE", p.text_faint, 9, "bold")
    y += 10
    rect(PAD - 12, y, W - (PAD - 12) * 2, 148, p.surface, r=14)
    text(PAD + 2, y + 32, "Theme", p.text, 12)
    pill(W - PAD - 178, y + 15, 190, 32, p.surface_alt)
    for index, label in enumerate(("System", "Light", "Dark")):
        sw = 190 / 3.0
        sx = W - PAD - 178 + index * sw
        if index == 0:
            pill(sx + 3, y + 18, sw - 6, 26, p.accent)
        text(sx + sw / 2.0, y + 36, label,
             p.accent_text if index == 0 else p.text_dim, 10, anchor="middle")
    text(PAD + 2, y + 76, "24-hour clock", p.text, 12)
    switch(W - PAD - 42, y + 61, False, p)
    text(PAD + 2, y + 120, "Animate the weather", p.text, 12)
    switch(W - PAD - 42, y + 105, True, p)
    y += 148 + 20

    text(PAD - 12, y, "SNOW RULES", p.text_faint, 9, "bold")
    y += 10
    rect(PAD - 12, y, W - (PAD - 12) * 2, 186, p.surface, r=14)
    text(PAD + 2, y + 24, "New snow that counts: 0.4 in", p.text_dim, 10)
    slider(PAD + 2, y + 36, W - PAD * 2 - 4, 0.12, p)
    text(PAD + 2, y + 84, "Ice alone is enough", p.text, 12)
    switch(W - PAD - 42, y + 69, True, p)
    text(PAD + 2, y + 128, "More time when it's heavier", p.text, 12)
    switch(W - PAD - 42, y + 113, True, p)
    text(PAD + 2, y + 164, "No forecast? Wake early anyway", p.text, 12)
    switch(W - PAD - 42, y + 149, False, p)
    y += 186 + 20

    pill(PAD - 12, y, W - (PAD - 12) * 2, 44, p.accent)
    text(W / 2.0, y + 28, "Check the forecast now", p.accent_text, 12, "bold",
         anchor="middle")


# --------------------------------------------------------------------------

def editor_screen(p):
    """The alarm editor, scrolled down to the sound and snooze controls."""
    chrome(p, "Alarm", 0)
    y = HEADER + 12

    # the tail of the calendar card, so this reads as a scrolled view
    rect(PAD - 12, y, W - (PAD - 12) * 2, 52, p.surface, r=14)
    column = (W - (PAD - 12) * 2) / 7.0
    for col in range(7):
        cx = PAD - 12 + column * (col + 0.5)
        day = 20 + col
        if day == 24:
            circle(cx, y + 24, 13, p.accent)
            text(cx, y + 28, str(day), p.accent_text, 11, anchor="middle")
        else:
            text(cx, y + 28, str(day), p.text, 11, anchor="middle")
    y += 52 + 10

    rect(PAD - 12, y, W - (PAD - 12) * 2, 196, p.surface, r=14)
    text(PAD + 2, y + 24, "Sound", p.text_dim, 10)
    text(PAD + 2, y + 40, "Tap to hear it.", p.text_faint, 9)
    tones = (("Chime", False), ("Beep", False), ("Bells", True),
             ("Pulse", False), ("Sunrise", False))
    for index, (label, on) in enumerate(tones):
        col, row = index % 3, index // 3
        x = PAD - 12 + col * 99
        ty = y + 52 + row * 37
        pill(x, ty, 94, 32, p.accent if on else p.surface_alt)
        text(x + 47, ty + 21, label, p.accent_text if on else p.accent, 11,
             anchor="middle")

    text(PAD + 2, y + 142, "Snooze", p.text_dim, 10)
    sy = y + 152
    pill(PAD - 12, sy, W - (PAD - 12) * 2, 34, p.surface_alt)
    wide = (W - (PAD - 12) * 2) / 4.0
    for index, label in enumerate(("1 min", "5 min", "10 min", "30 min")):
        sx = PAD - 12 + index * wide
        if index == 1:
            pill(sx + 3, sy + 3, wide - 6, 28, p.accent)
        text(sx + wide / 2.0, sy + 22, label,
             p.accent_text if index == 1 else p.text_dim, 11, anchor="middle")
    y += 196 + 10

    rect(PAD - 12, y, W - (PAD - 12) * 2, 96, p.surface, r=14)
    text(PAD + 2, y + 28, "Wake early when it snows", p.text, 12)
    switch(W - PAD - 42, y + 13, True, p)
    text(PAD + 2, y + 62, "Wake 45 minutes early on a snow day", p.text_dim, 10)
    slider(PAD + 2, y + 72, W - PAD * 2 - 4, 0.35, p)


SCREENS = [
    ("Alarm  -  dark", DARK, alarm_screen),
    ("Alarm editor  -  dark", DARK, editor_screen),
    ("Timer  -  dark", DARK, timer_screen),
    ("World clock  -  light", LIGHT, world_screen),
    ("Settings  -  light", LIGHT, settings_screen),
]
CAPTION = 30
COLUMNS = len(SCREENS)


def main() -> int:
    total_w = COLUMNS * W + (COLUMNS + 1) * GAP
    total_h = H + CAPTION + GAP * 2
    pieces = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<svg xmlns="http://www.w3.org/2000/svg" '
              'viewBox="0 0 %d %d" width="%d" height="%d">'
              % (total_w, total_h, int(total_w * SCALE), int(total_h * SCALE)),
              '<rect width="%d" height="%d" fill="#0A0F13"/>' % (total_w, total_h)]

    for index, (label, palette, drawer) in enumerate(SCREENS):
        x = GAP + index * (W + GAP)
        pieces.append('<g transform="translate(%d,%d)">' % (x, GAP))
        pieces.append('<clipPath id="phone%d">'
                      '<rect width="%d" height="%d" rx="26"/></clipPath>' % (index, W, H))
        pieces.append('<g clip-path="url(#phone%d)">' % index)
        del out[:]
        drawer(palette)
        pieces.extend(out)
        pieces.append('</g>')
        pieces.append('<rect width="%d" height="%d" rx="26" fill="none" '
                      'stroke="#2A363F" stroke-width="2"/>' % (W, H))
        pieces.append('<text x="%d" y="%d" fill="#8A9AA6" font-size="17" '
                      'text-anchor="middle" font-family="Inter, Ubuntu, '
                      'DejaVu Sans, sans-serif">%s</text>'
                      % (W / 2, H + 24, label))
        pieces.append('</g>')

    pieces.append('</svg>')
    sys.stdout.write("\n".join(pieces) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

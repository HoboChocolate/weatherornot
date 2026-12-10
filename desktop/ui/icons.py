"""
Icons, drawn with canvas primitives.

No image files and no icon font, so nothing can fail to load and the whole
app stays a single folder of Python. Every function draws into an existing
canvas, centred on (cx, cy), inside a box ``size`` across, and returns the
item ids it made so a caller can recolour or delete them.
"""

from __future__ import annotations

import math
from typing import List


def _ring(canvas, cx, cy, radius, colour, width=2, **kw) -> int:
    return canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                              outline=colour, width=width, fill="", **kw)


def _line(canvas, x1, y1, x2, y2, colour, width=2, **kw) -> int:
    return canvas.create_line(x1, y1, x2, y2, fill=colour, width=width,
                              capstyle="round", **kw)


def alarm(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    """A bedside alarm clock: face, hands, two bells."""
    r = size * 0.36
    items = [_ring(canvas, cx, cy + size * 0.06, r, colour, width, **kw)]
    items.append(_line(canvas, cx, cy + size * 0.06, cx, cy - size * 0.10, colour, width, **kw))
    items.append(_line(canvas, cx, cy + size * 0.06, cx + size * 0.16, cy + size * 0.06,
                       colour, width, **kw))
    for direction in (-1, 1):
        items.append(_line(canvas,
                           cx + direction * r * 0.72, cy - size * 0.22,
                           cx + direction * r * 1.18, cy - size * 0.46,
                           colour, width, **kw))
    return items


def timer(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    """An hourglass-ish countdown: ring, top stem, a hand at 1 o'clock."""
    r = size * 0.36
    items = [_ring(canvas, cx, cy + size * 0.05, r, colour, width, **kw)]
    items.append(_line(canvas, cx - size * 0.13, cy - size * 0.38,
                       cx + size * 0.13, cy - size * 0.38, colour, width, **kw))
    items.append(_line(canvas, cx, cy - size * 0.38, cx, cy - size * 0.31, colour, width, **kw))
    items.append(_line(canvas, cx, cy + size * 0.05,
                       cx + r * 0.6, cy - r * 0.42, colour, width, **kw))
    return items


def stopwatch(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    r = size * 0.34
    items = [_ring(canvas, cx, cy + size * 0.07, r, colour, width, **kw)]
    items.append(_line(canvas, cx, cy - size * 0.40, cx, cy - size * 0.27, colour, width, **kw))
    items.append(_line(canvas, cx - size * 0.11, cy - size * 0.40,
                       cx + size * 0.11, cy - size * 0.40, colour, width, **kw))
    items.append(_line(canvas, cx, cy + size * 0.07, cx, cy - size * 0.12, colour, width, **kw))
    items.append(_line(canvas, cx + r * 0.62, cy - r * 0.62,
                       cx + r * 0.88, cy - r * 0.88, colour, width, **kw))
    return items


def globe(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    r = size * 0.38
    items = [_ring(canvas, cx, cy, r, colour, width, **kw)]
    items.append(canvas.create_oval(cx - r * 0.45, cy - r, cx + r * 0.45, cy + r,
                                    outline=colour, width=max(1, width - 1), fill="", **kw))
    items.append(_line(canvas, cx - r, cy, cx + r, cy, colour, max(1, width - 1), **kw))
    items.append(canvas.create_arc(cx - r, cy - r * 1.5, cx + r, cy + r * 0.5,
                                   start=200, extent=140, style="arc",
                                   outline=colour, width=max(1, width - 1), **kw))
    return items


def gear(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    r = size * 0.26
    items = [_ring(canvas, cx, cy, r, colour, width, **kw)]
    for index in range(8):
        angle = index * math.pi / 4.0
        items.append(_line(canvas,
                           cx + math.cos(angle) * r * 1.05,
                           cy + math.sin(angle) * r * 1.05,
                           cx + math.cos(angle) * r * 1.55,
                           cy + math.sin(angle) * r * 1.55,
                           colour, width, **kw))
    return items


def plus(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    arm = size * 0.30
    return [_line(canvas, cx - arm, cy, cx + arm, cy, colour, width, **kw),
            _line(canvas, cx, cy - arm, cx, cy + arm, colour, width, **kw)]


def minus(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    arm = size * 0.30
    return [_line(canvas, cx - arm, cy, cx + arm, cy, colour, width, **kw)]


def close(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    arm = size * 0.26
    return [_line(canvas, cx - arm, cy - arm, cx + arm, cy + arm, colour, width, **kw),
            _line(canvas, cx + arm, cy - arm, cx - arm, cy + arm, colour, width, **kw)]


def check(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    return [canvas.create_line(cx - size * 0.26, cy + size * 0.02,
                               cx - size * 0.06, cy + size * 0.22,
                               cx + size * 0.28, cy - size * 0.22,
                               fill=colour, width=width, capstyle="round",
                               joinstyle="round", **kw)]


def play(canvas, cx, cy, size, colour, **kw) -> List[int]:
    s = size * 0.30
    return [canvas.create_polygon(cx - s * 0.75, cy - s, cx - s * 0.75, cy + s,
                                  cx + s, cy, fill=colour, outline="", **kw)]


def pause(canvas, cx, cy, size, colour, **kw) -> List[int]:
    s = size * 0.28
    bar = s * 0.42
    return [canvas.create_rectangle(cx - s * 0.75, cy - s, cx - s * 0.75 + bar, cy + s,
                                    fill=colour, outline="", **kw),
            canvas.create_rectangle(cx + s * 0.75 - bar, cy - s, cx + s * 0.75, cy + s,
                                    fill=colour, outline="", **kw)]


def stop(canvas, cx, cy, size, colour, **kw) -> List[int]:
    s = size * 0.24
    return [canvas.create_rectangle(cx - s, cy - s, cx + s, cy + s,
                                    fill=colour, outline="", **kw)]


def trash(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    w = size * 0.24
    items = [canvas.create_rectangle(cx - w, cy - size * 0.16,
                                     cx + w, cy + size * 0.30,
                                     outline=colour, width=width, fill="", **kw)]
    items.append(_line(canvas, cx - w * 1.35, cy - size * 0.16,
                       cx + w * 1.35, cy - size * 0.16, colour, width, **kw))
    items.append(_line(canvas, cx - w * 0.45, cy - size * 0.28,
                       cx + w * 0.45, cy - size * 0.28, colour, width, **kw))
    return items


def chevron(canvas, cx, cy, size, colour, direction="down", width=2, **kw) -> List[int]:
    s = size * 0.22
    points = {
        "down": ((cx - s, cy - s * 0.5), (cx, cy + s * 0.5), (cx + s, cy - s * 0.5)),
        "up": ((cx - s, cy + s * 0.5), (cx, cy - s * 0.5), (cx + s, cy + s * 0.5)),
        "left": ((cx + s * 0.5, cy - s), (cx - s * 0.5, cy), (cx + s * 0.5, cy + s)),
        "right": ((cx - s * 0.5, cy - s), (cx + s * 0.5, cy), (cx - s * 0.5, cy + s)),
    }[direction]
    flat = [coordinate for point in points for coordinate in point]
    return [canvas.create_line(*flat, fill=colour, width=width,
                               capstyle="round", joinstyle="round", **kw)]


def snowflake(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    arm = size * 0.34
    items = []
    for index in range(3):
        angle = index * math.pi / 3.0
        dx, dy = math.cos(angle) * arm, math.sin(angle) * arm
        items.append(_line(canvas, cx - dx, cy - dy, cx + dx, cy + dy, colour, width, **kw))
        for end in (-1, 1):
            tipx, tipy = cx + end * dx, cy + end * dy
            for spur in (-1, 1):
                branch = angle + spur * math.pi / 3.0
                items.append(_line(canvas, tipx, tipy,
                                   tipx - end * math.cos(branch) * arm * 0.34,
                                   tipy - end * math.sin(branch) * arm * 0.34,
                                   colour, max(1, width - 1), **kw))
    return items


def flag(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    h = size * 0.30
    items = [_line(canvas, cx - size * 0.16, cy - h, cx - size * 0.16, cy + h, colour, width, **kw)]
    items.append(canvas.create_polygon(
        cx - size * 0.16, cy - h,
        cx + size * 0.24, cy - h * 0.55,
        cx - size * 0.16, cy - h * 0.10,
        fill=colour, outline="", **kw))
    return items


def calendar(canvas, cx, cy, size, colour, width=2, **kw) -> List[int]:
    w, h = size * 0.30, size * 0.28
    items = [canvas.create_rectangle(cx - w, cy - h * 0.8, cx + w, cy + h,
                                     outline=colour, width=width, fill="", **kw)]
    items.append(_line(canvas, cx - w, cy - h * 0.25, cx + w, cy - h * 0.25,
                       colour, max(1, width - 1), **kw))
    for direction in (-1, 1):
        items.append(_line(canvas, cx + direction * w * 0.5, cy - h * 1.05,
                           cx + direction * w * 0.5, cy - h * 0.62, colour, width, **kw))
    return items


DRAWERS = {
    "alarm": alarm, "timer": timer, "stopwatch": stopwatch, "globe": globe,
    "gear": gear, "plus": plus, "minus": minus, "close": close, "check": check,
    "play": play, "pause": pause, "stop": stop, "trash": trash,
    "snowflake": snowflake, "flag": flag, "calendar": calendar,
}


def draw(canvas, name, cx, cy, size, colour, **kw) -> List[int]:
    """Draw any named icon. Unknown names draw nothing rather than crashing."""
    if name in ("chevron_down", "chevron_up", "chevron_left", "chevron_right"):
        return chevron(canvas, cx, cy, size, colour,
                       direction=name.split("_", 1)[1], **kw)
    drawer = DRAWERS.get(name)
    if drawer is None:
        return []
    return drawer(canvas, cx, cy, size, colour, **kw)

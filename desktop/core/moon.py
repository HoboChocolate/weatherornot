"""
Moon phase.

A mean-lunation model (days since a known new moon, divided by the average
month) is easy but drifts: the Moon's orbit is elliptical, so a real new
moon can fall half a day either side of the average, and on those days the
model names the wrong phase. Calling a last quarter a waning gibbous is the
kind of small wrongness that is worse than showing nothing.

So this uses the standard low-precision series from Meeus' *Astronomical
Algorithms* (chapter 48): work out the Moon's phase angle from the Sun's
mean anomaly, the Moon's mean anomaly and their mean elongation, then take
the illuminated fraction from that. Six correction terms, no tables, and
the lit fraction lands within a fraction of a percent - which is far better
than a thumbnail-sized crescent can show.

Checked against the published times for December 2026 in tests/test_moon.py.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import List, Optional, Tuple

SYNODIC_MONTH = 29.530588853      # the average new-moon-to-new-moon, in days

NEW = "New moon"
WAXING_CRESCENT = "Waxing crescent"
FIRST_QUARTER = "First quarter"
WAXING_GIBBOUS = "Waxing gibbous"
FULL = "Full moon"
WANING_GIBBOUS = "Waning gibbous"
LAST_QUARTER = "Last quarter"
WANING_CRESCENT = "Waning crescent"

# How close to exactly new, quarter or full still gets that name. These are
# in illuminated fraction, not days, so they stay honest near the quarters
# where the lit fraction changes fastest.
NEW_EDGE = 0.02
FULL_EDGE = 0.98
QUARTER_EDGE = 0.03


def julian_day(when: datetime) -> float:
    """Julian Day number for a UTC datetime."""
    when = _as_utc(when)
    year, month = when.year, when.month
    day = (when.day + (when.hour + when.minute / 60.0
                       + (when.second + when.microsecond / 1e6) / 3600.0) / 24.0)
    if month <= 2:
        year -= 1
        month += 12
    century = year // 100
    gregorian = 2 - century + century // 4
    return (int(365.25 * (year + 4716)) + int(30.6001 * (month + 1))
            + day + gregorian - 1524.5)


def _elements(when: datetime) -> Tuple[float, float, float]:
    """Mean elongation, Sun's mean anomaly, Moon's mean anomaly, in degrees."""
    t = (julian_day(when) - 2451545.0) / 36525.0
    elongation = (297.8501921 + 445267.1114034 * t - 0.0018819 * t ** 2
                  + t ** 3 / 545868.0 - t ** 4 / 113065000.0)
    sun_anomaly = (357.5291092 + 35999.0502909 * t - 0.0001536 * t ** 2
                   + t ** 3 / 24490000.0)
    moon_anomaly = (134.9633964 + 477198.8675055 * t + 0.0087414 * t ** 2
                    + t ** 3 / 69699.0 - t ** 4 / 14712000.0)
    return elongation % 360.0, sun_anomaly % 360.0, moon_anomaly % 360.0


def phase_angle(when: Optional[datetime] = None) -> float:
    """Sun-Moon-Earth angle in degrees: 180 at new moon, 0 at full."""
    when = _as_utc(when)
    elongation, sun_anomaly, moon_anomaly = _elements(when)
    d = math.radians(elongation)
    m = math.radians(sun_anomaly)
    mp = math.radians(moon_anomaly)
    angle = (180.0 - elongation
             - 6.289 * math.sin(mp)
             + 2.100 * math.sin(m)
             - 1.274 * math.sin(2 * d - mp)
             - 0.658 * math.sin(2 * d)
             - 0.214 * math.sin(2 * mp)
             - 0.110 * math.sin(d))
    return angle % 360.0


def illumination(when: Optional[datetime] = None) -> float:
    """Fraction of the disc that is lit, 0.0 at new to 1.0 at full."""
    return (1.0 + math.cos(math.radians(phase_angle(when)))) / 2.0


def is_waxing(when: Optional[datetime] = None) -> bool:
    """True while the lit part is growing - lit on the right up north."""
    elongation, _sun, _moon = _elements(_as_utc(when))
    return elongation < 180.0


def phase(when: Optional[datetime] = None) -> float:
    """Where we are in the cycle: 0.0 new, 0.25 first quarter, 0.5 full."""
    elongation, _sun, _moon = _elements(_as_utc(when))
    return elongation / 360.0


def age_days(when: Optional[datetime] = None) -> float:
    """Roughly how many days since the last new moon."""
    return phase(when) * SYNODIC_MONTH


def name(when: Optional[datetime] = None) -> str:
    when = _as_utc(when)
    lit = illumination(when)
    waxing = is_waxing(when)
    if lit <= NEW_EDGE:
        return NEW
    if lit >= FULL_EDGE:
        return FULL
    if abs(lit - 0.5) <= QUARTER_EDGE:
        return FIRST_QUARTER if waxing else LAST_QUARTER
    if lit < 0.5:
        return WAXING_CRESCENT if waxing else WANING_CRESCENT
    return WAXING_GIBBOUS if waxing else WANING_GIBBOUS


def summary(when: Optional[datetime] = None) -> Tuple[str, float, bool]:
    """(name, illuminated fraction, waxing) in one call."""
    when = _as_utc(when)
    return name(when), illumination(when), is_waxing(when)


def outline(cx: float, cy: float, radius: float, lit: float, waxing: bool,
            steps: int = 24) -> Optional[List[float]]:
    """Points tracing the lit part of the disc, for a canvas polygon.

    The lit region is bounded by a semicircular limb on one side and the
    terminator on the other. The terminator is half an ellipse whose width
    shrinks to nothing at the quarters - which is what turns a crescent into
    a gibbous as the month goes on - and crosses to the far side once more
    than half the disc is lit.

    Returns a flat [x1, y1, x2, y2, ...] list, or None when there is
    effectively nothing lit to draw.
    """
    lit = max(0.0, min(1.0, lit))
    if lit < 0.02:
        return None

    side = 1.0 if waxing else -1.0           # +1 means lit on the right
    waist = radius * abs(1.0 - 2.0 * lit)    # terminator half-width
    direction = 1.0 if lit < 0.5 else -1.0   # crescent stays on the lit side

    points: List[float] = []
    for step in range(steps + 1):            # outer limb, top to bottom
        angle = math.pi * step / steps
        points.extend([cx + side * radius * math.sin(angle),
                       cy - radius * math.cos(angle)])
    for step in range(steps, -1, -1):        # terminator, back up
        angle = math.pi * step / steps
        points.extend([cx + side * direction * waist * math.sin(angle),
                       cy - radius * math.cos(angle)])
    return points


def _as_utc(when: Optional[datetime] = None) -> datetime:
    if when is None:
        return datetime.now(timezone.utc)
    if when.tzinfo is None:
        return when.replace(tzinfo=timezone.utc)
    return when.astimezone(timezone.utc)

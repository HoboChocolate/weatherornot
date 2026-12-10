"""
Pure decision logic for Weather Or Not.

This module is deliberately free of network, GUI and OS calls: it takes
weather samples in, and returns a decision out. That makes it the one
place where "should we wake up early?" is answered, and the reference
implementation to port to Kotlin (Android) and Swift (iOS).

See RULES.md at the repo root for the plain-English version of these rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

# WMO weather codes (the standard Open-Meteo and most providers report).
SNOW_CODES = {71, 73, 75, 77, 85, 86}      # snow fall / grains / snow showers
ICE_CODES = {56, 57, 66, 67}               # freezing drizzle / freezing rain
SEVERITY_ORDER = ("none", "light", "moderate", "heavy")

CM_PER_INCH = 2.54


@dataclass
class HourSample:
    """One hour of weather at the alarm's location."""

    time: datetime
    temperature_c: Optional[float] = None
    precipitation_mm: Optional[float] = None
    snowfall_cm: Optional[float] = None
    snow_depth_cm: Optional[float] = None
    weather_code: Optional[int] = None


@dataclass
class Thresholds:
    """Everything tunable about the decision, in one place."""

    # How much new snow during the window before we call it a snow day.
    snow_cm: float = 1.0
    # Freezing rain / drizzle at any point in the window is enough on its own.
    # Ice is worse than snow for clearing a car, so this defaults to on.
    ice_triggers_alone: bool = True
    # "Glaze" catch-all: measurable precip while at or below freezing, even if
    # the provider never labels it as snow or ice.
    glaze_precip_mm: float = 0.2
    glaze_temp_c: float = 0.5
    # Standing snow that got deeper overnight (catches drifting and blowing
    # snow that fell just outside the window).
    depth_increase_cm: float = 1.0
    # Severity multiples of snow_cm, and the extra minutes each one buys.
    moderate_multiple: float = 2.0
    heavy_multiple: float = 4.0
    moderate_bonus_minutes: int = 10
    heavy_bonus_minutes: int = 20
    # If the forecast can't be fetched, do we wake early anyway?
    # Default off: a missed early alarm costs you some scrambling, a false
    # early alarm costs you sleep every time the network hiccups.
    wake_early_on_data_failure: bool = False

    @classmethod
    def from_imperial(cls, snow_inches: float = 0.4, **kwargs) -> "Thresholds":
        return cls(snow_cm=snow_inches * CM_PER_INCH, **kwargs)


@dataclass
class Decision:
    """The answer, plus enough detail to explain itself at 5am."""

    trigger: bool
    severity: str = "none"
    reasons: List[str] = field(default_factory=list)
    extra_minutes: int = 0
    total_snow_cm: float = 0.0
    depth_change_cm: float = 0.0
    ice_seen: bool = False
    hours_considered: int = 0
    data_ok: bool = True
    headline: str = ""

    @property
    def total_snow_inches(self) -> float:
        return self.total_snow_cm / CM_PER_INCH

    def as_dict(self) -> dict:
        return {
            "trigger": self.trigger,
            "severity": self.severity,
            "reasons": list(self.reasons),
            "extra_minutes": self.extra_minutes,
            "total_snow_cm": round(self.total_snow_cm, 2),
            "total_snow_inches": round(self.total_snow_inches, 2),
            "depth_change_cm": round(self.depth_change_cm, 2),
            "ice_seen": self.ice_seen,
            "hours_considered": self.hours_considered,
            "data_ok": self.data_ok,
            "headline": self.headline,
        }


def _worse(a: str, b: str) -> str:
    return a if SEVERITY_ORDER.index(a) >= SEVERITY_ORDER.index(b) else b


def _fmt_hour(when: datetime) -> str:
    """Portable "3 am" / "11 pm" - avoids the glibc-only %-I."""
    hour = when.hour % 12 or 12
    return "%d %s" % (hour, "am" if when.hour < 12 else "pm")


def _fmt_depth(cm: float) -> str:
    return '%.1f cm (%.1f")' % (cm, cm / CM_PER_INCH)


def _fmt_temp(celsius: float) -> str:
    # The +0.0 keeps '%.1f' from rendering a sulky '-0.0'.
    return "%.1f C (%.0f F)" % (celsius + 0.0, celsius * 9.0 / 5.0 + 32.0)


def decide(
    samples: List[HourSample],
    window_start: datetime,
    window_end: datetime,
    thresholds: Optional[Thresholds] = None,
    data_ok: bool = True,
) -> Decision:
    """Decide whether to move the alarm earlier.

    ``samples`` may cover more than the window; anything outside
    ``[window_start, window_end]`` is ignored, so callers can hand over a
    whole forecast without trimming it first.
    """
    t = thresholds or Thresholds()

    if not data_ok:
        trigger = t.wake_early_on_data_failure
        return Decision(
            trigger=trigger,
            severity="light" if trigger else "none",
            reasons=["Could not reach the weather service."],
            extra_minutes=0,
            data_ok=False,
            headline=(
                "No forecast available - waking you early to be safe."
                if trigger
                else "No forecast available - keeping your normal alarm."
            ),
        )

    window = [s for s in samples if window_start <= s.time <= window_end]
    if not window:
        return Decision(
            trigger=t.wake_early_on_data_failure,
            severity="none",
            reasons=["Forecast contained no hours inside the overnight window."],
            data_ok=False,
            headline="No overnight hours in the forecast - keeping your normal alarm.",
        )

    reasons: List[str] = []
    severity = "none"

    total_snow = sum(s.snowfall_cm or 0.0 for s in window)

    ice_hours = [s for s in window if s.weather_code in ICE_CODES]
    snow_coded_hours = [s for s in window if s.weather_code in SNOW_CODES]

    glaze_hours = [
        s
        for s in window
        if (s.precipitation_mm or 0.0) >= t.glaze_precip_mm
        and s.temperature_c is not None
        and s.temperature_c <= t.glaze_temp_c
    ]

    depths = [s.snow_depth_cm for s in window if s.snow_depth_cm is not None]
    depth_change = (depths[-1] - depths[0]) if len(depths) >= 2 else 0.0

    # --- Rule 1: new snow over the threshold ------------------------------
    if total_snow >= t.snow_cm:
        reasons.append("%s of new snow forecast overnight." % _fmt_depth(total_snow))
        if total_snow >= t.snow_cm * t.heavy_multiple:
            severity = _worse(severity, "heavy")
        elif total_snow >= t.snow_cm * t.moderate_multiple:
            severity = _worse(severity, "moderate")
        else:
            severity = _worse(severity, "light")

    # --- Rule 2: ice ------------------------------------------------------
    if ice_hours and t.ice_triggers_alone:
        reasons.append(
            "Freezing rain or drizzle expected around %s."
            % _fmt_hour(ice_hours[0].time)
        )
        # Ice means scraping, not sweeping. Never treat it as merely light.
        severity = _worse(severity, "moderate")
        if total_snow >= t.snow_cm * t.moderate_multiple:
            severity = _worse(severity, "heavy")

    # --- Rule 3: snow-coded hours without much accumulation ---------------
    if snow_coded_hours and total_snow < t.snow_cm:
        if total_snow >= t.snow_cm * 0.5:
            reasons.append(
                "Snow falling overnight, %s - enough to need brushing off."
                % _fmt_depth(total_snow)
            )
            severity = _worse(severity, "light")

    # --- Rule 4: glaze ----------------------------------------------------
    if glaze_hours and not ice_hours and total_snow < t.snow_cm:
        coldest = min(h.temperature_c for h in glaze_hours)
        reasons.append(
            "Precipitation at %s or colder - icy glaze likely." % _fmt_temp(coldest)
        )
        severity = _worse(severity, "light")

    # --- Rule 5: standing snow got deeper ---------------------------------
    if depth_change >= t.depth_increase_cm and total_snow < t.snow_cm:
        reasons.append("Snow on the ground deepened by %s." % _fmt_depth(depth_change))
        severity = _worse(severity, "light")

    trigger = severity != "none"

    extra = 0
    if severity == "moderate":
        extra = t.moderate_bonus_minutes
    elif severity == "heavy":
        extra = t.heavy_bonus_minutes

    if trigger:
        headline = {
            "light": "Light winter weather overnight - getting you up early.",
            "moderate": "Snow and ice overnight - up early, with extra time.",
            "heavy": "Heavy snow overnight - up early, with plenty of extra time.",
        }[severity]
    else:
        headline = "Clear overnight - sleeping in until your normal alarm."

    return Decision(
        trigger=trigger,
        severity=severity,
        reasons=reasons,
        extra_minutes=extra,
        total_snow_cm=total_snow,
        depth_change_cm=depth_change,
        ice_seen=bool(ice_hours),
        hours_considered=len(window),
        data_ok=True,
        headline=headline,
    )

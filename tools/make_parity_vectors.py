#!/usr/bin/env python3
"""
Generate the cross-language conformance suite.

The Python desktop app is the reference implementation. This walks a set of
cases through it, records the answers, and writes them out twice: as a
Kotlin source file for the Android port, and as JSON for the browser build.

One set of case data, two renderers. The cases are built once as plain
dicts so the three implementations cannot be checked against subtly
different questions.

Kotlin source rather than JSON on that side on purpose: the generated file
compiles, so the port needs no JSON parser just to run its own tests, and a
vector that no longer fits the data classes fails at build time.

    python3 tools/make_parity_vectors.py

Regenerate it whenever RULES.md changes. CI fails if the committed files
differ from a fresh run.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "desktop"))

from core import alarmsound                                   # noqa: E402
from core import config                                       # noqa: E402
from core import moon                                         # noqa: E402
from core import weather                                      # noqa: E402
from core.alarms import Alarm, AlarmList                       # noqa: E402
from core.decide import Decision, HourSample, Thresholds, decide  # noqa: E402
from core.engine import Engine                                 # noqa: E402
from core.timers import Countdown, Stopwatch, format_duration  # noqa: E402

KOTLIN_OUT = os.path.join(ROOT, "android", "core", "src", "test", "kotlin",
                          "com", "hobochocolate", "weatherornot", "core",
                          "ParityVectors.kt")
JSON_OUT = os.path.join(ROOT, "web", "parity-vectors.json")
UTC = timezone.utc

EVENING = datetime(2026, 12, 9, 20, 0)
MORNING = datetime(2026, 12, 10, 6, 0)
THURSDAY = datetime(2026, 12, 10, 3, 0)


def iso(when: datetime) -> str:
    return when.strftime("%Y-%m-%dT%H:%M:%S")


def rounded(value):
    return None if value is None else round(float(value), 6)


# ==========================================================================
# The cases, as plain data
# ==========================================================================

def moon_data():
    moments = [
        datetime(2026, 12, 1, 6, 8, tzinfo=UTC),
        datetime(2026, 12, 9, 0, 51, tzinfo=UTC),
        datetime(2026, 12, 17, 5, 42, tzinfo=UTC),
        datetime(2026, 12, 24, 1, 28, tzinfo=UTC),
        datetime(2026, 12, 30, 18, 59, tzinfo=UTC),
    ]
    walk = datetime(2026, 1, 3, 12, 0, tzinfo=UTC)
    for _ in range(40):
        moments.append(walk)
        walk += timedelta(days=9, hours=7)
    return [
        {"instant": iso(when), "lit": rounded(moon.illumination(when)),
         "name": moon.name(when), "waxing": moon.is_waxing(when)}
        for when in moments
    ]


def hours(count=10, start=EVENING, **values):
    return [HourSample(time=start + timedelta(hours=i), **values)
            for i in range(count)]


def decide_scenarios():
    clear = hours(10, temperature_c=-5.0, precipitation_mm=0.0,
                  snowfall_cm=0.0, weather_code=0)

    cold_dry = hours(10, temperature_c=-20.0, precipitation_mm=0.0,
                     snowfall_cm=0.0, weather_code=1)

    warm_rain = hours(10, temperature_c=6.0, precipitation_mm=2.0,
                      snowfall_cm=0.0, weather_code=61)

    light = hours(10, temperature_c=-3.0, precipitation_mm=0.3,
                  snowfall_cm=0.0, weather_code=71)
    light[3].snowfall_cm = 1.2

    heavy = hours(10, temperature_c=-4.0, precipitation_mm=1.0,
                  snowfall_cm=1.0, weather_code=75)

    moderate = hours(10, temperature_c=-4.0, precipitation_mm=0.4,
                     snowfall_cm=0.25, weather_code=73)

    ice = hours(10, temperature_c=-1.0, precipitation_mm=0.5,
                snowfall_cm=0.0, weather_code=0)
    ice[5].weather_code = 67

    ice_and_snow = hours(10, temperature_c=-2.0, precipitation_mm=0.6,
                         snowfall_cm=0.3, weather_code=71)
    ice_and_snow[4].weather_code = 66

    glaze = hours(10, temperature_c=-0.5, precipitation_mm=0.0,
                  snowfall_cm=0.0, weather_code=51)
    glaze[4].precipitation_mm = 0.6

    deepening = hours(10, temperature_c=-6.0, precipitation_mm=0.0,
                      snowfall_cm=0.0, weather_code=0)
    for index, sample in enumerate(deepening):
        sample.snow_depth_cm = 5.0 + index * 0.3

    dusting = hours(10, temperature_c=-3.0, snowfall_cm=0.0, weather_code=71)
    dusting[2].snowfall_cm = 0.7

    outside = [HourSample(time=datetime(2026, 12, 9, 10, 0) + timedelta(hours=i),
                          temperature_c=-3.0, snowfall_cm=4.0, weather_code=75)
               for i in range(5)]

    missing = hours(6, temperature_c=None, precipitation_mm=None,
                    snowfall_cm=None, weather_code=None)

    default = Thresholds()
    quarter_inch = Thresholds.from_imperial(0.25)
    no_scaling = Thresholds(moderate_bonus_minutes=0, heavy_bonus_minutes=0)
    ice_off = Thresholds(ice_triggers_alone=False)
    fail_open = Thresholds(wake_early_on_data_failure=True)

    return [
        ("clear night", clear, default, True),
        ("cold but dry", cold_dry, default, True),
        ("rain above freezing", warm_rain, default, True),
        ("light snow over the threshold", light, default, True),
        ("heavy snow", heavy, default, True),
        ("moderate snow", moderate, default, True),
        ("freezing rain alone", ice, default, True),
        ("freezing rain with ice rule off", ice, ice_off, True),
        ("ice plus snow", ice_and_snow, default, True),
        ("glaze with no snow code", glaze, default, True),
        ("deepening snowpack", deepening, default, True),
        ("a dusting under the threshold", dusting, default, True),
        ("snow outside the window", outside, default, True),
        ("all fields missing", missing, default, True),
        ("quarter inch threshold", dusting, quarter_inch, True),
        ("heavy snow without scaling", heavy, no_scaling, True),
        ("fetch failed", [], default, False),
        ("fetch failed, wake anyway", [], fail_open, False),
    ]


def decide_data():
    rows = []
    for label, samples, thresholds, data_ok in decide_scenarios():
        result = decide(samples, EVENING, MORNING, thresholds, data_ok=data_ok)
        rows.append({
            "label": label,
            "hours": [
                {"time": iso(s.time), "tempC": rounded(s.temperature_c),
                 "precipMm": rounded(s.precipitation_mm),
                 "snowCm": rounded(s.snowfall_cm),
                 "depthCm": rounded(s.snow_depth_cm),
                 "code": s.weather_code}
                for s in samples
            ],
            "windowStart": iso(EVENING), "windowEnd": iso(MORNING),
            "thresholds": {
                "snowCm": rounded(thresholds.snow_cm),
                "iceAlone": thresholds.ice_triggers_alone,
                "wakeOnFailure": thresholds.wake_early_on_data_failure,
                "moderateBonus": thresholds.moderate_bonus_minutes,
                "heavyBonus": thresholds.heavy_bonus_minutes,
            },
            "dataOk": data_ok,
            "trigger": result.trigger, "severity": result.severity,
            "extraMinutes": result.extra_minutes,
            "totalSnowCm": rounded(result.total_snow_cm),
            "depthChangeCm": rounded(result.depth_change_cm),
            "iceSeen": result.ice_seen,
            "hoursConsidered": result.hours_considered,
        })
    return rows


def alarm_data():
    specs = [
        ("weekday repeat, later today", dict(hour=6, minute=30, days=[0, 1, 2, 3, 4])),
        ("weekday repeat, already gone", dict(hour=2, minute=0, days=[0, 1, 2, 3, 4])),
        ("weekend only", dict(hour=9, minute=0, days=[5, 6])),
        ("every day", dict(hour=7, minute=15, days=[0, 1, 2, 3, 4, 5, 6])),
        ("single date", dict(hour=4, minute=15, days=[], dates=["2026-12-24"])),
        ("date sooner than repeat", dict(hour=5, minute=0, days=[0], dates=["2026-12-11"])),
        ("repeat sooner than date", dict(hour=5, minute=0, days=[4], dates=["2026-12-25"])),
        ("one shot later today", dict(hour=7, minute=0, days=[], dates=[])),
        ("one shot already gone", dict(hour=1, minute=0, days=[], dates=[])),
        ("disabled", dict(hour=6, minute=0, days=[0, 1, 2, 3, 4], enabled=False)),
        ("all dates in the past", dict(hour=6, minute=0, days=[], dates=["2026-12-01"])),
        ("mixed past and future dates", dict(hour=6, minute=0, days=[],
                                             dates=["2026-12-01", "2026-12-25"])),
        ("snooze snaps from nine", dict(hour=6, minute=0, days=[0], snooze_minutes=9)),
        ("snooze snaps from seven", dict(hour=6, minute=0, days=[0], snooze_minutes=7)),
        ("snooze snaps from forty five", dict(hour=6, minute=0, days=[0], snooze_minutes=45)),
        ("midnight", dict(hour=0, minute=0, days=[0, 1, 2, 3, 4, 5, 6])),
        ("noon", dict(hour=12, minute=0, days=[0, 1, 2, 3, 4, 5, 6])),
        ("out of range values", dict(hour=47, minute=99, days=[0, 9, -2, 3])),
        ("early offset applied", dict(hour=6, minute=30, days=[0, 1, 2, 3, 4],
                                      snow_aware=True, early_offset_minutes=45)),
        ("early offset ignored when fixed", dict(hour=6, minute=30, days=[0, 1, 2, 3, 4],
                                                 snow_aware=False,
                                                 early_offset_minutes=45)),
    ]
    rows = []
    for label, kwargs in specs:
        alarm = Alarm(**kwargs)
        nxt = alarm.next_occurrence(THURSDAY)
        earliest = alarm.earliest_possible(THURSDAY)
        rows.append({
            "label": label, "hour": alarm.hour, "minute": alarm.minute,
            "days": list(alarm.days), "dates": list(alarm.dates),
            "enabled": alarm.enabled, "snowAware": alarm.snow_aware,
            "earlyOffset": alarm.early_offset_minutes,
            "snooze": alarm.snooze_minutes, "now": iso(THURSDAY),
            "next": iso(nxt) if nxt else None,
            "earliest": iso(earliest) if earliest else None,
            "scheduleText": alarm.schedule_text(),
            "timeText": alarm.time_text() + " " + alarm.meridiem(),
        })
    return rows


def engine_data():
    scenarios = [
        ("one snow-aware alarm, no forecast yet",
         [dict(id="work", label="Work", hour=6, minute=30, days=[0, 1, 2, 3, 4],
               snow_aware=True, early_offset_minutes=30)],
         {}, None, datetime(2026, 12, 10, 2, 0)),
        ("snow day, heavy",
         [dict(id="work", label="Work", hour=6, minute=30, days=[0, 1, 2, 3, 4],
               snow_aware=True, early_offset_minutes=30)],
         {}, ("heavy", True, 20), datetime(2026, 12, 10, 2, 0)),
        ("clear night",
         [dict(id="work", label="Work", hour=6, minute=30, days=[0, 1, 2, 3, 4],
               snow_aware=True, early_offset_minutes=30)],
         {}, ("none", False, 0), datetime(2026, 12, 10, 2, 0)),
        ("a fixed alarm is never moved",
         [dict(id="work", label="Work", hour=6, minute=30, days=[0, 1, 2, 3, 4],
               snow_aware=True, early_offset_minutes=30),
          dict(id="gym", label="Gym", hour=5, minute=0, days=[0, 1, 2, 3, 4],
               snow_aware=False)],
         {}, ("heavy", True, 20), datetime(2026, 12, 10, 2, 0)),
        ("earliest snow-aware alarm sets the window",
         [dict(id="a", label="Late", hour=7, minute=0, days=[0, 1, 2, 3, 4],
               snow_aware=True, early_offset_minutes=30),
          dict(id="b", label="Early", hour=6, minute=0, days=[0, 1, 2, 3, 4],
               snow_aware=True, early_offset_minutes=30)],
         {}, None, datetime(2026, 12, 10, 2, 0)),
        ("scaling off",
         [dict(id="work", label="Work", hour=6, minute=30, days=[0, 1, 2, 3, 4],
               snow_aware=True, early_offset_minutes=30)],
         dict(scale_with_severity=False), ("heavy", True, 0),
         datetime(2026, 12, 10, 2, 0)),
        ("no snow-aware alarm at all",
         [dict(id="gym", label="Gym", hour=5, minute=0, days=[0, 1, 2, 3, 4],
               snow_aware=False)],
         {}, None, datetime(2026, 12, 10, 2, 0)),
        ("longer check lead",
         [dict(id="work", label="Work", hour=6, minute=30, days=[0, 1, 2, 3, 4],
               snow_aware=True, early_offset_minutes=30)],
         dict(check_lead_minutes=240), None, datetime(2026, 12, 10, 2, 0)),
    ]

    rows = []
    for label, alarm_specs, overrides, decision_spec, now in scenarios:
        settings = config.Settings()
        for key, value in overrides.items():
            setattr(settings, key, value)
        settings.alarms = AlarmList(
            [Alarm(**spec) for spec in alarm_specs]).to_list()
        engine = Engine(settings)

        window = engine.forecast_window(now)
        if decision_spec is not None and window is not None:
            severity, trigger, extra = decision_spec
            engine.note_decision(
                Decision(trigger=trigger, severity=severity,
                         extra_minutes=extra, reasons=["vector"],
                         headline="vector"), window)

        rows.append({
            "label": label,
            "alarms": [
                {"id": spec.get("id"), "hour": spec["hour"],
                 "minute": spec["minute"], "days": list(spec.get("days", [])),
                 "snowAware": spec.get("snow_aware", True),
                 "earlyOffset": spec.get("early_offset_minutes", 30),
                 "label": spec.get("label", "Alarm")}
                for spec in alarm_specs
            ],
            "snowThresholdInches": rounded(settings.snow_threshold_inches),
            "scaleWithSeverity": settings.scale_with_severity,
            "windowStartHour": settings.window_start_hour,
            "checkLeadMinutes": settings.check_lead_minutes,
            "graceMinutes": settings.missed_alarm_grace_minutes,
            "decisionSeverity": decision_spec[0] if decision_spec else None,
            "decisionTrigger": decision_spec[1] if decision_spec else False,
            "decisionExtra": decision_spec[2] if decision_spec else 0,
            "now": iso(now),
            "windowStart": iso(window[0]) if window else None,
            "windowEnd": iso(window[1]) if window else None,
            "targets": [
                {"id": t.alarm.id, "normalAt": iso(t.normal_at),
                 "targetAt": iso(t.target_at), "early": t.early}
                for t in engine.targets(now)
            ],
            "statusLine": engine.status_line(now),
        })
    return rows


def ringing_data():
    """Does the alarm actually go off?

    There was no group here for a long time, and in that time a plain
    non-snow alarm never rang once - at its time or at any moment after -
    because next_occurrence only looks forward and nothing checked.
    """
    def engine_for(alarm_specs, overrides=None, decision=None, now=None):
        settings = config.Settings()
        for key, value in (overrides or {}).items():
            setattr(settings, key, value)
        settings.alarms = AlarmList(
            [Alarm(**spec) for spec in alarm_specs]).to_list()
        engine = Engine(settings)
        if decision is not None and now is not None:
            window = engine.forecast_window(now)
            if window is not None:
                severity, trigger, extra = decision
                engine.note_decision(
                    Decision(trigger=trigger, severity=severity,
                             extra_minutes=extra, reasons=["vector"],
                             headline="vector"), window)
        return settings, engine

    plain = dict(id="plain", label="Plain", hour=6, minute=30,
                 days=[0, 1, 2, 3, 4], snow_aware=False)
    aware = dict(id="work", label="Work", hour=6, minute=30,
                 days=[0, 1, 2, 3, 4], snow_aware=True,
                 early_offset_minutes=30)

    thursday = datetime(2026, 12, 10, 6, 30)
    scenarios = [
        ("a plain alarm", [plain], {}, None, None,
         [thursday + timedelta(seconds=s)
          for s in (-60, -1, 0, 1, 60, 600, 2699, 2700, 2701)]),
        ("a snow-aware alarm on a clear night", [aware], {}, None, None,
         [thursday + timedelta(seconds=s) for s in (-1, 0, 300, 2701)]),
        ("a snow-aware alarm on a snow morning", [aware], {},
         ("heavy", True, 0), datetime(2026, 12, 10, 2, 0),
         [datetime(2026, 12, 10, h, m)
          for h, m in ((5, 59), (6, 0), (6, 20), (6, 45), (6, 46), (6, 50))]),
        ("a disabled alarm never rings",
         [dict(plain, enabled=False)], {}, None, None,
         [thursday, thursday + timedelta(minutes=5)]),
        ("a shorter grace period", [plain],
         dict(missed_alarm_grace_minutes=5), None, None,
         [thursday + timedelta(seconds=s) for s in (0, 299, 300, 301)]),
        ("late at night, tomorrow's alarm stays put", [plain], {}, None, None,
         [datetime(2026, 12, 10, 23, 50), datetime(2026, 12, 11, 0, 10)]),
        ("a one-off date", [dict(id="trip", label="Airport", hour=4,
                                 minute=0, days=[], dates=["2026-12-24"],
                                 snow_aware=False)], {}, None, None,
         [datetime(2026, 12, 24, 3, 59), datetime(2026, 12, 24, 4, 0),
          datetime(2026, 12, 24, 4, 30), datetime(2026, 12, 24, 5, 0)]),
    ]

    rows = []
    for label, specs, overrides, decision, noted_at, moments in scenarios:
        settings, engine = engine_for(specs, overrides, decision, noted_at)
        steps = []
        for moment in moments:
            steps.append({
                "now": iso(moment),
                "dueIds": [t.alarm.id for t in engine.due(moment)],
            })
        rows.append({
            "label": label,
            "alarms": [
                {"id": s["id"], "hour": s["hour"], "minute": s["minute"],
                 "days": list(s.get("days", [])),
                 "dates": list(s.get("dates", [])),
                 "enabled": s.get("enabled", True),
                 "snowAware": s.get("snow_aware", True),
                 "earlyOffset": s.get("early_offset_minutes", 30),
                 "label": s.get("label", "Alarm")}
                for s in specs
            ],
            "graceMinutes": settings.missed_alarm_grace_minutes,
            "windowStartHour": settings.window_start_hour,
            "checkLeadMinutes": settings.check_lead_minutes,
            "snowThresholdInches": rounded(settings.snow_threshold_inches),
            "scaleWithSeverity": settings.scale_with_severity,
            "decisionSeverity": decision[0] if decision else None,
            "decisionTrigger": decision[1] if decision else False,
            "decisionExtra": decision[2] if decision else 0,
            "decisionNotedAt": iso(noted_at) if noted_at else None,
            "steps": steps,
        })
    return rows


def timer_data():
    durations = []
    for seconds, tenths in [(0, False), (5, False), (59, False), (60, False),
                            (300, False), (3599, False), (3600, False),
                            (3725, False), (86399, False), (-10, False),
                            (65.37, True), (0.0, True), (5.04, True),
                            (3600.0, True), (119.95, True)]:
        durations.append({"seconds": rounded(seconds), "tenths": tenths,
                          "text": format_duration(seconds, tenths)})

    steps = []
    clock = {"t": 0.0}
    timer = Countdown(60, clock=lambda: clock["t"])
    script = [("start", 0.0), ("advance", 25.0), ("pause", 0.0),
              ("advance", 100.0), ("resume", 0.0), ("advance", 10.0),
              ("add", 60.0), ("advance", 30.0), ("advance", 100.0)]
    for action, amount in script:
        if action == "advance":
            clock["t"] += amount
        elif action == "start":
            timer.start()
        elif action == "pause":
            timer.pause()
        elif action == "resume":
            timer.resume()
        elif action == "add":
            timer.add(amount)
        fired = timer.tick()
        steps.append({"action": action, "amount": rounded(amount),
                      "remaining": rounded(timer.remaining()),
                      "state": timer.state, "fired": fired,
                      "progress": rounded(timer.progress())})

    laps = []
    clock2 = {"t": 0.0}
    watch = Stopwatch(clock=lambda: clock2["t"])
    watch.start()
    for advance in (5.0, 9.0, 6.0, 4.0):
        clock2["t"] += advance
        length = watch.lap()
        laps.append({"advance": rounded(advance), "a": rounded(length),
                     "b": rounded(watch.elapsed())})
    best, worst = watch.best_and_worst()
    laps.append({"advance": 0.0, "a": rounded(best), "b": rounded(worst)})
    return durations, steps, laps


def tone_data():
    """The alarm tones themselves.

    Not a decision, but the three builds have to sound the same, and the
    browser quietly grew its own patterns because nothing here was
    checking.
    """
    rows = []
    for key in ("chime", "beep", "bells", "pulse", "sunrise"):
        spec = alarmsound.TONES[key]
        pattern = [[rounded(hz), rounded(seconds)]
                   for hz, seconds in spec["pattern"]]
        rows.append({
            "key": key,
            "label": spec["label"],
            "note": spec["note"],
            "pattern": pattern,
            "steps": len(pattern),
            "cycleSeconds": rounded(sum(p[1] for p in pattern)),
        })
    return rows


def payload_cases():
    """Raw Open-Meteo responses, as text.

    Decoding is where a port goes wrong quietly: a unit read from the wrong
    place, a short column shifting the series, a timestamp parsed as UTC.
    Each language decodes the same bytes and must reach the same samples.
    """
    return [
        ("metric defaults", {
            "hourly": {
                "time": ["2026-12-16T22:00", "2026-12-16T23:00",
                         "2026-12-17T00:00", "2026-12-17T01:00"],
                "temperature_2m": [-3.4, -4.1, -4.8, -5.2],
                "precipitation": [0.0, 0.3, 0.5, 0.2],
                "snowfall": [0.0, 0.35, 0.56, 0.21],
                "snow_depth": [0.04, 0.0435, 0.0491, 0.0512],
                "weather_code": [3, 71, 73, 71],
            },
            "hourly_units": {"temperature_2m": "\u00b0C", "precipitation": "mm",
                             "snowfall": "cm", "snow_depth": "m"},
        }),
        ("imperial units", {
            "hourly": {
                "time": ["2026-12-16T22:00", "2026-12-16T23:00"],
                "temperature_2m": [25.9, 24.4],
                "precipitation": [0.0, 0.012],
                "snowfall": [0.0, 0.14],
                "snow_depth": [1.6, 1.74],
                "weather_code": [3, 73],
            },
            "hourly_units": {"temperature_2m": "\u00b0F", "precipitation": "inch",
                             "snowfall": "inch", "snow_depth": "inch"},
        }),
        ("short columns are padded, not shifted", {
            "hourly": {
                "time": ["2026-12-16T22:00", "2026-12-16T23:00",
                         "2026-12-17T00:00"],
                "temperature_2m": [-3.4, -4.1],
                "snowfall": [0.5],
                "weather_code": [71],
            },
            "hourly_units": {"temperature_2m": "\u00b0C", "snowfall": "cm"},
        }),
        ("nulls scattered through", {
            "hourly": {
                "time": ["2026-12-16T22:00", "2026-12-16T23:00",
                         "2026-12-17T00:00"],
                "temperature_2m": [None, -4.1, None],
                "precipitation": [0.1, None, 0.3],
                "snowfall": [None, None, None],
                "snow_depth": [None, 0.05, None],
                "weather_code": [None, 73, 3],
            },
            "hourly_units": {"temperature_2m": "\u00b0C", "precipitation": "mm",
                             "snowfall": "cm", "snow_depth": "m"},
        }),
        ("a timestamp with seconds on it", {
            "hourly": {
                "time": ["2026-12-16T22:00:00", "2026-12-16T23:00:00"],
                "temperature_2m": [-3.0, -3.5],
                "snowfall": [0.0, 1.2],
                "weather_code": [3, 75],
            },
            "hourly_units": {"temperature_2m": "\u00b0C", "snowfall": "cm"},
        }),
        ("no units block at all", {
            "hourly": {
                "time": ["2026-12-16T22:00"],
                "temperature_2m": [-6.0],
                "precipitation": [0.4],
                "snowfall": [0.8],
                "snow_depth": [0.07],
                "weather_code": [73],
            },
        }),
    ]


def payload_data():
    provider = weather.OpenMeteoProvider()
    rows = []
    for label, payload in payload_cases():
        samples = provider._parse(payload)
        rows.append({
            "label": label,
            # Exactly the bytes each port decodes. sort_keys so the text is
            # the same on every run; no spaces so it is one line in Kotlin.
            "json": json.dumps(payload, sort_keys=True, separators=(",", ":")),
            "samples": [
                {"time": iso(s.time), "tempC": rounded(s.temperature_c),
                 "precipMm": rounded(s.precipitation_mm),
                 "snowCm": rounded(s.snowfall_cm),
                 "depthCm": rounded(s.snow_depth_cm),
                 "code": s.weather_code}
                for s in samples
            ],
        })
    return rows


def build_all() -> dict:
    durations, countdown, stopwatch = timer_data()
    return {
        "moon": moon_data(),
        "decisions": decide_data(),
        "alarms": alarm_data(),
        "engines": engine_data(),
        "durations": durations,
        "countdown": countdown,
        "stopwatch": stopwatch,
        "ringing": ringing_data(),
        "tones": tone_data(),
        "payloads": payload_data(),
    }


# ==========================================================================
# Renderers
# ==========================================================================

def k(value) -> str:
    """A Python value as a Kotlin literal."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return '"%s"' % value.replace("\\", "\\\\").replace('"', '\\"')
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (list, tuple)):
        return "listOf(%s)" % ", ".join(k(v) for v in value)
    raise TypeError(type(value))


def render_kotlin(data: dict) -> str:
    def moon_row(row):
        return "        M(%s, %s, %s, %s)" % (
            k(row["instant"]), k(row["lit"]), k(row["name"]), k(row["waxing"]))

    def hour_row(h):
        return "H(%s, %s, %s, %s, %s, %s)" % (
            k(h["time"]), k(h["tempC"]), k(h["precipMm"]), k(h["snowCm"]),
            k(h["depthCm"]), k(h["code"]))

    def decide_row(row):
        t = row["thresholds"]
        return (
            "        D(\n"
            "            %s,\n"
            "            listOf(%s),\n"
            "            %s, %s,\n"
            "            T(%s, %s, %s, %s, %s),\n"
            "            %s,\n"
            "            %s, %s, %s, %s, %s, %s, %s\n"
            "        )" % (
                k(row["label"]),
                ", ".join(hour_row(h) for h in row["hours"]),
                k(row["windowStart"]), k(row["windowEnd"]),
                k(t["snowCm"]), k(t["iceAlone"]), k(t["wakeOnFailure"]),
                k(t["moderateBonus"]), k(t["heavyBonus"]),
                k(row["dataOk"]),
                k(row["trigger"]), k(row["severity"]), k(row["extraMinutes"]),
                k(row["totalSnowCm"]), k(row["depthChangeCm"]),
                k(row["iceSeen"]), k(row["hoursConsidered"])))

    def alarm_row(row):
        return "        A(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)" % (
            k(row["label"]), k(row["hour"]), k(row["minute"]), k(row["days"]),
            k(row["dates"]), k(row["enabled"]), k(row["snowAware"]),
            k(row["earlyOffset"]), k(row["snooze"]), k(row["now"]),
            k(row["next"]), k(row["earliest"]), k(row["scheduleText"]),
            k(row["timeText"]))

    def engine_row(row):
        alarms = ", ".join(
            "A2(%s, %s, %s, %s, %s, %s, %s)" % (
                k(a["id"]), k(a["hour"]), k(a["minute"]), k(a["days"]),
                k(a["snowAware"]), k(a["earlyOffset"]), k(a["label"]))
            for a in row["alarms"])
        targets = ", ".join(
            "G(%s, %s, %s, %s)" % (k(t["id"]), k(t["normalAt"]),
                                   k(t["targetAt"]), k(t["early"]))
            for t in row["targets"])
        return (
            "        E(\n"
            "            %s,\n"
            "            listOf(%s),\n"
            "            %s, %s, %s, %s, %s,\n"
            "            %s, %s, %s,\n"
            "            %s, %s, %s,\n"
            "            listOf(%s),\n"
            "            %s\n"
            "        )" % (
                k(row["label"]), alarms,
                k(row["snowThresholdInches"]), k(row["scaleWithSeverity"]),
                k(row["windowStartHour"]), k(row["checkLeadMinutes"]),
                k(row["graceMinutes"]),
                k(row["decisionSeverity"]), k(row["decisionTrigger"]),
                k(row["decisionExtra"]),
                k(row["now"]), k(row["windowStart"]), k(row["windowEnd"]),
                targets, k(row["statusLine"])))

    def duration_row(row):
        return "        F(%s, %s, %s)" % (
            k(row["seconds"]), k(row["tenths"]), k(row["text"]))

    def countdown_row(row):
        return "        C(%s, %s, %s, %s, %s, %s)" % (
            k(row["action"]), k(row["amount"]), k(row["remaining"]),
            k(row["state"]), k(row["fired"]), k(row["progress"]))

    def lap_row(row):
        return "        L(%s, %s, %s)" % (
            k(row["advance"]), k(row["a"]), k(row["b"]))

    def ringing_row(row):
        alarms = ", ".join(
            "A3(%s, %s, %s, %s, %s, %s, %s, %s, %s)" % (
                k(a["id"]), k(a["hour"]), k(a["minute"]), k(a["days"]),
                k(a["dates"]), k(a["enabled"]), k(a["snowAware"]),
                k(a["earlyOffset"]), k(a["label"]))
            for a in row["alarms"])
        steps = ", ".join(
            "S(%s, %s)" % (k(s["now"]), k(s["dueIds"])) for s in row["steps"])
        return (
            "        R(\n"
            "            %s,\n"
            "            listOf(%s),\n"
            "            %s, %s, %s, %s, %s,\n"
            "            %s, %s, %s, %s,\n"
            "            listOf(%s)\n"
            "        )" % (
                k(row["label"]), alarms,
                k(row["graceMinutes"]), k(row["windowStartHour"]),
                k(row["checkLeadMinutes"]), k(row["snowThresholdInches"]),
                k(row["scaleWithSeverity"]),
                k(row["decisionSeverity"]), k(row["decisionTrigger"]),
                k(row["decisionExtra"]), k(row["decisionNotedAt"]),
                steps))

    def tone_row(row):
        steps = ", ".join("P(%s, %s)" % (k(hz), k(sec))
                          for hz, sec in row["pattern"])
        return "        N(%s, %s, %s, listOf(%s), %s, %s)" % (
            k(row["key"]), k(row["label"]), k(row["note"]), steps,
            k(row["steps"]), k(row["cycleSeconds"]))

    def payload_row(row):
        samples = ", ".join(
            "H(%s, %s, %s, %s, %s, %s)" % (
                k(s["time"]), k(s["tempC"]), k(s["precipMm"]), k(s["snowCm"]),
                k(s["depthCm"]), k(s["code"]))
            for s in row["samples"])
        return "        W(\n            %s,\n            %s,\n            listOf(%s)\n        )" % (
            k(row["label"]), k(row["json"]), samples)

    return KOTLIN_TEMPLATE % {
        "moon": ",\n".join(moon_row(r) for r in data["moon"]),
        "decide": ",\n".join(decide_row(r) for r in data["decisions"]),
        "alarms": ",\n".join(alarm_row(r) for r in data["alarms"]),
        "engine": ",\n".join(engine_row(r) for r in data["engines"]),
        "durations": ",\n".join(duration_row(r) for r in data["durations"]),
        "countdown": ",\n".join(countdown_row(r) for r in data["countdown"]),
        "stopwatch": ",\n".join(lap_row(r) for r in data["stopwatch"]),
        "ringing": ",\n".join(ringing_row(r) for r in data["ringing"]),
        "tones": ",\n".join(tone_row(r) for r in data["tones"]),
        "payloads": ",\n".join(payload_row(r) for r in data["payloads"]),
    }


def render_json(data: dict) -> str:
    payload = dict(data)
    payload["_note"] = (
        "GENERATED by tools/make_parity_vectors.py from the Python desktop "
        "app, which is the reference implementation. Do not hand-edit: "
        "change the Python, regenerate, then make web/rules.js agree. "
        "Checked by tools/parity_js.mjs."
    )
    return json.dumps(payload, indent=1, sort_keys=False) + "\n"


KOTLIN_TEMPLATE = '''// GENERATED FILE - do not edit by hand.
//
// Written by tools/make_parity_vectors.py from the Python desktop app, which
// is the reference implementation. Every case below was run through the
// Python and its answer recorded here; ParityTest.kt runs the same cases
// through the Kotlin port and insists on the same answers.
//
// If a rule in RULES.md changes: change the Python, regenerate this file,
// then make the Kotlin pass again.
//
// Regenerate with:  python3 tools/make_parity_vectors.py
// Deliberately no timestamp in here: CI checks that re-running the
// generator produces no diff, and a date would break that every midnight.
//
// The same cases are written to web/parity-vectors.json for the browser
// build, from the same data, so all three are asked the same questions.

package com.hobochocolate.weatherornot.core

object ParityVectors {

    /** A moon phase at a moment in UTC. */
    data class M(val instant: String, val lit: Double, val name: String,
                 val waxing: Boolean)

    /** One hour of weather. */
    data class H(val time: String, val tempC: Double?, val precipMm: Double?,
                 val snowCm: Double?, val depthCm: Double?, val code: Int?)

    /** Thresholds the case was judged with. */
    data class T(val snowCm: Double, val iceAlone: Boolean,
                 val wakeOnFailure: Boolean, val moderateBonus: Int,
                 val heavyBonus: Int)

    /** A decision case and the answer Python gave. */
    data class D(val label: String, val hours: List<H>, val windowStart: String,
                 val windowEnd: String, val thresholds: T, val dataOk: Boolean,
                 val trigger: Boolean, val severity: String,
                 val extraMinutes: Int, val totalSnowCm: Double,
                 val depthChangeCm: Double, val iceSeen: Boolean,
                 val hoursConsidered: Int)

    /** An alarm case and the answer Python gave. */
    data class A(val label: String, val hour: Int, val minute: Int,
                 val days: List<Int>, val dates: List<String>,
                 val enabled: Boolean, val snowAware: Boolean,
                 val earlyOffset: Int, val snooze: Int, val now: String,
                 val next: String?, val earliest: String?,
                 val scheduleText: String, val timeText: String)

    /** An alarm as an engine case sets it up. */
    data class A2(val id: String, val hour: Int, val minute: Int,
                  val days: List<Int>, val snowAware: Boolean,
                  val earlyOffset: Int, val label: String)

    /** One alarm's expected ringing time. */
    data class G(val id: String, val normalAt: String, val targetAt: String,
                 val early: Boolean)

    /** An engine case and the answer Python gave. */
    data class E(val label: String, val alarms: List<A2>,
                 val snowThresholdInches: Double, val scaleWithSeverity: Boolean,
                 val windowStartHour: Int, val checkLeadMinutes: Int,
                 val graceMinutes: Int,
                 val decisionSeverity: String?, val decisionTrigger: Boolean,
                 val decisionExtra: Int,
                 val now: String, val windowStart: String?,
                 val windowEnd: String?, val targets: List<G>,
                 val statusLine: String)

    /** A duration and how Python formatted it. */
    data class F(val seconds: Double, val tenths: Boolean, val text: String)

    /** One step of a countdown script. */
    data class C(val action: String, val amount: Double, val remaining: Double,
                 val state: String, val fired: Boolean, val progress: Double)

    /** One stopwatch lap. */
    data class L(val advance: Double, val a: Double?, val b: Double?)

    /** An alarm as a ringing case sets it up. */
    data class A3(val id: String, val hour: Int, val minute: Int,
                  val days: List<Int>, val dates: List<String>,
                  val enabled: Boolean, val snowAware: Boolean,
                  val earlyOffset: Int, val label: String)

    /** A moment, and which alarms Python said were ringing at it. */
    data class S(val now: String, val dueIds: List<String>)

    /** Does it actually go off? */
    data class R(val label: String, val alarms: List<A3>,
                 val graceMinutes: Int, val windowStartHour: Int,
                 val checkLeadMinutes: Int, val snowThresholdInches: Double,
                 val scaleWithSeverity: Boolean,
                 val decisionSeverity: String?, val decisionTrigger: Boolean,
                 val decisionExtra: Int, val decisionNotedAt: String?,
                 val steps: List<S>)

    /** One step of an alarm tone: hertz (0 is silence) and seconds. */
    data class P(val hz: Double, val seconds: Double)

    /** An alarm tone, as the Python defines it. */
    data class N(val key: String, val label: String, val note: String,
                 val pattern: List<P>, val steps: Int, val cycleSeconds: Double)

    /** A raw Open-Meteo response and the samples Python read out of it. */
    data class W(val label: String, val json: String, val samples: List<H>)

    val moon: List<M> = listOf(
%(moon)s
    )

    val decisions: List<D> = listOf(
%(decide)s
    )

    val alarms: List<A> = listOf(
%(alarms)s
    )

    val engines: List<E> = listOf(
%(engine)s
    )

    val durations: List<F> = listOf(
%(durations)s
    )

    val countdown: List<C> = listOf(
%(countdown)s
    )

    val stopwatch: List<L> = listOf(
%(stopwatch)s
    )

    val ringing: List<R> = listOf(
%(ringing)s
    )

    val tones: List<N> = listOf(
%(tones)s
    )

    val payloads: List<W> = listOf(
%(payloads)s
    )
}
'''


def main() -> int:
    data = build_all()

    os.makedirs(os.path.dirname(KOTLIN_OUT), exist_ok=True)
    with open(KOTLIN_OUT, "w", encoding="utf-8") as handle:
        handle.write(render_kotlin(data))

    os.makedirs(os.path.dirname(JSON_OUT), exist_ok=True)
    with open(JSON_OUT, "w", encoding="utf-8") as handle:
        handle.write(render_json(data))

    print("wrote %s" % os.path.relpath(KOTLIN_OUT, ROOT))
    print("wrote %s" % os.path.relpath(JSON_OUT, ROOT))
    total = 0
    for name in ("moon", "decisions", "alarms", "engines", "durations",
                 "countdown", "stopwatch", "ringing", "tones", "payloads"):
        print("  %-10s %3d cases" % (name, len(data[name])))
        total += len(data[name])
    print("  %-10s %3d total" % ("", total))
    return 0


if __name__ == "__main__":
    sys.exit(main())

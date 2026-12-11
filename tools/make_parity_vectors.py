#!/usr/bin/env python3
"""
Generate the cross-language conformance suite.

The Python desktop app is the reference implementation. This walks a set of
cases through it, records the answers, and writes them out as a Kotlin
source file. The Kotlin port then runs the same cases and must produce the
same answers - so "the Android app agrees with the laptop" is something the
build checks rather than something anybody has to take on trust.

Kotlin source rather than JSON on purpose: the generated file compiles, so
the port needs no JSON parser just to run its own tests, and a vector that
no longer fits the data classes fails loudly at build time.

    python3 tools/make_parity_vectors.py

Regenerate it whenever RULES.md changes.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "desktop"))

from core import moon                                        # noqa: E402
from core.alarms import Alarm, AlarmList                      # noqa: E402
from core.decide import HourSample, Thresholds, decide        # noqa: E402
from core.engine import Engine                                # noqa: E402
from core.timers import Countdown, Stopwatch, format_duration  # noqa: E402

OUT = os.path.join(ROOT, "android", "core", "src", "test", "kotlin",
                   "com", "hobochocolate", "weatherornot", "core",
                   "ParityVectors.kt")
UTC = timezone.utc


def kstr(value) -> str:
    if value is None:
        return "null"
    return '"%s"' % str(value).replace("\\", "\\\\").replace('"', '\\"')


def kdouble(value) -> str:
    return "null" if value is None else repr(round(float(value), 6))


def kint(value) -> str:
    return "null" if value is None else str(int(value))


def kbool(value) -> str:
    return "true" if value else "false"


def klist(items) -> str:
    return "listOf(%s)" % ", ".join(items)


def iso(when: datetime) -> str:
    return when.strftime("%Y-%m-%dT%H:%M:%S")


# --------------------------------------------------------------------------
# Moon
# --------------------------------------------------------------------------

def moon_cases():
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
    rows = []
    for when in moments:
        rows.append("        M(%s, %s, %s, %s)" % (
            kstr(iso(when)), kdouble(moon.illumination(when)),
            kstr(moon.name(when)), kbool(moon.is_waxing(when))))
    return rows


# --------------------------------------------------------------------------
# Decide
# --------------------------------------------------------------------------

EVENING = datetime(2026, 12, 9, 20, 0)
MORNING = datetime(2026, 12, 10, 6, 0)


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


def decide_cases():
    rows = []
    for label, samples, thresholds, data_ok in decide_scenarios():
        result = decide(samples, EVENING, MORNING, thresholds, data_ok=data_ok)
        hour_rows = ", ".join(
            "H(%s, %s, %s, %s, %s, %s)" % (
                kstr(iso(sample.time)), kdouble(sample.temperature_c),
                kdouble(sample.precipitation_mm), kdouble(sample.snowfall_cm),
                kdouble(sample.snow_depth_cm), kint(sample.weather_code))
            for sample in samples)
        rows.append(
            "        D(\n"
            "            %s,\n"
            "            listOf(%s),\n"
            "            %s, %s,\n"
            "            T(%s, %s, %s, %s, %s),\n"
            "            %s,\n"
            "            %s, %s, %s, %s, %s, %s, %s\n"
            "        )" % (
                kstr(label), hour_rows,
                kstr(iso(EVENING)), kstr(iso(MORNING)),
                kdouble(thresholds.snow_cm), kbool(thresholds.ice_triggers_alone),
                kbool(thresholds.wake_early_on_data_failure),
                kint(thresholds.moderate_bonus_minutes),
                kint(thresholds.heavy_bonus_minutes),
                kbool(data_ok),
                kbool(result.trigger), kstr(result.severity),
                kint(result.extra_minutes), kdouble(result.total_snow_cm),
                kdouble(result.depth_change_cm), kbool(result.ice_seen),
                kint(result.hours_considered)))
    return rows


# --------------------------------------------------------------------------
# Alarms
# --------------------------------------------------------------------------

THURSDAY = datetime(2026, 12, 10, 3, 0)


def alarm_cases():
    specs = [
        ("weekday repeat, later today", dict(hour=6, minute=30, days=[0, 1, 2, 3, 4]), THURSDAY),
        ("weekday repeat, already gone", dict(hour=2, minute=0, days=[0, 1, 2, 3, 4]), THURSDAY),
        ("weekend only", dict(hour=9, minute=0, days=[5, 6]), THURSDAY),
        ("every day", dict(hour=7, minute=15, days=[0, 1, 2, 3, 4, 5, 6]), THURSDAY),
        ("single date", dict(hour=4, minute=15, days=[], dates=["2026-12-24"]), THURSDAY),
        ("date sooner than repeat", dict(hour=5, minute=0, days=[0], dates=["2026-12-11"]), THURSDAY),
        ("repeat sooner than date", dict(hour=5, minute=0, days=[4], dates=["2026-12-25"]), THURSDAY),
        ("one shot later today", dict(hour=7, minute=0, days=[], dates=[]), THURSDAY),
        ("one shot already gone", dict(hour=1, minute=0, days=[], dates=[]), THURSDAY),
        ("disabled", dict(hour=6, minute=0, days=[0, 1, 2, 3, 4], enabled=False), THURSDAY),
        ("all dates in the past", dict(hour=6, minute=0, days=[], dates=["2026-12-01"]), THURSDAY),
        ("mixed past and future dates", dict(hour=6, minute=0, days=[],
                                             dates=["2026-12-01", "2026-12-25"]), THURSDAY),
        ("snooze snaps from nine", dict(hour=6, minute=0, days=[0], snooze_minutes=9), THURSDAY),
        ("snooze snaps from seven", dict(hour=6, minute=0, days=[0], snooze_minutes=7), THURSDAY),
        ("snooze snaps from forty five", dict(hour=6, minute=0, days=[0], snooze_minutes=45), THURSDAY),
        ("midnight", dict(hour=0, minute=0, days=[0, 1, 2, 3, 4, 5, 6]), THURSDAY),
        ("noon", dict(hour=12, minute=0, days=[0, 1, 2, 3, 4, 5, 6]), THURSDAY),
        ("out of range values", dict(hour=47, minute=99, days=[0, 9, -2, 3]), THURSDAY),
        ("early offset applied", dict(hour=6, minute=30, days=[0, 1, 2, 3, 4],
                                      snow_aware=True, early_offset_minutes=45), THURSDAY),
        ("early offset ignored when fixed", dict(hour=6, minute=30, days=[0, 1, 2, 3, 4],
                                                 snow_aware=False,
                                                 early_offset_minutes=45), THURSDAY),
    ]
    rows = []
    for label, kwargs, now in specs:
        alarm = Alarm(**kwargs)
        nxt = alarm.next_occurrence(now)
        earliest = alarm.earliest_possible(now)
        rows.append("        A(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)" % (
            kstr(label), kint(alarm.hour), kint(alarm.minute),
            klist([str(d) for d in alarm.days]),
            klist([kstr(d) for d in alarm.dates]),
            kbool(alarm.enabled), kbool(alarm.snow_aware),
            kint(alarm.early_offset_minutes), kint(alarm.snooze_minutes),
            kstr(iso(now)),
            kstr(iso(nxt) if nxt else None),
            kstr(iso(earliest) if earliest else None),
            kstr(alarm.schedule_text()),
            kstr(alarm.time_text() + " " + alarm.meridiem())))
    return rows


# --------------------------------------------------------------------------
# Engine
# --------------------------------------------------------------------------

def engine_cases():
    from core import config
    from core.decide import Decision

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

        targets = ", ".join(
            "G(%s, %s, %s, %s)" % (kstr(t.alarm.id), kstr(iso(t.normal_at)),
                                   kstr(iso(t.target_at)), kbool(t.early))
            for t in engine.targets(now))
        alarms_src = ", ".join(
            "A2(%s, %s, %s, %s, %s, %s, %s)" % (
                kstr(spec.get("id")), kint(spec["hour"]), kint(spec["minute"]),
                klist([str(d) for d in spec.get("days", [])]),
                kbool(spec.get("snow_aware", True)),
                kint(spec.get("early_offset_minutes", 30)),
                kstr(spec.get("label", "Alarm")))
            for spec in alarm_specs)

        rows.append(
            "        E(\n"
            "            %s,\n"
            "            listOf(%s),\n"
            "            %s, %s, %s, %s, %s,\n"
            "            %s, %s, %s,\n"
            "            %s, %s, %s,\n"
            "            listOf(%s),\n"
            "            %s\n"
            "        )" % (
                kstr(label), alarms_src,
                kdouble(settings.snow_threshold_inches),
                kbool(settings.scale_with_severity),
                kint(settings.window_start_hour),
                kint(settings.check_lead_minutes),
                kint(settings.missed_alarm_grace_minutes),
                kstr(decision_spec[0]) if decision_spec else "null",
                kbool(decision_spec[1]) if decision_spec else "false",
                kint(decision_spec[2]) if decision_spec else "0",
                kstr(iso(now)),
                kstr(iso(window[0]) if window else None),
                kstr(iso(window[1]) if window else None),
                targets,
                kstr(engine.status_line(now))))
    return rows


# --------------------------------------------------------------------------
# Timers
# --------------------------------------------------------------------------

def timer_cases():
    rows = []
    for seconds, tenths in [(0, False), (5, False), (59, False), (60, False),
                            (300, False), (3599, False), (3600, False),
                            (3725, False), (86399, False), (-10, False),
                            (65.37, True), (0.0, True), (5.04, True),
                            (3600.0, True), (119.95, True)]:
        rows.append("        F(%s, %s, %s)" % (
            kdouble(seconds), kbool(tenths),
            kstr(format_duration(seconds, tenths))))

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
        steps.append("        C(%s, %s, %s, %s, %s, %s)" % (
            kstr(action), kdouble(amount), kdouble(timer.remaining()),
            kstr(timer.state), kbool(fired), kdouble(timer.progress())))

    laps = []
    clock2 = {"t": 0.0}
    watch = Stopwatch(clock=lambda: clock2["t"])
    watch.start()
    for advance in (5.0, 9.0, 6.0, 4.0):
        clock2["t"] += advance
        length = watch.lap()
        laps.append("        L(%s, %s, %s)" % (
            kdouble(advance), kdouble(length), kdouble(watch.elapsed())))
    best, worst = watch.best_and_worst()
    # a and b are Double? on the Kotlin side, so the summary row has to be
    # doubles too - an Int literal there is a type mismatch, not a warning.
    laps.append("        L(%s, %s, %s)" % (kdouble(0.0), kdouble(best),
                                           kdouble(worst)))
    return rows, steps, laps


# --------------------------------------------------------------------------

TEMPLATE = '''// GENERATED FILE - do not edit by hand.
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
}
'''


def main() -> int:
    durations, countdown, stopwatch = timer_cases()
    body = TEMPLATE % {
        "moon": ",\n".join(moon_cases()),
        "decide": ",\n".join(decide_cases()),
        "alarms": ",\n".join(alarm_cases()),
        "engine": ",\n".join(engine_cases()),
        "durations": ",\n".join(durations),
        "countdown": ",\n".join(countdown),
        "stopwatch": ",\n".join(stopwatch),
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as handle:
        handle.write(body)
    counts = {
        "moon": len(moon_cases()), "decisions": len(decide_cases()),
        "alarms": len(alarm_cases()), "engines": len(engine_cases()),
        "durations": len(durations), "countdown": len(countdown),
        "stopwatch": len(stopwatch),
    }
    print("wrote %s" % os.path.relpath(OUT, ROOT))
    for name, count in counts.items():
        print("  %-10s %3d cases" % (name, count))
    print("  %-10s %3d total" % ("", sum(counts.values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())

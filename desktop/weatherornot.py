#!/usr/bin/env python3
"""
Weather Or Not - a clock app whose alarm wakes you earlier when it snowed.

Alarms (as many as you like, with weekday repeats and one-off calendar
dates), a countdown timer, a stopwatch and a world clock - plus the part
that started it: an alarm that moves itself earlier when snow or ice
overnight means you need the extra time for the car and the kids.

    ./weatherornot.py              start the app
    ./weatherornot.py --check-now  ask the weather service once and print
    ./weatherornot.py --selftest   run the test suite, no network needed
    ./weatherornot.py --alarms     list the alarms and when they next ring

Desktop build for Linux. Standard library only: no pip install, no API key,
no account. The interface is phone-shaped on purpose - it is the blueprint
for the Android and iOS builds.

Idea: Ryan L Johnson. Project direction: Randolph J Johnson. Code: Claude.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core import __version__, alarmsound, config
from core.decide import decide
from core.engine import Engine, fetch_span, thresholds_from
from core.weather import WeatherError, fetch_conditions, get_provider


DAEMON_RING_MINUTES = 3


def _clock(when: datetime) -> str:
    hour = when.hour % 12 or 12
    return "%d:%02d %s" % (hour, when.minute, "am" if when.hour < 12 else "pm")


def run_check(settings, window):
    """Fetch the forecast and decide. Never raises."""
    try:
        provider = get_provider(settings.provider)
        past_hours, forecast_hours = fetch_span(window)
        samples = provider.fetch(settings.latitude, settings.longitude,
                                 past_hours=past_hours,
                                 forecast_hours=forecast_hours)
        return decide(samples, window[0], window[1],
                      thresholds_from(settings), data_ok=True)
    except WeatherError as exc:
        result = decide([], window[0], window[1],
                        thresholds_from(settings), data_ok=False)
        result.reasons = [str(exc)]
        return result
    except Exception as exc:
        result = decide([], window[0], window[1],
                        thresholds_from(settings), data_ok=False)
        result.reasons = ["Unexpected problem reading the forecast: %s" % exc]
        return result


def cli_check(settings) -> int:
    engine = Engine(settings)
    now = datetime.now()
    window = engine.forecast_window(now)

    print("Location:   %s (%.4f, %.4f)"
          % (settings.location_label, settings.latitude, settings.longitude))
    print("Provider:   %s" % settings.provider)

    conditions = fetch_conditions(settings.latitude, settings.longitude)
    if conditions.ok:
        print("Right now:  %s, %s %s"
              % (conditions.description,
                 conditions.temperature_text(settings.units),
                 conditions.wind_text(settings.units)))
    else:
        print("Right now:  %s" % conditions.description)

    if window is None:
        print("\nNo snow-aware alarm is set, so there is nothing to check.")
        return 0

    print("Window:     %s -> %s"
          % (window[0].strftime("%a %H:%M"), window[1].strftime("%a %H:%M")))
    print("Threshold:  %.1f in of new snow\n" % settings.snow_threshold_inches)

    result = run_check(settings, window)
    print(result.headline)
    for reason in result.reasons:
        print("  - %s" % reason)
    if result.trigger and result.extra_minutes:
        print("  - Severity %s: %d extra minutes."
              % (result.severity, result.extra_minutes))

    engine.note_decision(result, window)
    print("\nWhat would ring:")
    for target in engine.targets(now):
        mark = "  EARLY" if target.early else ""
        print("  %-14s %s  (normal %s)%s"
              % (target.alarm.label, _clock(target.target_at),
                 _clock(target.normal_at), mark))

    print("\nRaw: %s" % json.dumps(result.as_dict(), indent=2))
    return 0 if result.data_ok else 2


def cli_daemon(interval: float = 1.0) -> int:
    """Headless mode: no window, just checks and rings.

    This is what the systemd service runs. A windowed app dies with the X
    session at logout; this doesn't, so an alarm set on Tuesday still rings
    on Wednesday morning whatever happened to the desktop in between.

    Settings are re-read whenever the file changes, so the app and the
    daemon stay in step without talking to each other.
    """
    import time

    settings = config.load()
    engine = Engine(settings)
    sound = alarmsound.Alarm(volume=settings.volume)
    stamp = _config_stamp()
    ring_until = None
    print("weatherornot daemon started; settings at %s" % config.config_path(),
          flush=True)

    try:
        while True:
            now = datetime.now()

            current = _config_stamp()
            if current != stamp:
                stamp = current
                settings = config.load()
                engine.reload(settings)
                sound.volume = settings.volume
                print("[%s] settings reloaded" % _clock(now), flush=True)

            if engine.should_check(now):
                window = engine.forecast_window(now)
                engine.note_check_started(now)
                result = run_check(settings, window)
                engine.note_decision(result, window)
                _append_log(result, window)
                print("[%s] %s" % (_clock(now), result.headline), flush=True)

            if ring_until is not None:
                if now >= ring_until:
                    sound.stop()
                    ring_until = None
            else:
                due = engine.due(now)
                if due:
                    target = due[0]
                    engine.mark_fired(target)
                    label = "EARLY " if target.early else ""
                    print("[%s] %sALARM: %s (normal %s)"
                          % (_clock(now), label, target.alarm.label,
                             _clock(target.normal_at)), flush=True)
                    sound.volume = settings.volume
                    sound.start()
                    ring_until = now + timedelta(
                        minutes=max(1, DAEMON_RING_MINUTES))

            if int(now.timestamp()) % 600 == 0:
                engine.forget_old_firings(now)
                if engine.alarms.tidy(now):
                    engine.commit()
                    config.save(settings)

            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nstopping", flush=True)
    finally:
        sound.stop()
    return 0


def _config_stamp():
    try:
        return os.stat(config.config_path()).st_mtime_ns
    except OSError:
        return None


def _append_log(decision, window) -> None:
    entry = decision.as_dict()
    entry["checked_at"] = datetime.now().isoformat(timespec="seconds")
    entry["window_start"] = window[0].isoformat(timespec="minutes")
    entry["window_end"] = window[1].isoformat(timespec="minutes")
    entry["source"] = "daemon"
    try:
        os.makedirs(config.config_dir(), exist_ok=True)
        with open(config.log_path(), "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
    except OSError:
        pass


def cli_alarms(settings) -> int:
    engine = Engine(settings)
    now = datetime.now()
    alarms = engine.alarms.sorted()
    if not alarms:
        print("No alarms set.")
        return 0
    for alarm in alarms:
        when = alarm.next_occurrence(now)
        state = "on " if alarm.enabled else "off"
        snow = "snow-aware, up to %d min early" % alarm.early_offset_minutes \
            if alarm.snow_aware else "fixed time"
        print("[%s] %-14s %s %s  %-22s  %s"
              % (state, alarm.label, alarm.time_text(), alarm.meridiem(),
                 alarm.schedule_text(), snow))
        print("      next: %s"
              % (when.strftime("%a %Y-%m-%d %H:%M") if when else "never"))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="weatherornot",
        description="A clock app whose alarm wakes you earlier when it snowed.")
    parser.add_argument("--check-now", action="store_true",
                        help="fetch the forecast once, print the decision, and exit")
    parser.add_argument("--alarms", action="store_true",
                        help="list the alarms and when each next rings")
    parser.add_argument("--daemon", action="store_true",
                        help="run without a window: check the forecast and "
                             "ring on time (this is what the service runs)")
    parser.add_argument("--selftest", action="store_true",
                        help="run the test suite (no network needed)")
    parser.add_argument("--config", action="store_true",
                        help="print where settings and logs live")
    parser.add_argument("--version", action="version",
                        version="Weather Or Not %s" % __version__)
    args = parser.parse_args(argv)

    if args.config:
        print("settings: %s" % config.config_path())
        print("log:      %s" % config.log_path())
        return 0

    if args.daemon:
        return cli_daemon()

    if args.selftest:
        from tests import run_all
        return run_all()

    settings = config.load()
    if args.check_now:
        return cli_check(settings)
    if args.alarms:
        return cli_alarms(settings)

    from ui.app import run
    return run()


if __name__ == "__main__":
    sys.exit(main())

# Weather Or Not

[![tests](https://github.com/HoboChocolate/weatherornot/actions/workflows/tests.yml/badge.svg)](https://github.com/HoboChocolate/weatherornot/actions/workflows/tests.yml)

A clock app whose alarm **wakes you earlier only if it snowed or iced over
overnight** — so you get the extra time to clear the car and bundle the kids,
and you keep the sleep on the mornings you don't need it.

Set your normal wake-up time once. Every night it checks the overnight
forecast for where you are. Clear night: it stays quiet until your normal
alarm. Snow or ice: it gets you up early, and tells you why.

> Idea: Ryan. Project direction: Randolph J Johnson.
> Code written by Claude (Anthropic).

![Four screens of Weather Or Not](docs/preview.svg)

*Drawn from the app's own palette by `docs/preview.py`, not hand-maintained.*

## What's in it

A full clock app, not just the alarm:

- **Alarms** — as many as you like, each with weekday repeats *and* one-off
  dates picked off a calendar. Each one gets its own tone, its own snooze
  (1, 5, 10 or 30 minutes) and its own switch for whether the snow rule
  applies at all.
- **Five alarm tones** and an optional **fade-in** that starts barely
  audible and climbs to full volume over 15, 30 or 60 seconds — an even
  rise by ear, not a linear ramp that does nothing and then jumps.
- **Timer** — countdown with presets, pause, and +1 min.
- **Stopwatch** — laps, with the fastest and slowest marked.
- **World clock** — any city, with daylight saving handled by the system
  tz database rather than hard-coded offsets.
- **Light and dark themes**, following the desktop's own setting by default.
- **A live weather picture** at the bottom of the alarm screen — sun, moon,
  cloud, rain, falling snow, freezing rain — drawn in code, no image files,
  with tonight's real **moon phase** in the corner.

The window is deliberately phone-shaped, with phone controls: toggle
switches, sliders, segmented pills, a bottom tab bar. That's on purpose —
it's the blueprint for the Android and iOS builds, so those are a
translation rather than a fresh design.

## Status

| Platform | State |
|----------|-------|
| Linux desktop (Python/Tk) | working — `desktop/` |
| Browser | working — `web/`, live at [hobochocolate.com/weatherornot](https://hobochocolate.com/weatherornot) |
| Android | logic ported to Kotlin and passing conformance, app not built yet — `android/` |
| iOS | planned — needs iOS 26 (AlarmKit) plus a small push server |

The Python in `desktop/` is the reference implementation. Both ports are
checked against it by a generated conformance suite, so the phone, the
browser and the laptop can't quietly disagree about whether it snowed —
see [android/README.md](android/README.md) and [web/README.md](web/README.md).

The browser build is a real working copy of the rules, but a browser tab
cannot be a trustworthy alarm clock: it only rings while the page is open,
and background tabs get throttled. It says so on its own face. Use the
desktop build for a morning that matters.

## Running it

Python 3 and Tk. No dependencies, no API key, no account.

```bash
git clone https://github.com/HoboChocolate/weatherornot.git
cd weatherornot/desktop
./weatherornot.py
```

If Tk is missing on Linux Mint or Ubuntu:

```bash
sudo apt install python3-tk
```

### Keeping it running

```bash
cd weatherornot/service
./install.sh
```

That autostarts the app at login *and* installs a systemd user service
running a headless alarm daemon — because a windowed app dies with the X
session at logout, and an alarm that quietly disappeared is worse than no
alarm. The app and the daemon share one settings file and watch it for
changes, so alarms you set in the window are picked up within a second.

See [service/README.md](service/README.md) for the daemon, surviving
logout, and using `rtcwake` so a sleeping laptop wakes itself up in time to
check the weather.

### Without waiting until morning

```bash
./weatherornot.py --check-now   # real forecast, full verdict, what would ring
./weatherornot.py --alarms      # every alarm and when it next goes off
./weatherornot.py --selftest    # 213 tests, no network needed
./weatherornot.py --daemon      # headless mode, straight to the terminal
./weatherornot.py --config      # where settings and the decision log live
```

`--check-now` is the quickest way to see whether it's reading your weather
correctly. It prints current conditions, the overnight window it judged,
every rule that fired, and which alarms that would move.

Every decision is appended to `~/.config/weatherornot/decisions.log` as one
line of JSON, so if it wakes you at 5:40 you can see exactly what it saw.

## How it decides

The rules are in [RULES.md](RULES.md) in plain English, and in
`desktop/core/decide.py` as the reference implementation. In short: new snow
over a threshold, any freezing rain, snow on the ground getting deeper, or
measurable precipitation at or below freezing. Heavier weather buys more
lead time. Cold alone doesn't count. Rain above freezing doesn't count. Snow
that fell yesterday afternoon doesn't count.

Two things the design insists on:

- **The normal alarm never depends on the network.** The overnight check can
  only *add* an earlier alarm, never remove the one you set. A failed
  forecast keeps your normal time (there's a setting to flip that).
- **An alarm an hour late is worse than none.** If the machine slept through
  the early alarm, it still rings inside a 45-minute grace period and then
  keeps quiet, leaving the normal alarm to do its job.

## Layout

```
RULES.md                  the decision spec - the real source of truth
docs/ARCHITECTURE.md      the mobile plan, and why iOS is the hard one
service/                  systemd daemon, autostart, rtcwake notes
tools/
  make_parity_vectors.py  one set of cases -> Kotlin source and JSON
  parity_js.js            runs those cases through web/rules.js
android/                  the Kotlin port of core/, and the app to come
web/                      the browser build; rules.js is the port of core/
desktop/
  weatherornot.py         entry point and the command-line modes
  core/                   no GUI anywhere in here, all of it tested
    decide.py             the snow rules. Pure functions. Port this first.
    engine.py             which alarm rings when, and when to check
    moon.py               lunar phase, from the standard Meeus series
    alarms.py             alarms, repeats, calendar dates
    timers.py             countdown and stopwatch, on a monotonic clock
    worldclock.py         cities and time zones
    weather.py            Open-Meteo and NWS clients, unit normalisation
    alarmsound.py         five tones and the fade-in, generated as WAVs
    config.py             settings, with migration from the old format
  ui/
    theme.py              light and dark palettes, contrast-checked
    widgets.py            the phone-style controls, drawn on canvases
    icons.py              every icon, drawn in code
    weatherart.py         the animated weather scene
    screens.py            the five screens
    app.py                the phone shell and the clock
  tests/                  213 tests, including the whole UI headlessly
```

### About those UI tests

Tk needs a display, and there isn't always one. `tests/faketk.py` stands in
for tkinter: it draws nothing, but it records every canvas item, runs every
event handler and queues every `after` callback. That's enough to build the
whole app, tap its buttons, switch themes, fire an alarm and snooze it —
which catches the bugs that would otherwise only turn up on a real machine
at six in the morning.

## Weather data

Default is [Open-Meteo](https://open-meteo.com/) — free, no key, worldwide,
and it reports hourly snowfall and snow depth rather than just a text
summary. The US [National Weather
Service](https://www.weather.gov/documentation/services-web-api) is also
wired up as a key-free cross-check.

## Licence

MIT — see [LICENSE](LICENSE).

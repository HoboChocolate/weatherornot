# How this gets built on three platforms

Short answer to "can we do this?": **yes on all three, but the three are not
equally hard, and the reason is platform alarm policy, not weather data.**

Weather data is the easy part. The hard part is the same on every platform:
*something has to wake up at 4am, decide, and move the alarm.*

---

## What's shared

- **`RULES.md`** - the decision spec. One set of rules, three implementations.
- **`desktop/core/decide.py`** - reference implementation of the snow rules,
  pure functions, no network or GUI. Port target for Kotlin and Swift.
- **`desktop/core/engine.py`** - which alarm rings when, when to check the
  forecast, snooze and grace-period handling. Also pure: every method takes
  `now`, so it ports without touching platform clocks.
- **`desktop/core/alarms.py`**, **`timers.py`**, **`worldclock.py`**,
  **`moon.py`** - the rest of the clock app's logic, same deal. The moon
  phase is the standard Meeus low-precision series; a simpler
  mean-lunation model drifts far enough to name the wrong phase, which is
  worth knowing before anyone reimplements it from scratch.
- **`desktop/core/alarmsound.py`** - the tones are lists of (frequency,
  seconds), and the fade is built into the audio rather than driven by a
  volume control. Android and iOS both have their own way to ramp an
  alarm, so the mobile builds should use that and keep only the patterns.
- **`desktop/tests/`** - 208 tests. The Kotlin and Swift ports should pass
  the same decision and scheduling cases with the same sample data; they are
  the real specification of behaviour.
- **The screen layout.** The desktop window is phone-shaped and uses phone
  controls on purpose: five screens in a bottom tab bar (Alarm, Timer,
  Stopwatch, World, Settings), the same alarm list and editor, the same
  calendar, the same light and dark palettes in `ui/theme.py`. The mobile
  builds should keep the arrangement and swap Tk canvases for native views.
- **Weather provider**: Open-Meteo (free, no key, worldwide, hourly snowfall
  and snow depth). NWS is wired up as a US cross-check, also key-free.

---

## Linux desktop - done, working

Python 3 + Tkinter, standard library only. Full clock app: alarms, timer,
stopwatch, world clock, light and dark themes, animated weather art. Checks
the forecast two hours before the earliest snow-aware alarm, re-checks every
20 minutes, and rings with a tone it generates itself.

Four desktop-specific wrinkles, all handled:

- **The laptop sleeps.** A loop that asks "is it time yet?" every second sails
  straight past an alarm the machine slept through. `SuspendWatcher` notices
  the gap, and a 45-minute grace period means a late wake still rings - after
  that it keeps quiet and lets the normal alarm do its job.
- **Logout kills a windowed app.** `--daemon` runs the same engine with no
  GUI, installed as a systemd user service. The app and the daemon share one
  settings file and watch its mtime, so they stay in step without talking.
- **A closed lid runs nothing.** `rtcwake` can arm the hardware clock so the
  machine wakes itself in time to check; see `service/README.md`.
- **No audio player guaranteed.** It tries paplay, aplay, pw-play, ffplay,
  mpv, afplay, then falls back to the toolkit bell.

The one thing the daemon can't do is snooze - there's no window to tap, so it
rings for three minutes and stops.

---

## Android - straightforward, and it needs no server

Android lets an app do the whole job on the phone:

- `AlarmManager.setAlarmClock()` for the user-facing alarm - shows in the
  status bar, survives Doze, and is the one alarm type Android treats as
  genuinely user-critical.
- `setExactAndAllowWhileIdle()` for the overnight weather check.
- `SCHEDULE_EXACT_ALARM` / `USE_EXACT_ALARM` permission. Alarm clock apps are
  an explicitly allowed use for `USE_EXACT_ALARM`, so no per-user prompt.
- A foreground service while ringing, so the OS can't kill the alarm.
- `BOOT_COMPLETED` receiver to reschedule after a restart.

Plan: schedule the normal alarm immediately. At check time, wake, fetch the
forecast, and if the rules fire, schedule a second earlier alarm and cancel it
if a later re-check clears up. The normal alarm never depends on the network.

Watch out for: aggressive OEM battery managers (Samsung, Xiaomi, OnePlus kill
background work harder than stock Android). Standard answer is to ask the user
once for a battery-optimisation exemption, and to say plainly in the UI that
the app needs it to work.

**Android can ship first, standalone, with no backend at all.**

---

## iOS - possible now, but it needs a small server

This used to be a flat no. It changed with iOS 26.

**AlarmKit** (iOS 26+, also iPadOS 26) gives third-party apps real alarms -
Lock Screen, Dynamic Island, and crucially able to break through Focus modes
and silent mode, which notification-based "alarm" apps never could. Before
AlarmKit, a third-party alarm could be silenced by a Focus or fail after a
restart, which is why nobody trusted them.

The catch is the part we need. AlarmKit alarms are **scheduled in advance and
owned by the system**. There is no public API that runs your app's code when
an alarm fires, and no way to bring your app to the foreground at a scheduled
time. So the app cannot wake itself at 4am to think.

Background options, in order of reliability:

1. **Silent push from our own server** - reliable, and the recommended route.
   A small backend knows each user's location, alarm time and thresholds. At
   check time it runs the same rules, and if they fire it sends a push. The
   app wakes, schedules the early alarm through AlarmKit, done.
2. **`BGTaskScheduler` background refresh** - no server needed, but iOS
   decides when (or whether) it runs, based on how often the user opens the
   app. Fine as a backstop. Not something to promise a user who has to be at
   work at 7.

So: **push primary, background refresh as a backstop, normal alarm always
scheduled locally.** Worst case - server down, push missed, phone offline -
the user wakes at their normal time. That is the right direction to fail.

Other AlarmKit limits worth knowing before we design screens: alarm volume
follows the system ringer and can't be overridden, and there's no API to use
Apple's built-in alarm tones, so we ship our own sounds.

---

## The backend (only needed for iOS)

Small, and it fits what's already running on Cloudflare:

- **Cloudflare Workers** with a Cron Trigger, running every 15 minutes.
- **D1** holding device tokens, coordinates, alarm times, thresholds.
- Same rules as `RULES.md`, ported to TypeScript - a fourth implementation, so
  the shared test cases matter.
- APNs over HTTP/2 with token-based (JWT) auth.

Privacy: it stores coarse coordinates and an alarm time. Round the coordinates
to ~1 km before storing - nobody needs a street address to forecast snow, and
a database of where people sleep and when they wake is not a thing to keep.

---

## Rough order of work

| Phase | What | Needs |
|-------|------|-------|
| 0 | Linux desktop app: clock app, rules locked down, 208 tests | done |
| 1a | Kotlin port of `core/`, proved against the Python | done - `android/` |
| 1b | Android app: `:app` module, AlarmManager, Compose UI | next |
| 2 | Cloudflare Worker + D1 + APNs | TypeScript port of the rules |
| 3 | iOS app on AlarmKit | Swift port, iOS 26 minimum |
| 4 | Polish: widgets, school-closure feeds, shared household alarms | |

The translation itself is done: `android/core` is the Kotlin port, and
`tools/make_parity_vectors.py` generates a conformance suite that holds it
to the Python's answers - 525 checks across 120 cases. What is left of
phase 1 is Android proper: the `:app` module, AlarmManager wiring, and the
screens in Compose.

## Costs, if it goes to the stores

- Google Play: $25, one time.
- Apple Developer Program: $99/year - and iOS can't be built or signed without
  a Mac.
- Open-Meteo: free for non-commercial use; a paid tier if this ever gets real
  traffic. NWS is free with no commercial restriction but US-only, which is a
  reasonable fallback for a snow app aimed at the northern US.

## Open questions for Ryan

1. One alarm or several (weekday vs weekend)?
2. Should school or road closures feed in, not just snowfall? Montana DOT and
   many districts publish feeds.
3. If it snows hard *during* the morning after you're already up, do you want a
   heads-up, or is the alarm the whole product?
4. Should a second person in the house get the same early alarm - partner,
   older kid who drives?

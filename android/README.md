# Android

The Kotlin port of `desktop/core`, and eventually the Android app itself.

> **Not yet compiled.** This was written in an environment with no Kotlin
> toolchain, so it has been reviewed line by line against the Python but
> never built. Run `./run-parity.sh` before trusting a word of it. Expect to
> fix a few compile errors on the first pass — that is what the first pass
> is for.

## Why this is a directory and not a branch

Branches are for work that gets merged and then disappears. The Android app
never merges into the Python desktop app — they live side by side for as
long as the project does, sharing one set of rules.

So the layout is:

```
weatherornot/
  RULES.md        the decision spec - both platforms obey this
  desktop/        Python app (the reference implementation)
  android/        Kotlin port + the Android app
  service/        systemd daemon for the desktop
  tools/          generates the conformance suite from the Python
```

One repository, one issue tracker, one place where RULES.md lives. If the
snow threshold logic changes, the change and both implementations land in
the same commit, and nothing silently drifts.

**Branches still do the work.** The distinction is:

- a *branch* is the unit of change — `android-core-port`, `fix-snooze-drift`
- a *directory* is the unit of platform — `desktop/`, `android/`

So the cycle is the ordinary one:

```bash
git checkout -b whatever-youre-doing
# ... work ...
git add -A && git commit
git push -u origin whatever-youre-doing
gh pr create          # or open it on github.com
# review it, merge it, delete the branch
git checkout main && git pull && git branch -d whatever-youre-doing
```

The port arrived on the `android-core-port` branch and merged into `main`.
The branch is gone; the directory stays.

The alternative is a second repository, `weatherornot-android`. That buys
cleaner CI and costs you the shared spec: RULES.md gets copied, the copies
drift, and one morning the phone and the laptop disagree about whether it
snowed. Not worth it for a two-platform project.

## Running the conformance suite

This is the point of the whole arrangement. `desktop/` is the reference
implementation; every case in `ParityVectors.kt` was run through the Python
and its answer recorded. The Kotlin has to produce the same answers.

```bash
cd android
./run-parity.sh
```

It needs a Kotlin compiler and nothing else — no Gradle, no network, no
dependency resolution. Android Studio ships one; otherwise
`sudo snap install --classic kotlin` on Mint.

Through Gradle instead, if you'd rather it fetched its own:

```bash
./gradlew :core:parity
```

After changing a rule, regenerate the answers from the Python and make the
Kotlin agree again:

```bash
python3 ../tools/make_parity_vectors.py
./run-parity.sh
```

Never hand-edit `ParityVectors.kt`. If a vector looks wrong, the Python is
wrong — fix it there, regenerate, and both platforms move together.

## What is ported

Everything in `desktop/core` that is pure logic:

| Kotlin | from | what it is |
|--------|------|------------|
| `Decide.kt` | `decide.py` | the snow rules |
| `Engine.kt` | `engine.py` | which alarm rings when, and when to check |
| `Alarms.kt` | `alarms.py` | alarms, repeats, calendar dates, snooze |
| `Timers.kt` | `timers.py` | countdown and stopwatch |
| `WorldClock.kt` | `worldclock.py` | cities and zones |
| `Moon.kt` | `moon.py` | lunar phase, Meeus series |
| `Tones.kt` | `alarmsound.py` | the tone patterns and the fade curve |
| `Weather.kt` | `weather.py` | models, WMO tables, unit normalisation |

`:core` is a plain Kotlin/JVM library, not an Android one. That is
deliberate: its tests run on any JVM in about a second instead of needing
an emulator, and nothing in it can accidentally reach for a `Context`.

## What is deliberately not ported

- **HTTP and JSON.** Every Android project already has an opinion
  (OkHttp, Retrofit, kotlinx-serialization) and a hand-rolled client here
  would only be in the way. `Weather.kt` stops at the seam: implement
  `WeatherSource`, decode the response however you like, fill in
  `HourlyPayload`, and `OpenMeteo.toSamples` does the unit normalisation —
  which is the part worth having tested.
- **Playing sound.** `Tones.kt` has the patterns and the fade curve; the
  desktop generates WAVs because it must, Android has `ToneGenerator`,
  `AudioTrack` and its own alarm ramp.
- **The interface.** The desktop screens are the blueprint — same five
  tabs, same alarm editor, same calendar — but they get rebuilt in
  Compose.

## Next, for an actual app

1. `./run-parity.sh` until it passes. Fix the Kotlin, not the vectors.
2. Add an `:app` module to `settings.gradle.kts` and wire it to `:core`.
3. `AlarmManager.setAlarmClock()` for the user-facing alarm,
   `setExactAndAllowWhileIdle()` for the overnight forecast check, a
   `BOOT_COMPLETED` receiver to reschedule after a restart, and a
   foreground service while ringing.
4. Permissions: `USE_EXACT_ALARM` (alarm clocks are an allowed use, so no
   per-user prompt), `POST_NOTIFICATIONS`, `INTERNET`, and ask once for a
   battery-optimisation exemption — Samsung and Xiaomi kill background
   work harder than stock Android.
5. Persist settings with DataStore; the shape is `desktop/core/config.py`.

Android can ship standalone with no server at all. See
[../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md) for why iOS cannot.

# Android

The Kotlin port of `desktop/core`, and the Android app built on it.

> **`:core` — finished and agreeing with the Python.** 830 conformance
> checks across 138 cases: every snow rule, all 45 moon phases, alarm
> scheduling, engine windows, timers, the tones, raw forecast responses
> decoded, the settings file round-tripped, and whether the alarm
> actually goes off. Run `./run-parity.sh`; it takes a few seconds and
> needs no Android SDK.
>
> **`:app` — compiles, not yet run.** Every screen, the alarm
> scheduling, the ringing, the sound. CI builds the debug APK and runs
> its unit tests on every push. Nobody has watched it wake anyone up
> yet: open the `android` folder in Android Studio, run it on a phone,
> and set an alarm for two minutes' time.

## Two modules

```
android/
  core/   plain Kotlin. No Android anywhere in it, on purpose: the whole
          conformance suite runs on any JVM in a couple of seconds
          rather than needing an emulator.
  app/    the Android app. Compose, one activity, three receivers.
```

The split is doing real work. Anything that can be decided without a
screen lives in `core/` where it is checked against the Python on every
push — the rules, the engine, the JSON of a forecast response, the
settings file, and the schedule the app is told to set. `app/` does the
things only Android can do: draw, ring, and wake the phone up.

That is why `Planner` exists. Working out which moment to set an exact
alarm for has half a dozen edge cases in it — a snooze landing before the
next alarm, an alarm still inside its grace period after a reboot, a
dated alarm months out that should not hold a slot. All of that is in
`core/Plan.kt` with tests on it, and `app/alarm/Scheduling.kt` just sets
what the plan says.

## Building it

Open the `android` folder in Android Studio and let it sync. Versions are
in `gradle/libs.versions.toml`; they were current in December 2026 and
Studio's upgrade assistant will offer newer.

From the command line:

```bash
./run-parity.sh                 # the conformance suite, no SDK needed
./gradlew :app:assembleDebug    # the app, SDK needed
```

`run-parity.sh` passes `--configure-on-demand`, which is what keeps the
conformance suite runnable without the Android toolchain: otherwise
Gradle configures `:app` first and insists on downloading the Android
plugin before running a test that has nothing to do with Android.

## What the app does that the desktop cannot

- **Exact alarms.** `setAlarmClock`, which is the one that survives doze
  and battery saver and puts the alarm icon in the status bar. Settings
  says so plainly if the permission is off, because without it this is a
  decoration rather than an alarm clock.
- **Surviving the gap.** The forecast is checked at twenty to four and
  the alarm rings at six, and the process in between is gone. Whatever
  the check worked out goes to disk through `core/EngineState.kt`.
- **Coming back from a reboot.** A restart clears every alarm the system
  was holding. `BootReceiver` re-plans, and if the phone was off at 6:30
  and came back at 6:34, it rings — that is what the grace period is for.
- **Ringing over the lock screen**, with the tone on the alarm stream so
  it is heard through silent mode.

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
  web/            the browser build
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

It uses a Kotlin compiler directly if you have one — no Gradle, no
network, no dependency resolution — and falls back to Gradle, which
fetches its own. Android Studio ships a compiler; so does
`sudo snap install --classic kotlin` on Mint.

Straight through Gradle instead:

```bash
gradle :core:parity
```

There is no `gradlew` in the repo yet. Run `gradle wrapper` once on a
machine that has Gradle and commit what it writes, and `./gradlew` will
work for everyone after that.

Expected output:

```
Weather Or Not - Kotlin conformance against the Python reference
------------------------------------------------------------------
  moon          135 checks  ok
  decisions     126 checks  ok
  alarms        100 checks  ok
  engine         72 checks  ok
  durations      15 checks  ok
  countdown      36 checks  ok
  stopwatch      10 checks  ok
  kotlin-only    57 checks  ok
------------------------------------------------------------------
551 checks passed - the Kotlin agrees with the Python.
```

After changing a rule, regenerate the answers from the Python and make the
Kotlin agree again:

```bash
python3 ../tools/make_parity_vectors.py
./run-parity.sh
```

Never hand-edit `ParityVectors.kt`. If a vector looks wrong, the Python is
wrong — fix it there, regenerate, and both platforms move together.

CI enforces this: a job regenerates the vectors from the Python on every
push and fails if the committed file differs. Without that check, someone
could change a rule in the Python, leave the vectors stale, and the Kotlin
would keep passing against yesterday's answers.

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

## A note on the build files

`settings.gradle.kts` names Maven Central by its CDN hostname,
`https://repo1.maven.org/maven2`, rather than using Gradle's
`mavenCentral()` shorthand. Same artifacts; the shorthand resolves to
`repo.maven.apache.org`, which some networks do not allow through. The
shorthand is still listed after it, so nothing is lost.

`:core` targets Java 17 bytecode — what Android's toolchain expects — but
does not pin a JDK toolchain, so it builds on 17 or anything newer rather
than failing on a machine that happens to have 21.

## Next, for an actual app

1. Add an `:app` module to `settings.gradle.kts` and wire it to `:core`.
2. `AlarmManager.setAlarmClock()` for the user-facing alarm,
   `setExactAndAllowWhileIdle()` for the overnight forecast check, a
   `BOOT_COMPLETED` receiver to reschedule after a restart, and a
   foreground service while ringing.
3. Permissions: `USE_EXACT_ALARM` (alarm clocks are an allowed use, so no
   per-user prompt), `POST_NOTIFICATIONS`, `INTERNET`, and ask once for a
   battery-optimisation exemption — Samsung and Xiaomi kill background
   work harder than stock Android.
4. Persist settings with DataStore; the shape is `desktop/core/config.py`.

Android can ship standalone with no server at all. See
[../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md) for why iOS cannot.

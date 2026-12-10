# The decision rules

This is the plain-English version of `desktop/core/decide.py`. Every platform
(Linux desktop, Android, iOS) must behave the same way, so this file is the
spec and that module is the reference implementation. Change this file first,
then the code, then the tests.

## The question

Overnight, between the **window start** (8pm the evening before, by default)
and the **early alarm time**, did enough snow or ice arrive that clearing the
car and getting the kids out will take longer than usual?

If yes, ring early. If no, stay quiet until the normal alarm.

One forecast serves every alarm. The weather doesn't differ between a 6:30
and a 7:00 alarm, so the window runs from the evening before to the earliest
moment any snow-aware alarm could possibly ring, and the same answer is
applied to all of them. Each alarm has its own switch for whether the rule
applies at all - a gym alarm can stay at 5:00 whatever the sky is doing -
and its own lead time.

## What counts

Any one of these is enough to ring early:

| # | Rule | Default |
|---|------|---------|
| 1 | New snow accumulated during the window | ≥ 0.4 in (1.0 cm) |
| 2 | Freezing rain or freezing drizzle at any hour (WMO codes 56, 57, 66, 67) | on its own |
| 3 | Snow falling (codes 71, 73, 75, 77, 85, 86) with at least half the snow threshold | ≥ 0.2 in |
| 4 | Measurable precipitation while at or below freezing, whatever the provider labels it | ≥ 0.2 mm at ≤ 0.5 °C |
| 5 | Snow already on the ground got deeper over the window | ≥ 0.4 in (1.0 cm) |

Rule 4 is the catch-all. Providers disagree about how to label a wet, barely
freezing night, and that is exactly the night the driveway turns to glass.

## How much earlier

Severity scales the lead time, so a dusting doesn't cost the same sleep as a
foot of snow:

| Severity | When | Extra minutes |
|----------|------|---------------|
| light | threshold met | +0 |
| moderate | 2× the snow threshold, **or any ice** | +10 |
| heavy | 4× the snow threshold, or ice plus moderate snow | +20 |

So with a 6:30 normal alarm and a 30-minute offset: light snow rings at 6:00,
a moderate night at 5:50, a heavy one at 5:40.

Ice is never "light". Sweeping four inches of powder off a car is faster than
chipping a quarter inch of glaze off the windshield.

## What does not count

- **Cold alone.** -20 °F and clear is not a reason to lose sleep.
- **Rain above freezing.** Wet is not slow.
- **Snow outside the window.** What fell at lunchtime yesterday has already
  been dealt with; only the overnight window is judged.
- **Forecast snow for later that day.** The question is what's on the car now,
  not what's coming at 4pm.

## When the forecast can't be reached

Default: **keep the normal alarm** and log the failure. A missed early alarm
costs one scramble; a false early alarm costs sleep every time the Wi-Fi
hiccups. There is a setting for people who would rather be woken early on a
failed check — it is off by default.

The normal alarm must never depend on the network. On every platform it is
scheduled the moment the user sets it, and the overnight check can only ever
*add* an earlier alarm. If the check never runs, the normal alarm still rings.

## Window edges

- Window start: 8pm local, the evening before the alarm (configurable).
- Window end: the early alarm time, minus the largest possible severity bonus.
- The forecast check starts `check_lead_minutes` (default 120) before the
  earliest moment the alarm could possibly ring, and repeats every 20 minutes
  until the early alarm time, so a storm that arrives at 4am is still caught.

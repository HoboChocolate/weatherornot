# Weather Or Not

An alarm clock that wakes you earlier **only if it snowed or iced over
overnight** — so you get the extra time to clear the car and bundle the kids,
and you don't lose the sleep on the mornings you don't need it.

Set your normal wake-up time once. Every night the app checks the overnight
forecast for where you are. Clear night: it stays quiet until your normal
alarm. Snow or ice: it gets you up early, and tells you why.

> Idea: Ryan. Project direction: Randolph J Johnson.
> Code written by Claude (Anthropic).

## Status

| Platform | State |
|----------|-------|
| Linux desktop (Python/Tk) | working — this repo |
| Android | planned — see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| iOS | planned — needs iOS 26 (AlarmKit) plus a small push server |

## The desktop app

No dependencies beyond Python 3 and Tk. No API key. No account.

```bash
git clone https://github.com/HoboChocolate/weatherornot.git
cd weatherornot/desktop
./weatherornot.py
```

If Tk is missing on Linux Mint or Ubuntu:

```bash
sudo apt install python3-tk
```

### Try it without waiting until morning

```bash
./weatherornot.py --check-now   # ask the forecast once and print the verdict
./weatherornot.py --selftest    # run the 20 decision tests, no network needed
./weatherornot.py --config      # where settings and the decision log live
```

`--check-now` is the quickest way to see whether it's reading your weather
correctly. It prints the overnight window it judged, every rule that fired,
and the raw numbers behind the decision.

### Settings

Everything is in the app's two tabs, and saved to
`~/.config/weatherornot/config.json`:

- **Normal wake-up time** and how many minutes earlier a snow day should be
- **Days** the alarm is armed for
- **Location**, by name — type "Billings" and hit Look up
- **How much new snow counts** (default 0.4 in)
- Whether ice alone is enough (default yes — ice is worse than snow)
- Whether heavier weather buys more time (up to 20 extra minutes)
- What to do if the forecast can't be reached (default: normal alarm)

Every decision is appended to `~/.config/weatherornot/decisions.log` as one
line of JSON, so if it wakes you at 5:40 you can see exactly what it saw.

## How it decides

The rules live in [RULES.md](RULES.md) in plain English, and in
`desktop/core/decide.py` as the reference implementation. In short: new snow
over a threshold, any freezing rain, snow on the ground getting deeper, or
measurable precipitation at or below freezing. Cold alone doesn't count. Rain
above freezing doesn't count. Snow that fell yesterday afternoon doesn't count.

The normal alarm is never at the mercy of the network — the overnight check can
only *add* an earlier alarm, never remove the one you set.

## Layout

```
RULES.md                  the decision spec — the real source of truth
docs/ARCHITECTURE.md      the mobile plan, and why iOS is the hard one
desktop/
  weatherornot.py         the app, and the --check-now / --selftest commands
  core/decide.py          the rules. Pure functions, no I/O. Port this.
  core/weather.py         Open-Meteo and NWS clients, with unit normalisation
  core/scheduler.py       alarm timing, and spotting a laptop that slept
  core/alarmsound.py      generates its own alarm tone, finds a player
  core/config.py          settings in ~/.config/weatherornot/
  tests/test_decide.py    20 tests, no network
```

## Weather data

Default is [Open-Meteo](https://open-meteo.com/) — free, no key, worldwide,
and it reports hourly snowfall and snow depth rather than just a text summary.
The US [National Weather Service](https://www.weather.gov/documentation/services-web-api)
is also wired up as a key-free cross-check.

## Licence

MIT — see [LICENSE](LICENSE).

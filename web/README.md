# Weather Or Not — the browser build

The whole app, running on a page: live forecast, the real snow rules, your
settings kept on your own device. Live at
[hobochocolate.com/weatherornot](https://hobochocolate.com/weatherornot).

Four files, no build step, no dependencies, no server.

```
index.html           the five screens, as markup
app.css              the palette from desktop/ui/theme.py, light and dark
app.js               screens, Open-Meteo, localStorage, Web Audio, ringing
rules.js             the port of desktop/core - no DOM, no network, no storage
parity-vectors.json  generated; the Python's answers to 120 cases
```

## The one honest caveat

**A browser tab is not a dependable alarm clock.** It can only ring while the
page is open and the device is awake, and browsers are entitled to throttle a
background tab to almost nothing. The page says this itself, under the phone.
Everything else is real.

## Why rules.js has no DOM in it

`rules.js` is a straight port of `desktop/core`: samples in, a decision out.
Keeping the browser plumbing in `app.js` is what lets the rules be tested in
Node with no browser at all:

```sh
node tools/parity_js.js
```

That runs the same 120 cases the Kotlin port is held to — generated from the
Python, which is the reference implementation — and asserts the same answers.
543 checks. It runs in CI on every push, alongside the Kotlin's 551 and the
Python's 213.

If you change a rule: change it in `desktop/core`, regenerate with
`python3 tools/make_parity_vectors.py`, then make `rules.js` agree.

## Three things JavaScript gets wrong if you port carelessly

Each of these is a real difference from the Python, and each has a comment
in `rules.js` where it bites:

- **`%` keeps the sign of the dividend.** Python's doesn't. Every angle wrap
  in the moon code goes through one `wrap360` helper for this reason — the
  same trap the Kotlin port has.
- **The week starts on Sunday.** `Date.getDay()` returns 0 for Sunday;
  Python's `weekday()` returns 0 for Monday. `weekdayOf()` is the only place
  that conversion happens.
- **Date strings without a zone.** Open-Meteo stamps hours in the location's
  own wall clock with no offset on the end. `parseTimestamp` builds a *local*
  `Date` by hand rather than letting the engine guess, which for some formats
  means UTC and shifts the whole night.

## Running it locally

Any static server, because `rules.js` is loaded as a script:

```sh
cd web && python3 -m http.server 8000
```

Then <http://localhost:8000>.

Add `?screen=timer` (or `alarm`, `stopwatch`, `world`, `settings`) to open on
a particular screen. In an iframe it drops the phone bezel and fills the
frame, which is how the project page embeds it.

## Where the settings live

One `localStorage` key, `weatherornot.v1`, holding settings and alarms. No
account, no server, nothing leaves the device except the forecast request to
Open-Meteo. "Forget everything and start over" in Settings clears it. If
storage is unavailable — a locked-down iframe, private browsing — the app
still works and says once that it won't remember anything.

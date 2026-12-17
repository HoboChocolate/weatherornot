#!/usr/bin/env node
/*
 * The conformance suite for the browser build.
 *
 * Every case in web/parity-vectors.json was run through the Python desktop
 * app, which is the reference implementation, and its answer recorded.
 * This runs the same cases through web/rules.js and insists on the same
 * answers - so the page on the website cannot quietly disagree with the
 * laptop or the phone about whether it snowed.
 *
 *     node tools/parity_js.js
 *
 * No dependencies and no test framework: it runs anywhere Node does.
 */
'use strict';

const fs = require('fs');
const path = require('path');

const ROOT = path.dirname(__dirname);
const Rules = require(path.join(ROOT, 'web', 'rules.js'));
const vectors = JSON.parse(
  fs.readFileSync(path.join(ROOT, 'web', 'parity-vectors.json'), 'utf8'));

let checks = 0;
const failures = [];

function check(label, expected, actual) {
  checks++;
  if (!Object.is(expected, actual) && expected !== actual) {
    failures.push(`${label}\n      expected: ${JSON.stringify(expected)}` +
      `\n      actual:   ${JSON.stringify(actual)}`);
  }
}

function checkNear(label, expected, actual, tolerance = 1e-5) {
  checks++;
  if (!(Math.abs(expected - actual) <= tolerance)) {
    failures.push(`${label}\n      expected: ${expected}` +
      `\n      actual:   ${actual}\n      off by:   ${Math.abs(expected - actual)}`);
  }
}

/* The vectors carry wall-clock strings. Local for everything the rules
 * reason about, UTC for the moon, which is the same split the Python makes. */
function local(stamp) {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})$/.exec(stamp);
  return new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6], 0);
}

function utc(stamp) {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})$/.exec(stamp);
  return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]));
}

function stamp(date) {
  if (!date) return null;
  const pad = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-` +
    `${pad(date.getDate())}T${pad(date.getHours())}:` +
    `${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
}

// -- the groups -------------------------------------------------------------

function moon() {
  for (const c of vectors.moon) {
    const when = utc(c.instant);
    checkNear(`moon lit @ ${c.instant}`, c.lit, Rules.moon.illumination(when));
    check(`moon name @ ${c.instant}`, c.name, Rules.moon.name(when));
    check(`moon waxing @ ${c.instant}`, c.waxing, Rules.moon.isWaxing(when));
  }
}

function decisions() {
  for (const c of vectors.decisions) {
    const samples = c.hours.map((h) => ({
      time: local(h.time),
      temperatureC: h.tempC,
      precipitationMm: h.precipMm,
      snowfallCm: h.snowCm,
      snowDepthCm: h.depthCm,
      weatherCode: h.code
    }));
    const thresholds = Rules.defaultThresholds({
      snowCm: c.thresholds.snowCm,
      iceTriggersAlone: c.thresholds.iceAlone,
      wakeEarlyOnDataFailure: c.thresholds.wakeOnFailure,
      moderateBonusMinutes: c.thresholds.moderateBonus,
      heavyBonusMinutes: c.thresholds.heavyBonus
    });
    const r = Rules.decide(samples, local(c.windowStart), local(c.windowEnd),
      thresholds, c.dataOk);
    const where = `decide [${c.label}]`;
    check(`${where} trigger`, c.trigger, r.trigger);
    check(`${where} severity`, c.severity, r.severity);
    check(`${where} extraMinutes`, c.extraMinutes, r.extraMinutes);
    checkNear(`${where} totalSnowCm`, c.totalSnowCm, r.totalSnowCm);
    checkNear(`${where} depthChangeCm`, c.depthChangeCm, r.depthChangeCm);
    check(`${where} iceSeen`, c.iceSeen, r.iceSeen);
    check(`${where} hoursConsidered`, c.hoursConsidered, r.hoursConsidered);
  }
}

function alarms() {
  for (const c of vectors.alarms) {
    const alarm = Rules.makeAlarm({
      hour: c.hour, minute: c.minute, days: c.days, dates: c.dates,
      enabled: c.enabled, snowAware: c.snowAware,
      earlyOffsetMinutes: c.earlyOffset, snoozeMinutes: c.snooze
    });
    const now = local(c.now);
    const where = `alarm [${c.label}]`;
    check(`${where} next`, c.next, stamp(Rules.alarmNextOccurrence(alarm, now)));
    check(`${where} earliest`, c.earliest,
      stamp(Rules.alarmEarliestPossible(alarm, now)));
    check(`${where} scheduleText`, c.scheduleText, Rules.alarmScheduleText(alarm));
    check(`${where} timeText`, c.timeText,
      Rules.alarmTimeText(alarm) + ' ' + Rules.alarmMeridiem(alarm));
    check(`${where} snooze`, c.snooze, alarm.snoozeMinutes);
  }
}

function engines() {
  for (const c of vectors.engines) {
    const settings = {
      snowThresholdInches: c.snowThresholdInches,
      iceTriggersAlone: true,
      scaleWithSeverity: c.scaleWithSeverity,
      wakeEarlyOnDataFailure: false,
      windowStartHour: c.windowStartHour,
      checkLeadMinutes: c.checkLeadMinutes,
      recheckEveryMinutes: 20,
      missedAlarmGraceMinutes: c.graceMinutes
    };
    const list = c.alarms.map((a) => Rules.makeAlarm({
      id: a.id, label: a.label, hour: a.hour, minute: a.minute,
      days: a.days, snowAware: a.snowAware, earlyOffsetMinutes: a.earlyOffset
    }));
    const engine = new Rules.Engine(settings, list);
    const now = local(c.now);
    const window = engine.forecastWindow(now);

    const where = `engine [${c.label}]`;
    check(`${where} windowStart`, c.windowStart, window ? stamp(window[0]) : null);
    check(`${where} windowEnd`, c.windowEnd, window ? stamp(window[1]) : null);

    if (c.decisionSeverity !== null && window) {
      engine.noteDecision({
        trigger: c.decisionTrigger, severity: c.decisionSeverity,
        extraMinutes: c.decisionExtra, reasons: ['vector'],
        dataOk: true, headline: 'vector'
      }, window);
    }

    const targets = engine.targets(now);
    check(`${where} target count`, c.targets.length, targets.length);
    c.targets.forEach((expected, index) => {
      const actual = targets[index];
      check(`${where} target[${index}] id`, expected.id,
        actual ? actual.alarm.id : null);
      check(`${where} target[${index}] normalAt`, expected.normalAt,
        actual ? stamp(actual.normalAt) : null);
      check(`${where} target[${index}] targetAt`, expected.targetAt,
        actual ? stamp(actual.targetAt) : null);
      check(`${where} target[${index}] early`, expected.early,
        actual ? actual.early : null);
    });
    check(`${where} statusLine`, c.statusLine, engine.statusLine(now));
  }
}

function durations() {
  for (const c of vectors.durations) {
    check(`formatDuration(${c.seconds}, tenths=${c.tenths})`, c.text,
      Rules.formatDuration(c.seconds, c.tenths));
  }
}

function countdown() {
  let now = 0;
  const timer = new Rules.Countdown(60, () => now);
  for (const step of vectors.countdown) {
    if (step.action === 'advance') now += step.amount;
    else if (step.action === 'start') timer.start();
    else if (step.action === 'pause') timer.pause();
    else if (step.action === 'resume') timer.resume();
    else if (step.action === 'add') timer.add(step.amount);
    const fired = timer.tick();
    const where = `countdown after ${step.action}(${step.amount})`;
    checkNear(`${where} remaining`, step.remaining, timer.remaining(), 1e-6);
    check(`${where} state`, step.state, timer.state);
    check(`${where} fired`, step.fired, fired);
    checkNear(`${where} progress`, step.progress, timer.progress(), 1e-6);
  }
}

function stopwatch() {
  let now = 0;
  const watch = new Rules.Stopwatch(() => now);
  watch.start();
  const lapCases = vectors.stopwatch.slice(0, -1);
  for (const c of lapCases) {
    now += c.advance;
    const length = watch.lap();
    checkNear(`stopwatch lap after ${c.advance}s`, c.a, length, 1e-6);
    checkNear(`stopwatch elapsed after ${c.advance}s`, c.b, watch.elapsed(), 1e-6);
  }
  const summary = vectors.stopwatch[vectors.stopwatch.length - 1];
  const [best, worst] = watch.bestAndWorst();
  check('stopwatch fastest lap', summary.a, best);
  check('stopwatch slowest lap', summary.b, worst);
}

function ringing() {
  for (const c of vectors.ringing) {
    const settings = {
      snowThresholdInches: c.snowThresholdInches,
      iceTriggersAlone: true,
      scaleWithSeverity: c.scaleWithSeverity,
      wakeEarlyOnDataFailure: false,
      windowStartHour: c.windowStartHour,
      checkLeadMinutes: c.checkLeadMinutes,
      recheckEveryMinutes: 20,
      missedAlarmGraceMinutes: c.graceMinutes
    };
    const list = c.alarms.map((a) => Rules.makeAlarm({
      id: a.id, label: a.label, hour: a.hour, minute: a.minute,
      days: a.days, dates: a.dates, enabled: a.enabled,
      snowAware: a.snowAware, earlyOffsetMinutes: a.earlyOffset
    }));
    const engine = new Rules.Engine(settings, list);

    if (c.decisionSeverity !== null && c.decisionNotedAt !== null) {
      const at = local(c.decisionNotedAt);
      const window = engine.forecastWindow(at);
      if (window) {
        engine.noteDecision({
          trigger: c.decisionTrigger, severity: c.decisionSeverity,
          extraMinutes: c.decisionExtra, reasons: ['vector'],
          dataOk: true, headline: 'vector'
        }, window);
      }
    }

    for (const step of c.steps) {
      const ids = engine.due(local(step.now)).map((t) => t.alarm.id);
      check(`ringing [${c.label}] @ ${step.now}`,
        step.dueIds.join(','), ids.join(','));
    }
  }
}

function tones() {
  for (const c of vectors.tones) {
    const t = Rules.tones.ALL[c.key];
    const where = `tone [${c.key}]`;
    if (!t) { check(`${where} exists`, true, false); continue; }
    check(`${where} label`, c.label, t.label);
    check(`${where} note`, c.note, t.note);
    check(`${where} step count`, c.steps, t.pattern.length);
    checkNear(`${where} cycleSeconds`, c.cycleSeconds,
      Rules.tones.cycleSeconds(c.key), 1e-6);
    c.pattern.forEach(([hz, seconds], index) => {
      const step = t.pattern[index] || [-1, -1];
      checkNear(`${where} step[${index}] hz`, hz, step[0], 1e-6);
      checkNear(`${where} step[${index}] seconds`, seconds, step[1], 1e-6);
    });
  }
  check('every tone in the vectors is in the order list',
    vectors.tones.length, Rules.tones.ORDER.length);
  check('the default tone is one of them', true,
    Object.prototype.hasOwnProperty.call(Rules.tones.ALL, Rules.tones.DEFAULT_KEY));
}

function payloads() {
  for (const c of vectors.payloads) {
    const samples = Rules.weather.samplesFrom(c.json);
    const where = `payload [${c.label}]`;
    check(`${where} sample count`, c.samples.length, samples.length);
    c.samples.forEach((expected, index) => {
      const actual = samples[index];
      check(`${where} [${index}] time`, expected.time, stamp(actual && actual.time));
      for (const [field, key] of [['tempC', 'temperatureC'],
                                  ['precipMm', 'precipitationMm'],
                                  ['snowCm', 'snowfallCm'],
                                  ['depthCm', 'snowDepthCm']]) {
        const want = expected[field];
        const got = actual ? actual[key] : null;
        checks++;
        const agree = (want === null && (got === null || got === undefined)) ||
          (want !== null && got !== null && got !== undefined &&
           Math.abs(want - got) <= 1e-6);
        if (!agree) {
          failures.push(`${where} [${index}] ${field}` +
            `\n      expected: ${want}\n      actual:   ${got}`);
        }
      }
      check(`${where} [${index}] code`, expected.code,
        actual && actual.weatherCode !== undefined ? actual.weatherCode : null);
    });
  }
}

/* Not parity - things with no Python equivalent, or that the browser build
 * needs and the desktop does not. */
function browserOnly() {
  // fetchSpan must always reach the window, whatever the hour.
  const window = [new Date(2026, 11, 11, 20, 0), new Date(2026, 11, 12, 5, 40)];
  for (let hour = 0; hour < 24; hour++) {
    const at = new Date(2026, 11, 11, hour, 11);
    if (window[1] <= at) continue;
    const [, ahead] = Rules.fetchSpan(window, at);
    check(`fetchSpan reaches the window end at ${hour}:11`, true,
      new Date(at.getTime() + ahead * 3600000) >= window[1]);
  }
  const far = Rules.fetchSpan(
    [new Date(2026, 0, 1, 20, 0), new Date(2027, 0, 1, 5, 40)],
    new Date(2026, 5, 1, 12, 0));
  check('fetchSpan clamps past', 48, far[0]);
  check('fetchSpan clamps ahead', 48, far[1]);

  // Unit normalisation: the provider tells us what it used.
  checkNear('metres to cm', 600, Rules.weather.toCm(6, 'm'), 1e-9);
  checkNear('inches to cm', 2.54, Rules.weather.toCm(1, 'inch'), 1e-9);
  checkNear('fahrenheit to celsius', 0, Rules.weather.toCelsius(32, '°F'), 1e-9);
  checkNear('celsius stays', 5, Rules.weather.toCelsius(5, '°C'), 1e-9);
  checkNear('mph to kph', 1.609344, Rules.weather.toKph(1, 'mph'), 1e-4);

  // A short column must not shift the series out of step.
  const samples = Rules.weather.samplesFromPayload({
    hourly: {
      time: ['2026-12-10T00:00', '2026-12-10T01:00', '2026-12-10T02:00'],
      temperature_2m: [-4, -5],
      snowfall: [1]
    },
    hourly_units: { snowfall: 'cm', temperature_2m: '°C' }
  });
  check('payload length', 3, samples.length);
  check('third hour temp is null', null, samples[2].temperatureC);
  checkNear('first hour snow', 1, samples[0].snowfallCm, 1e-9);
  check('timestamps are local, not UTC', 0, samples[0].time.getHours());

  // Snooze and tidy, which the UI leans on.
  check('snooze choices', '1,5,10,30', Rules.SNOOZE_CHOICES.join(','));
  check('snooze snaps 9', 10, Rules.nearestSnooze(9));
  check('snooze snaps 7', 5, Rules.nearestSnooze(7));
  check('snooze rubbish falls back', 5, Rules.nearestSnooze('soon'));

  // A dated alarm whose last date has gone by must not become a daily one.
  const spent = Rules.makeAlarm({
    hour: 4, minute: 0, days: [], dates: ['2026-12-01']
  });
  Rules.tidyAlarms([spent], new Date(2026, 11, 10, 3, 0));
  check('spent dated alarm switches itself off', false, spent.enabled);
  check('and never rings again', null,
    Rules.alarmNextOccurrence(spent, new Date(2026, 11, 10, 3, 0)));

  // Weather code tables.
  check('snow code maps to snow art', 'snow', Rules.weather.artFor(75));
  check('freezing rain maps to ice', 'ice', Rules.weather.artFor(67));
  check('unknown code still draws something', 'cloudy', Rules.weather.artFor(4242));
  check('no code at all', 'unknown', Rules.weather.artFor(null));
  check('code description', 'Heavy snow', Rules.weather.describeCode(75));

  // The fade climbs in equal steps by ear, and starts at the floor.
  checkNear('fade starts at the floor', Rules.tones.FADE_FLOOR,
    Rules.tones.fadeVolume(1, 0), 1e-9);
  checkNear('fade ends at full', 1, Rules.tones.fadeVolume(1, 1), 1e-9);
  check('fade is clamped below', true, Rules.tones.fadeVolume(1, -5) > 0);
  check('fade is clamped above', 1, Rules.tones.fadeVolume(1, 9));
  const halfway = Rules.tones.fadeVolume(1, 0.5);
  check('halfway is louder than the floor', true, halfway > Rules.tones.FADE_FLOOR);
  check('halfway is quieter than full', true, halfway < 1);
  check('fade choices', '0,15,30,60', Rules.tones.FADE_CHOICES.join(','));

  // Decoding rubbish must not look like a clear night.
  check('garbage decodes to nothing', 0, Rules.weather.samplesFrom('not json').length);
  check('empty decodes to nothing', 0, Rules.weather.samplesFrom('{}').length);
  check('no current block', false, Rules.weather.decodeCurrent('{}').ok);

  // Moon shape, which the badge draws.
  check('moon outline is null at new', null,
    Rules.moon.outline(0, 0, 10, 0, true));
  const quarter = Rules.moon.outline(0, 0, 10, 0.5, true);
  checkNear('quarter is a half disc', 0,
    Math.min(...quarter.map((p) => p[0])), 0.01);
  const waning = Rules.moon.outline(0, 0, 10, 0.25, false);
  check('waning is lit on the left', true,
    Math.min(...waning.map((p) => p[0])) < -9);
}

// -- runner -------------------------------------------------------------------

const groups = [
  ['moon', moon], ['decisions', decisions], ['alarms', alarms],
  ['engine', engines], ['durations', durations], ['countdown', countdown],
  ['stopwatch', stopwatch], ['ringing', ringing], ['tones', tones],
  ['payloads', payloads],
  ['browser-only', browserOnly]
];

console.log('Weather Or Not - JavaScript conformance against the Python reference');
console.log('-'.repeat(68));
for (const [name, run] of groups) {
  const before = failures.length;
  const checksBefore = checks;
  run();
  const failed = failures.length - before;
  console.log(`  ${name.padEnd(13)}${String(checks - checksBefore).padStart(4)}` +
    ` checks  ${failed === 0 ? 'ok' : 'FAIL'}`);
}
console.log('-'.repeat(68));

if (!failures.length) {
  console.log(`${checks} checks passed - the browser build agrees with the Python.`);
  process.exit(0);
}
console.log(`${failures.length} of ${checks} checks FAILED:\n`);
failures.slice(0, 30).forEach((f) => console.log(`  - ${f}\n`));
if (failures.length > 30) console.log(`  ... and ${failures.length - 30} more`);
process.exit(1);

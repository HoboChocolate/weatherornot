/*
 * Weather Or Not - the rules, in the browser.
 *
 * A port of desktop/core, which is the reference implementation. No DOM,
 * no network, no storage in here: samples in, a decision out. That is what
 * lets tools/parity_js.mjs hold this file to exactly the same answers as
 * the Python and the Kotlin.
 *
 * See RULES.md at the repo root for the plain-English version of the snow
 * rules, and android/README.md for how the conformance suite works.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.Rules = factory();
  }
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var CM_PER_INCH = 2.54;

  /* ===================================================================
   * Moon  (core/moon.py)
   *
   * The Meeus low-precision series rather than days-since-a-new-moon: a
   * mean-lunation model drifts far enough to name the wrong phase, and
   * calling a last quarter a waning gibbous is worse than showing nothing.
   * =================================================================== */

  var SYNODIC_MONTH = 29.530588853;
  var MOON_NAMES = {
    NEW: 'New moon',
    WAXING_CRESCENT: 'Waxing crescent',
    FIRST_QUARTER: 'First quarter',
    WAXING_GIBBOUS: 'Waxing gibbous',
    FULL: 'Full moon',
    WANING_GIBBOUS: 'Waning gibbous',
    LAST_QUARTER: 'Last quarter',
    WANING_CRESCENT: 'Waning crescent'
  };
  var NEW_EDGE = 0.02, FULL_EDGE = 0.98, QUARTER_EDGE = 0.03;

  function wrap360(value) { return ((value % 360) + 360) % 360; }
  function radians(deg) { return deg * Math.PI / 180; }

  function julianDay(when) {
    var year = when.getUTCFullYear();
    var month = when.getUTCMonth() + 1;
    var day = when.getUTCDate() +
      (when.getUTCHours() + when.getUTCMinutes() / 60 +
        (when.getUTCSeconds() + when.getUTCMilliseconds() / 1000) / 3600) / 24;
    if (month <= 2) { year -= 1; month += 12; }
    var century = Math.floor(year / 100);
    var gregorian = 2 - century + Math.floor(century / 4);
    return Math.trunc(365.25 * (year + 4716)) +
      Math.trunc(30.6001 * (month + 1)) + day + gregorian - 1524.5;
  }

  function moonElements(when) {
    var t = (julianDay(when) - 2451545.0) / 36525.0;
    return {
      elongation: wrap360(297.8501921 + 445267.1114034 * t - 0.0018819 * t * t +
        Math.pow(t, 3) / 545868.0 - Math.pow(t, 4) / 113065000.0),
      sunAnomaly: wrap360(357.5291092 + 35999.0502909 * t - 0.0001536 * t * t +
        Math.pow(t, 3) / 24490000.0),
      moonAnomaly: wrap360(134.9633964 + 477198.8675055 * t + 0.0087414 * t * t +
        Math.pow(t, 3) / 69699.0 - Math.pow(t, 4) / 14712000.0)
    };
  }

  function moonPhaseAngle(when) {
    var e = moonElements(when);
    var d = radians(e.elongation), m = radians(e.sunAnomaly),
      mp = radians(e.moonAnomaly);
    return wrap360(180.0 - e.elongation
      - 6.289 * Math.sin(mp)
      + 2.100 * Math.sin(m)
      - 1.274 * Math.sin(2 * d - mp)
      - 0.658 * Math.sin(2 * d)
      - 0.214 * Math.sin(2 * mp)
      - 0.110 * Math.sin(d));
  }

  function moonIllumination(when) {
    return (1.0 + Math.cos(radians(moonPhaseAngle(when)))) / 2.0;
  }

  function moonIsWaxing(when) { return moonElements(when).elongation < 180.0; }

  function moonPhase(when) { return moonElements(when).elongation / 360.0; }

  function moonAgeDays(when) { return moonPhase(when) * SYNODIC_MONTH; }

  function moonName(when) {
    var lit = moonIllumination(when), waxing = moonIsWaxing(when);
    if (lit <= NEW_EDGE) return MOON_NAMES.NEW;
    if (lit >= FULL_EDGE) return MOON_NAMES.FULL;
    if (Math.abs(lit - 0.5) <= QUARTER_EDGE) {
      return waxing ? MOON_NAMES.FIRST_QUARTER : MOON_NAMES.LAST_QUARTER;
    }
    if (lit < 0.5) {
      return waxing ? MOON_NAMES.WAXING_CRESCENT : MOON_NAMES.WANING_CRESCENT;
    }
    return waxing ? MOON_NAMES.WAXING_GIBBOUS : MOON_NAMES.WANING_GIBBOUS;
  }

  /* Points tracing the lit part of the disc, for an SVG path or a canvas.
   * The lit region is bounded by a semicircular limb on one side and the
   * terminator on the other; the terminator is half an ellipse that
   * narrows to nothing at the quarters and crosses to the far side once
   * more than half the disc is lit. */
  function moonOutline(cx, cy, radius, lit, waxing, steps) {
    steps = steps || 24;
    var amount = Math.min(1, Math.max(0, lit));
    if (amount < 0.02) return null;
    var side = waxing ? 1 : -1;
    var waist = radius * Math.abs(1 - 2 * amount);
    var direction = amount < 0.5 ? 1 : -1;
    var points = [], i, angle;
    for (i = 0; i <= steps; i++) {
      angle = Math.PI * i / steps;
      points.push([cx + side * radius * Math.sin(angle),
        cy - radius * Math.cos(angle)]);
    }
    for (i = steps; i >= 0; i--) {
      angle = Math.PI * i / steps;
      points.push([cx + side * direction * waist * Math.sin(angle),
        cy - radius * Math.cos(angle)]);
    }
    return points;
  }

  /* ===================================================================
   * Decide  (core/decide.py)
   * =================================================================== */

  var SNOW_CODES = [71, 73, 75, 77, 85, 86];
  var ICE_CODES = [56, 57, 66, 67];
  var SEVERITY_ORDER = ['none', 'light', 'moderate', 'heavy'];

  function defaultThresholds(overrides) {
    var t = {
      snowCm: 1.0,
      iceTriggersAlone: true,
      glazePrecipMm: 0.2,
      glazeTempC: 0.5,
      depthIncreaseCm: 1.0,
      moderateMultiple: 2.0,
      heavyMultiple: 4.0,
      moderateBonusMinutes: 10,
      heavyBonusMinutes: 20,
      wakeEarlyOnDataFailure: false
    };
    if (overrides) {
      for (var key in overrides) {
        if (Object.prototype.hasOwnProperty.call(overrides, key)) {
          t[key] = overrides[key];
        }
      }
    }
    return t;
  }

  function worse(a, b) {
    return SEVERITY_ORDER.indexOf(a) >= SEVERITY_ORDER.indexOf(b) ? a : b;
  }

  function formatHour(when) {
    var hour = when.getHours() % 12;
    if (hour === 0) hour = 12;
    return hour + ' ' + (when.getHours() < 12 ? 'am' : 'pm');
  }

  function formatDepth(cm) {
    return cm.toFixed(1) + ' cm (' + (cm / CM_PER_INCH).toFixed(1) + '")';
  }

  function formatTemp(celsius) {
    return (celsius + 0).toFixed(1) + ' C (' +
      (celsius * 9 / 5 + 32).toFixed(0) + ' F)';
  }

  function decide(samples, windowStart, windowEnd, thresholds, dataOk) {
    var t = thresholds || defaultThresholds();
    if (dataOk === undefined) dataOk = true;

    if (!dataOk) {
      var trigger = !!t.wakeEarlyOnDataFailure;
      return {
        trigger: trigger,
        severity: trigger ? 'light' : 'none',
        reasons: ['Could not reach the weather service.'],
        extraMinutes: 0,
        totalSnowCm: 0, depthChangeCm: 0, iceSeen: false,
        hoursConsidered: 0, dataOk: false,
        headline: trigger
          ? 'No forecast available - waking you early to be safe.'
          : 'No forecast available - keeping your normal alarm.'
      };
    }

    var window = samples.filter(function (s) {
      return s.time >= windowStart && s.time <= windowEnd;
    });
    if (!window.length) {
      return {
        trigger: !!t.wakeEarlyOnDataFailure,
        severity: 'none',
        reasons: ['Forecast contained no hours inside the overnight window.'],
        extraMinutes: 0, totalSnowCm: 0, depthChangeCm: 0, iceSeen: false,
        hoursConsidered: 0, dataOk: false,
        headline:
          'No overnight hours in the forecast - keeping your normal alarm.'
      };
    }

    var reasons = [], severity = 'none';
    var totalSnow = window.reduce(function (sum, s) {
      return sum + (s.snowfallCm || 0);
    }, 0);

    var iceHours = window.filter(function (s) {
      return s.weatherCode !== null && s.weatherCode !== undefined &&
        ICE_CODES.indexOf(s.weatherCode) !== -1;
    });
    var snowCodedHours = window.filter(function (s) {
      return s.weatherCode !== null && s.weatherCode !== undefined &&
        SNOW_CODES.indexOf(s.weatherCode) !== -1;
    });
    var glazeHours = window.filter(function (s) {
      return (s.precipitationMm || 0) >= t.glazePrecipMm &&
        s.temperatureC !== null && s.temperatureC !== undefined &&
        s.temperatureC <= t.glazeTempC;
    });

    var depths = window.map(function (s) { return s.snowDepthCm; })
      .filter(function (v) { return v !== null && v !== undefined; });
    var depthChange = depths.length >= 2
      ? depths[depths.length - 1] - depths[0] : 0;

    /* Rule 1: new snow over the threshold */
    if (totalSnow >= t.snowCm) {
      reasons.push(formatDepth(totalSnow) + ' of new snow forecast overnight.');
      if (totalSnow >= t.snowCm * t.heavyMultiple) severity = worse(severity, 'heavy');
      else if (totalSnow >= t.snowCm * t.moderateMultiple) severity = worse(severity, 'moderate');
      else severity = worse(severity, 'light');
    }

    /* Rule 2: ice. Scraping, not sweeping - never merely light. */
    if (iceHours.length && t.iceTriggersAlone) {
      reasons.push('Freezing rain or drizzle expected around ' +
        formatHour(iceHours[0].time) + '.');
      severity = worse(severity, 'moderate');
      if (totalSnow >= t.snowCm * t.moderateMultiple) severity = worse(severity, 'heavy');
    }

    /* Rule 3: snow falling, not much of it */
    if (snowCodedHours.length && totalSnow < t.snowCm) {
      if (totalSnow >= t.snowCm * 0.5) {
        reasons.push('Snow falling overnight, ' + formatDepth(totalSnow) +
          ' - enough to need brushing off.');
        severity = worse(severity, 'light');
      }
    }

    /* Rule 4: glaze - precip at or below freezing, whatever it is labelled */
    if (glazeHours.length && !iceHours.length && totalSnow < t.snowCm) {
      var coldest = Math.min.apply(null, glazeHours.map(function (h) {
        return h.temperatureC;
      }));
      reasons.push('Precipitation at ' + formatTemp(coldest) +
        ' or colder - icy glaze likely.');
      severity = worse(severity, 'light');
    }

    /* Rule 5: standing snow got deeper */
    if (depthChange >= t.depthIncreaseCm && totalSnow < t.snowCm) {
      reasons.push('Snow on the ground deepened by ' + formatDepth(depthChange) + '.');
      severity = worse(severity, 'light');
    }

    var trigger = severity !== 'none';
    var extra = severity === 'moderate' ? t.moderateBonusMinutes
      : severity === 'heavy' ? t.heavyBonusMinutes : 0;

    var headline = trigger ? ({
      light: 'Light winter weather overnight - getting you up early.',
      moderate: 'Snow and ice overnight - up early, with extra time.',
      heavy: 'Heavy snow overnight - up early, with plenty of extra time.'
    })[severity] : 'Clear overnight - sleeping in until your normal alarm.';

    return {
      trigger: trigger,
      severity: severity,
      reasons: reasons,
      extraMinutes: extra,
      totalSnowCm: totalSnow,
      depthChangeCm: depthChange,
      iceSeen: iceHours.length > 0,
      hoursConsidered: window.length,
      dataOk: true,
      headline: headline
    };
  }

  /* ===================================================================
   * Alarms  (core/alarms.py)
   * =================================================================== */

  var DAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  var WEEKDAYS = [0, 1, 2, 3, 4];
  var WEEKEND = [5, 6];
  var SNOOZE_CHOICES = [1, 5, 10, 30];
  var DEFAULT_SNOOZE = 5;
  var DEFAULT_SOUND = 'chime';

  function nearestSnooze(minutes) {
    var wanted = Number(minutes);
    if (!isFinite(wanted)) return DEFAULT_SNOOZE;
    var best = SNOOZE_CHOICES[0];
    for (var i = 0; i < SNOOZE_CHOICES.length; i++) {
      var c = SNOOZE_CHOICES[i];
      var dc = Math.abs(c - wanted), db = Math.abs(best - wanted);
      if (dc < db || (dc === db && c < best)) best = c;
    }
    return best;
  }

  function newId() {
    return 'a' + Math.random().toString(36).slice(2, 10) +
      Date.now().toString(36).slice(-4);
  }

  /* java/python weekday: Monday is 0. JS getDay(): Sunday is 0. */
  function weekdayOf(date) { return (date.getDay() + 6) % 7; }

  function isoDate(date) {
    return date.getFullYear() + '-' +
      String(date.getMonth() + 1).padStart(2, '0') + '-' +
      String(date.getDate()).padStart(2, '0');
  }

  function parseIsoDate(iso) {
    if (typeof iso !== 'string') return null;
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso.trim());
    if (!m) return null;
    var year = +m[1], month = +m[2], day = +m[3];
    var d = new Date(year, month - 1, day);
    if (d.getFullYear() !== year || d.getMonth() !== month - 1 ||
      d.getDate() !== day) return null;
    return d;
  }

  function prettyDate(iso) {
    var d = parseIsoDate(iso);
    if (!d) return iso;
    var months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
      'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    return months[d.getMonth()] + ' ' + d.getDate();
  }

  function makeAlarm(spec) {
    spec = spec || {};
    var a = {
      id: spec.id || newId(),
      label: spec.label === undefined ? 'Alarm' : String(spec.label),
      hour: Math.min(23, Math.max(0, Math.trunc(spec.hour === undefined ? 6 : spec.hour))),
      minute: Math.min(59, Math.max(0, Math.trunc(spec.minute === undefined ? 30 : spec.minute))),
      days: (spec.days === undefined ? WEEKDAYS.slice() : spec.days)
        .map(Number).filter(function (d) { return d >= 0 && d <= 6; })
        .filter(function (d, i, arr) { return arr.indexOf(d) === i; })
        .sort(function (x, y) { return x - y; }),
      dates: (spec.dates || []).filter(function (d) { return parseIsoDate(d); })
        .filter(function (d, i, arr) { return arr.indexOf(d) === i; }).sort(),
      enabled: spec.enabled === undefined ? true : !!spec.enabled,
      snowAware: spec.snowAware === undefined ? true : !!spec.snowAware,
      earlyOffsetMinutes: Math.max(0, Math.trunc(
        spec.earlyOffsetMinutes === undefined ? 30 : spec.earlyOffsetMinutes)),
      snoozeMinutes: nearestSnooze(
        spec.snoozeMinutes === undefined ? DEFAULT_SNOOZE : spec.snoozeMinutes),
      sound: spec.sound || DEFAULT_SOUND
    };
    return a;
  }

  function alarmIsOneShot(a) { return !a.days.length && !a.dates.length; }

  function alarmTimeText(a, twentyFourHour) {
    if (twentyFourHour) {
      return String(a.hour).padStart(2, '0') + ':' +
        String(a.minute).padStart(2, '0');
    }
    var h = a.hour % 12; if (h === 0) h = 12;
    return h + ':' + String(a.minute).padStart(2, '0');
  }

  function alarmMeridiem(a) { return a.hour < 12 ? 'AM' : 'PM'; }

  function alarmScheduleText(a) {
    var parts = [];
    if (a.days.length) {
      var key = a.days.join(',');
      if (key === '0,1,2,3,4,5,6') parts.push('Every day');
      else if (key === '0,1,2,3,4') parts.push('Mon-Fri');
      else if (key === '5,6') parts.push('Weekends');
      else parts.push(a.days.map(function (d) { return DAY_NAMES[d]; }).join(' '));
    }
    if (a.dates.length) {
      var shown = a.dates.slice(0, 2).map(prettyDate);
      if (a.dates.length > 2) shown.push('+' + (a.dates.length - 2));
      parts.push(shown.join(', '));
    }
    if (!parts.length) parts.push('Once');
    return parts.join('  -  ');
  }

  function alarmNextOccurrence(a, now) {
    if (!a.enabled) return null;
    var candidates = [];
    var at = function (date) {
      return new Date(date.getFullYear(), date.getMonth(), date.getDate(),
        a.hour, a.minute, 0, 0);
    };

    if (a.days.length) {
      for (var ahead = 0; ahead <= 8; ahead++) {
        var day = new Date(now.getFullYear(), now.getMonth(),
          now.getDate() + ahead);
        if (a.days.indexOf(weekdayOf(day)) !== -1) {
          var when = at(day);
          if (when > now) { candidates.push(when); break; }
        }
      }
    }

    a.dates.forEach(function (iso) {
      var parsed = parseIsoDate(iso);
      if (!parsed) return;
      var when = at(parsed);
      if (when > now) candidates.push(when);
    });

    if (alarmIsOneShot(a)) {
      var when2 = at(now);
      if (when2 <= now) when2 = new Date(when2.getTime() + 86400000);
      candidates.push(when2);
    }

    if (!candidates.length) return null;
    return new Date(Math.min.apply(null, candidates.map(function (d) {
      return d.getTime();
    })));
  }

  function alarmEarliestPossible(a, now) {
    var when = alarmNextOccurrence(a, now);
    if (!when) return null;
    if (!a.snowAware) return when;
    return new Date(when.getTime() - a.earlyOffsetMinutes * 60000);
  }

  function retirePastDates(a, now) {
    var today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    var keep = a.dates.filter(function (iso) {
      var parsed = parseIsoDate(iso);
      return !parsed || parsed >= today;
    });
    var changed = keep.length !== a.dates.length;
    a.dates = keep;
    return changed;
  }

  /* Retire spent dates, and switch off alarms that have nothing left.
   * Order matters: clearing the last date off a dated alarm would leave it
   * with no repeats and no dates, which counts as a one-shot - so it would
   * quietly start ringing every morning at a time nobody asked for. */
  function tidyAlarms(alarms, now) {
    var changed = false;
    alarms.forEach(function (a) {
      var hadDates = a.dates.length > 0;
      if (retirePastDates(a, now)) changed = true;
      if (!a.enabled) return;
      var spentDated = hadDates && !a.dates.length && !a.days.length;
      if (spentDated || alarmNextOccurrence(a, now) === null) {
        a.enabled = false;
        changed = true;
      }
    });
    return changed;
  }

  function sortAlarms(alarms) {
    return alarms.slice().sort(function (x, y) {
      return (x.hour - y.hour) || (x.minute - y.minute) ||
        String(x.label).localeCompare(String(y.label));
    });
  }

  /* ===================================================================
   * Engine  (core/engine.py)
   * =================================================================== */

  function thresholdsFrom(settings) {
    return defaultThresholds({
      snowCm: Math.max(0.05, settings.snowThresholdInches * CM_PER_INCH),
      iceTriggersAlone: settings.iceTriggersAlone,
      wakeEarlyOnDataFailure: settings.wakeEarlyOnDataFailure,
      moderateBonusMinutes: settings.scaleWithSeverity ? 10 : 0,
      heavyBonusMinutes: settings.scaleWithSeverity ? 20 : 0
    });
  }

  function minutes(n) { return n * 60000; }

  function Engine(settings, alarms) {
    this.settings = settings;
    this.alarms = alarms;
    this.decision = null;
    this.decisionWindow = null;
    this.lastCheckAt = null;
    this.checking = false;
    this._fired = {};
    this._snoozes = {};
  }

  Engine.prototype.invalidate = function () {
    this.decision = null;
    this.decisionWindow = null;
    this.lastCheckAt = null;
  };

  Engine.prototype.maxBonus = function () {
    return this.settings.scaleWithSeverity ? 20 : 0;
  };

  Engine.prototype.enabledAlarms = function () {
    return this.alarms.filter(function (a) { return a.enabled; });
  };

  Engine.prototype.snowAwareAlarms = function () {
    return this.enabledAlarms().filter(function (a) { return a.snowAware; });
  };

  Engine.prototype._decisionApplies = function (normalAt) {
    if (!this.decision || !this.decisionWindow) return false;
    var gap = normalAt.getTime() - this.decisionWindow[1].getTime();
    return gap >= 0 && gap <= minutes(18 * 60);
  };

  Engine.prototype.targetFor = function (alarm, now) {
    var normalAt = alarmNextOccurrence(alarm, now);
    if (!normalAt) return null;
    var targetAt = normalAt, early = false, extra = 0;
    if (alarm.snowAware && this._decisionApplies(normalAt) &&
      this.decision && this.decision.trigger) {
      extra = this.decision.extraMinutes;
      targetAt = new Date(normalAt.getTime() -
        minutes(alarm.earlyOffsetMinutes + extra));
      early = true;
    }
    return {
      alarm: alarm, normalAt: normalAt, targetAt: targetAt,
      early: early, extraMinutes: extra,
      minutesEarlier: Math.round(
        (normalAt.getTime() - targetAt.getTime()) / 60000)
    };
  };

  Engine.prototype.targets = function (now) {
    var self = this;
    return this.enabledAlarms()
      .map(function (a) { return self.targetFor(a, now); })
      .filter(Boolean)
      .sort(function (x, y) { return x.targetAt - y.targetAt; });
  };

  Engine.prototype.soonest = function (now) {
    return this.targets(now)[0] || null;
  };

  /* (start, end) of the overnight stretch we judge, or null. */
  Engine.prototype.forecastWindow = function (now) {
    var earliest = null, bonus = this.maxBonus();
    this.snowAwareAlarms().forEach(function (a) {
      var when = alarmNextOccurrence(a, now);
      if (!when) return;
      var candidate = new Date(when.getTime() -
        minutes(a.earlyOffsetMinutes + bonus));
      if (!earliest || candidate < earliest) earliest = candidate;
    });
    if (!earliest) return null;
    var hour = Math.min(23, Math.max(0, this.settings.windowStartHour));
    var start = new Date(earliest.getFullYear(), earliest.getMonth(),
      earliest.getDate() - 1, hour, 0, 0, 0);
    /* An alarm later the same day would otherwise get a window starting
     * thirty-odd hours back. */
    if (earliest.getTime() - start.getTime() > minutes(26 * 60)) {
      start = new Date(earliest.getTime() - minutes(14 * 60));
    }
    return [start, earliest];
  };

  Engine.prototype.firstCheckAt = function (now) {
    var window = this.forecastWindow(now);
    if (!window) return null;
    return new Date(window[1].getTime() -
      minutes(Math.max(5, this.settings.checkLeadMinutes)));
  };

  Engine.prototype.shouldCheck = function (now) {
    if (this.checking) return false;
    var window = this.forecastWindow(now), first = this.firstCheckAt(now);
    if (!window || !first) return false;
    if (now < first || now >= window[1]) return false;
    if (!this.decisionWindow ||
      this.decisionWindow[0].getTime() !== window[0].getTime() ||
      this.decisionWindow[1].getTime() !== window[1].getTime()) return true;
    if (!this.lastCheckAt) return true;
    return now.getTime() - this.lastCheckAt.getTime() >=
      minutes(Math.max(5, this.settings.recheckEveryMinutes));
  };

  Engine.prototype.noteCheckStarted = function (now) {
    this.checking = true;
    this.lastCheckAt = now;
  };

  Engine.prototype.noteDecision = function (decision, window) {
    this.checking = false;
    this.decision = decision;
    this.decisionWindow = window;
  };

  /* Note the look-back. alarmNextOccurrence only ever returns a moment
   * strictly in the future, so a target even a fraction of a second old is
   * invisible to it. Asking for targets as of now - grace is what lets this
   * see an alarm whose time has just arrived, or arrived while the tab was
   * throttled in the background.
   *
   * Without that, the only alarms that ever rang were snow-aware ones on a
   * snow morning - those have a targetAt pushed earlier than the next
   * occurrence, so they sat in a real window. A plain alarm's targetAt IS
   * its next occurrence, which is always in the future, so it was never due
   * at any moment whatsoever. */
  Engine.prototype.due = function (now) {
    var grace = minutes(Math.max(1, this.settings.missedAlarmGraceMinutes));
    var fired = this._fired;
    // One second past the grace, because the next occurrence must be
    // strictly after the moment it is given: looking back exactly grace
    // would make the inclusive upper bound below unreachable.
    var lookBack = new Date(now.getTime() - grace - 1000);
    return this.targets(lookBack).filter(function (t) {
      if (fired[t.alarm.id] &&
        fired[t.alarm.id] === t.targetAt.getTime()) return false;
      return now >= t.targetAt && now.getTime() <= t.targetAt.getTime() + grace;
    });
  };

  Engine.prototype.snoozedDue = function (now) {
    var out = [], s = this._snoozes;
    for (var id in s) {
      if (Object.prototype.hasOwnProperty.call(s, id) && now >= s[id]) out.push(id);
    }
    return out.sort();
  };

  Engine.prototype.markFired = function (target) {
    this._fired[target.alarm.id] = target.targetAt.getTime();
    delete this._snoozes[target.alarm.id];
  };

  Engine.prototype.snooze = function (alarmId, mins, now) {
    var when = new Date(now.getTime() + minutes(Math.max(1, mins)));
    this._snoozes[alarmId] = when;
    return when;
  };

  Engine.prototype.clearSnooze = function (alarmId) {
    delete this._snoozes[alarmId];
  };

  Engine.prototype.snoozeUntil = function (alarmId) {
    return this._snoozes[alarmId] || null;
  };

  Engine.prototype.forgetOldFirings = function (now) {
    var cutoff = now.getTime() - 2 * 86400000, fired = this._fired;
    for (var id in fired) {
      if (Object.prototype.hasOwnProperty.call(fired, id) &&
        fired[id] < cutoff) delete fired[id];
    }
  };

  Engine.prototype.statusLine = function (now) {
    if (!this.enabledAlarms().length) return 'No alarms set';
    var snowTarget = null, all = this.targets(now);
    for (var i = 0; i < all.length; i++) {
      if (all[i].alarm.snowAware) { snowTarget = all[i]; break; }
    }
    if (!snowTarget) return 'Snow checks off for every alarm';

    if (this.decision && this._decisionApplies(snowTarget.normalAt)) {
      if (this.decision.trigger) {
        return 'Snow day - ' + snowTarget.alarm.label + ' rings ' +
          snowTarget.minutesEarlier + ' min early';
      }
      if (!this.decision.dataOk) return 'Forecast unavailable - normal alarm stands';
      return 'Clear overnight - normal alarm';
    }

    var first = this.firstCheckAt(now);
    if (first && now < first) return 'Forecast check at ' + clockText(first);
    return 'Checking the forecast';
  };

  /* How many hours of forecast to ask for, either side of now. A fixed
   * 18-back-18-forward is fine at 4am and wrong at 9am, when the window
   * for tomorrow's alarm ends past the end of the data. */
  function fetchSpan(window, now, minimum, maximum) {
    minimum = minimum === undefined ? 6 : minimum;
    maximum = maximum === undefined ? 48 : maximum;
    var past = Math.trunc((now - window[0]) / 3600000) + 2;
    var ahead = Math.trunc((window[1] - now) / 3600000) + 2;
    var clamp = function (v) { return Math.max(minimum, Math.min(maximum, v)); };
    return [clamp(past), clamp(ahead)];
  }

  function clockText(when) {
    var hour = when.getHours() % 12; if (hour === 0) hour = 12;
    return hour + ':' + String(when.getMinutes()).padStart(2, '0') + ' ' +
      (when.getHours() < 12 ? 'am' : 'pm');
  }

  /* ===================================================================
   * Timers  (core/timers.py)
   * =================================================================== */

  var IDLE = 'idle', RUNNING = 'running', PAUSED = 'paused', FINISHED = 'finished';

  var TIMER_PRESETS = [
    ['1 min', 60], ['3 min', 180], ['5 min', 300],
    ['10 min', 600], ['20 min', 1200], ['1 hour', 3600]
  ];

  function formatDuration(seconds, showTenths) {
    var value = Math.max(0, Number(seconds) || 0);
    var whole = Math.trunc(value);
    var hours = Math.trunc(whole / 3600);
    var mins = Math.trunc((whole % 3600) / 60);
    var secs = whole % 60;
    var pad = function (n) { return String(n).padStart(2, '0'); };
    if (showTenths) {
      var tenths = Math.trunc((value - whole) * 10);
      return hours > 0
        ? hours + ':' + pad(mins) + ':' + pad(secs) + '.' + tenths
        : mins + ':' + pad(secs) + '.' + tenths;
    }
    return hours > 0
      ? hours + ':' + pad(mins) + ':' + pad(secs)
      : mins + ':' + pad(secs);
  }

  function Countdown(duration, clock) {
    this.clock = clock || function () { return Date.now() / 1000; };
    this.duration = Math.max(0, duration === undefined ? 300 : duration);
    this.state = IDLE;
    this._startedAt = null;
    this._remainingWhenPaused = this.duration;
    this._alerted = false;
  }

  Countdown.prototype.setDuration = function (seconds) {
    this.duration = Math.max(0, seconds);
    if (this.state === IDLE || this.state === FINISHED) {
      this.state = IDLE;
      this._remainingWhenPaused = this.duration;
      this._alerted = false;
    }
  };

  Countdown.prototype.start = function () {
    if (this.duration <= 0 || this.state === RUNNING) return;
    if (this.state === IDLE || this.state === FINISHED) {
      this._remainingWhenPaused = this.duration;
      this._alerted = false;
    }
    this._startedAt = this.clock();
    this.state = RUNNING;
  };

  Countdown.prototype.pause = function () {
    if (this.state !== RUNNING) return;
    this._remainingWhenPaused = this.remaining();
    this._startedAt = null;
    this.state = PAUSED;
  };

  Countdown.prototype.resume = function () {
    if (this.state === PAUSED) { this._startedAt = this.clock(); this.state = RUNNING; }
  };

  Countdown.prototype.toggle = function () {
    if (this.state === RUNNING) this.pause();
    else if (this.state === PAUSED) this.resume();
    else this.start();
  };

  Countdown.prototype.reset = function () {
    this.state = IDLE;
    this._startedAt = null;
    this._remainingWhenPaused = this.duration;
    this._alerted = false;
  };

  /* '+1 min'. Running: extends. Already gone off: starts a fresh one of
   * that length, which is what you want when the eggs need another minute. */
  Countdown.prototype.add = function (seconds) {
    if (this.state === RUNNING) {
      this._remainingWhenPaused = this.remaining() + seconds;
      this._startedAt = this.clock();
      this._alerted = false;
    } else if (this.state === FINISHED) {
      this.duration = Math.max(0, seconds);
      this._remainingWhenPaused = this.duration;
      this._startedAt = this.clock();
      this._alerted = false;
      this.state = RUNNING;
    } else {
      this.setDuration(this.duration + seconds);
    }
  };

  Countdown.prototype.remaining = function () {
    if (this.state === RUNNING && this._startedAt !== null) {
      return Math.max(0, this._remainingWhenPaused - (this.clock() - this._startedAt));
    }
    if (this.state === FINISHED) return 0;
    return Math.max(0, this._remainingWhenPaused);
  };

  Countdown.prototype.progress = function () {
    if (this.duration <= 0) return 0;
    return Math.min(1, Math.max(0, 1 - this.remaining() / this.duration));
  };

  Countdown.prototype.tick = function () {
    if (this.state === RUNNING && this.remaining() <= 0) {
      this.state = FINISHED;
      this._remainingWhenPaused = 0;
      if (!this._alerted) { this._alerted = true; return true; }
    }
    return false;
  };

  Countdown.prototype.text = function () { return formatDuration(this.remaining()); };

  function Stopwatch(clock) {
    this.clock = clock || function () { return Date.now() / 1000; };
    this.state = IDLE;
    this._startedAt = null;
    this._accumulated = 0;
    this.laps = [];
  }
  Stopwatch.MAX_LAPS = 200;

  Stopwatch.prototype.start = function () {
    if (this.state === RUNNING) return;
    this._startedAt = this.clock();
    this.state = RUNNING;
  };

  Stopwatch.prototype.stop = function () {
    if (this.state !== RUNNING) return;
    this._accumulated = this.elapsed();
    this._startedAt = null;
    this.state = PAUSED;
  };

  Stopwatch.prototype.toggle = function () {
    if (this.state === RUNNING) this.stop(); else this.start();
  };

  Stopwatch.prototype.reset = function () {
    this.state = IDLE; this._startedAt = null;
    this._accumulated = 0; this.laps = [];
  };

  Stopwatch.prototype.lap = function () {
    if (this.state !== RUNNING) return null;
    if (this.laps.length >= Stopwatch.MAX_LAPS) return null;
    var total = this.elapsed();
    var previous = this.laps.reduce(function (a, b) { return a + b; }, 0);
    var thisLap = Math.max(0, total - previous);
    this.laps.push(thisLap);
    return thisLap;
  };

  Stopwatch.prototype.elapsed = function () {
    if (this.state === RUNNING && this._startedAt !== null) {
      return this._accumulated + (this.clock() - this._startedAt);
    }
    return this._accumulated;
  };

  Stopwatch.prototype.text = function () {
    return formatDuration(this.elapsed(), true);
  };

  Stopwatch.prototype.lapRows = function () {
    var rows = [], cumulative = 0;
    this.laps.forEach(function (length, index) {
      cumulative += length;
      rows.push({ number: index + 1, length: length, cumulative: cumulative });
    });
    return rows.reverse();
  };

  Stopwatch.prototype.bestAndWorst = function () {
    if (this.laps.length < 2) return [null, null];
    var fastest = 0, slowest = 0, laps = this.laps;
    laps.forEach(function (value, index) {
      if (value < laps[fastest]) fastest = index;
      if (value > laps[slowest]) slowest = index;
    });
    return [fastest + 1, slowest + 1];
  };

  /* ===================================================================
   * Weather plumbing  (core/weather.py)
   * =================================================================== */

  /* The same three entry points the Kotlin has, so all three builds are
   * handed identical bytes in the conformance suite. */
  function decodeHourly(text) {
    var root;
    try { root = JSON.parse(text); } catch (err) { return null; }
    return root && typeof root === 'object' ? root : null;
  }

  function samplesFrom(text) {
    var root = decodeHourly(text);
    return root ? samplesFromPayload(root) : [];
  }

  function decodeCurrent(text) {
    var root = decodeHourly(text);
    var current = root && root.current;
    if (!current) return { ok: false, error: 'No current conditions in the response' };
    var units = (root && root.current_units) || {};
    return {
      ok: true,
      temperatureC: toCelsius(current.temperature_2m, units.temperature_2m),
      feelsLikeC: toCelsius(current.apparent_temperature, units.apparent_temperature),
      windKph: toKph(current.wind_speed_10m, units.wind_speed_10m),
      precipitationMm: toMm(current.precipitation, units.precipitation),
      snowfallCm: toCm(current.snowfall, units.snowfall),
      weatherCode: current.weather_code === undefined ? null : current.weather_code,
      isDay: current.is_day === undefined ? true : current.is_day !== 0,
      observedAt: parseTimestamp(current.time)
    };
  }

  var WMO_TEXT = {
    0: 'Clear', 1: 'Mainly clear', 2: 'Partly cloudy', 3: 'Overcast',
    45: 'Fog', 48: 'Freezing fog',
    51: 'Light drizzle', 53: 'Drizzle', 55: 'Heavy drizzle',
    56: 'Freezing drizzle', 57: 'Freezing drizzle',
    61: 'Light rain', 63: 'Rain', 65: 'Heavy rain',
    66: 'Freezing rain', 67: 'Freezing rain',
    71: 'Light snow', 73: 'Snow', 75: 'Heavy snow', 77: 'Snow grains',
    80: 'Light showers', 81: 'Showers', 82: 'Heavy showers',
    85: 'Snow showers', 86: 'Heavy snow showers',
    95: 'Thunderstorm', 96: 'Thunderstorm with hail',
    99: 'Thunderstorm with hail'
  };

  var WMO_ART = {
    clear: [0, 1], partly: [2], cloudy: [3], fog: [45, 48],
    drizzle: [51, 53, 55], rain: [61, 63, 65, 80, 81, 82],
    ice: [56, 57, 66, 67], snow: [71, 73, 75, 77, 85, 86],
    thunder: [95, 96, 99]
  };

  var ART_BY_CODE = (function () {
    var map = {};
    Object.keys(WMO_ART).forEach(function (art) {
      WMO_ART[art].forEach(function (code) { map[code] = art; });
    });
    return map;
  })();

  function artFor(code) {
    if (code === null || code === undefined) return 'unknown';
    return ART_BY_CODE[code] || 'cloudy';
  }

  function describeCode(code) {
    if (code === null || code === undefined) return 'Unknown';
    return WMO_TEXT[code] || 'Unsettled';
  }

  /* The provider reports the units it used, so read them rather than
   * trusting a default that might quietly change. */
  function toCm(value, unit) {
    if (value === null || value === undefined) return null;
    switch (String(unit || '').trim().toLowerCase()) {
      case 'cm': case 'centimetre': case 'centimeter': return value;
      case 'm': case 'metre': case 'meter': return value * 100;
      case 'mm': case 'millimetre': case 'millimeter': return value / 10;
      case 'inch': case 'in': case 'inches': return value * CM_PER_INCH;
      case 'ft': case 'foot': case 'feet': return value * 12 * CM_PER_INCH;
      default: return value;
    }
  }

  function toMm(value, unit) {
    if (value === null || value === undefined) return null;
    switch (String(unit || '').trim().toLowerCase()) {
      case 'mm': case 'millimetre': case 'millimeter': return value;
      case 'cm': case 'centimetre': case 'centimeter': return value * 10;
      case 'inch': case 'in': case 'inches': return value * CM_PER_INCH * 10;
      default: return value;
    }
  }

  function toCelsius(value, unit) {
    if (value === null || value === undefined) return null;
    var u = String(unit || '').trim().toLowerCase();
    if (u.indexOf('f') !== -1 && u.indexOf('c') === -1) {
      return (value - 32) * 5 / 9;
    }
    return value;
  }

  function toKph(value, unit) {
    if (value === null || value === undefined) return null;
    switch (String(unit || '').trim().toLowerCase()) {
      case 'km/h': case 'kmh': case 'kph': return value;
      case 'm/s': case 'ms': return value * 3.6;
      case 'mph': return value / 0.621371;
      case 'kn': case 'kt': case 'knots': return value * 1.852;
      default: return value;
    }
  }

  /* '2026-12-10T03:00' arrives as provider-local wall time, which is what
   * the rules want: treat it as local, never as UTC. */
  function parseTimestamp(stamp) {
    if (typeof stamp !== 'string') return null;
    var m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(stamp.trim());
    if (!m) return null;
    return new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], 0, 0);
  }

  /* ===================================================================
   * Alarm tones  (core/alarmsound.py)
   *
   * Only what the tones *are* lives here; playing them is the app's job,
   * because every platform does that differently. These patterns were
   * written out by hand in app.js first and quietly drifted from the
   * Python's - different notes, different rhythm, same names. They are in
   * the conformance vectors now, so that cannot happen again.
   *
   * Each step is [hertz, seconds]; 0 Hz is silence.
   * =================================================================== */

  var TONES = {
    chime: {
      key: 'chime', label: 'Chime', note: 'Two tones, insistent',
      pattern: [[880.0, 0.18], [0.0, 0.07], [1174.7, 0.18], [0.0, 0.07],
                [880.0, 0.18], [0.0, 0.07], [1174.7, 0.18], [0.0, 0.85]]
    },
    beep: {
      key: 'beep', label: 'Beep', note: 'Classic digital clock',
      pattern: [[1046.5, 0.1], [0.0, 0.1], [1046.5, 0.1], [0.0, 0.1],
                [1046.5, 0.1], [0.0, 0.1], [1046.5, 0.1], [0.0, 0.1],
                [0.0, 0.7]]
    },
    bells: {
      key: 'bells', label: 'Bells', note: 'Falling three-note phrase',
      pattern: [[1318.5, 0.3], [0.0, 0.05], [1046.5, 0.3], [0.0, 0.05],
                [880.0, 0.45], [0.0, 0.9]]
    },
    pulse: {
      key: 'pulse', label: 'Pulse', note: 'Low and urgent',
      pattern: [[440.0, 0.14], [466.2, 0.14], [440.0, 0.14], [466.2, 0.14],
                [440.0, 0.14], [466.2, 0.14], [0.0, 0.6]]
    },
    sunrise: {
      key: 'sunrise', label: 'Sunrise', note: 'Gentle, climbing - best with a fade',
      pattern: [[523.3, 0.26], [659.3, 0.26], [784.0, 0.26], [1046.5, 0.4],
                [0.0, 1.3]]
    }
  };

  var TONE_ORDER = ['chime', 'beep', 'bells', 'pulse', 'sunrise'];
  var DEFAULT_TONE = 'chime';
  var FADE_CHOICES = [0, 15, 30, 60];
  var FADE_FLOOR = 0.05;

  function tone(key) { return TONES[key] || TONES[DEFAULT_TONE]; }

  function cycleSeconds(key) {
    return tone(key).pattern.reduce(function (total, step) {
      return total + step[1];
    }, 0);
  }

  /* Equal steps in decibels, which is what the ear hears as an even climb.
   * A linear ramp sounds like nothing at all and then a jump. */
  function fadeVolume(volume, progress, floor) {
    var base = Math.min(0.9, Math.max(0.005, floor === undefined ? FADE_FLOOR : floor));
    var at = Math.min(1, Math.max(0, progress));
    return volume * Math.pow(base, 1 - at);
  }

  function samplesFromPayload(payload) {
    var hourly = payload.hourly || {};
    var units = payload.hourly_units || {};
    var times = hourly.time || [];
    var pick = function (column, index) {
      var values = hourly[column];
      if (!values || index >= values.length) return null;
      var v = values[index];
      return v === undefined ? null : v;
    };
    var out = [];
    times.forEach(function (stamp, index) {
      var when = parseTimestamp(stamp);
      if (!when) return;
      out.push({
        time: when,
        temperatureC: toCelsius(pick('temperature_2m', index), units.temperature_2m),
        precipitationMm: toMm(pick('precipitation', index), units.precipitation),
        snowfallCm: toCm(pick('snowfall', index), units.snowfall),
        snowDepthCm: toCm(pick('snow_depth', index), units.snow_depth),
        weatherCode: pick('weather_code', index)
      });
    });
    return out;
  }

  return {
    CM_PER_INCH: CM_PER_INCH,
    SNOW_CODES: SNOW_CODES, ICE_CODES: ICE_CODES,
    SEVERITY_ORDER: SEVERITY_ORDER,
    defaultThresholds: defaultThresholds, thresholdsFrom: thresholdsFrom,
    decide: decide,

    DAY_NAMES: DAY_NAMES, WEEKDAYS: WEEKDAYS, WEEKEND: WEEKEND,
    SNOOZE_CHOICES: SNOOZE_CHOICES, DEFAULT_SNOOZE: DEFAULT_SNOOZE,
    nearestSnooze: nearestSnooze, newId: newId,
    makeAlarm: makeAlarm, sortAlarms: sortAlarms, tidyAlarms: tidyAlarms,
    alarmIsOneShot: alarmIsOneShot, alarmTimeText: alarmTimeText,
    alarmMeridiem: alarmMeridiem, alarmScheduleText: alarmScheduleText,
    alarmNextOccurrence: alarmNextOccurrence,
    alarmEarliestPossible: alarmEarliestPossible,
    isoDate: isoDate, parseIsoDate: parseIsoDate, prettyDate: prettyDate,
    weekdayOf: weekdayOf,

    Engine: Engine, fetchSpan: fetchSpan, clockText: clockText,

    IDLE: IDLE, RUNNING: RUNNING, PAUSED: PAUSED, FINISHED: FINISHED,
    TIMER_PRESETS: TIMER_PRESETS, formatDuration: formatDuration,
    Countdown: Countdown, Stopwatch: Stopwatch,

    moon: {
      SYNODIC_MONTH: SYNODIC_MONTH, NAMES: MOON_NAMES,
      julianDay: julianDay, phaseAngle: moonPhaseAngle,
      illumination: moonIllumination, isWaxing: moonIsWaxing,
      phase: moonPhase, ageDays: moonAgeDays, name: moonName,
      outline: moonOutline
    },

    weather: {
      WMO_TEXT: WMO_TEXT, WMO_ART: WMO_ART,
      artFor: artFor, describeCode: describeCode,
      toCm: toCm, toMm: toMm, toCelsius: toCelsius, toKph: toKph,
      parseTimestamp: parseTimestamp, samplesFromPayload: samplesFromPayload,
      decodeHourly: decodeHourly, samplesFrom: samplesFrom,
      decodeCurrent: decodeCurrent
    },

    tones: {
      ALL: TONES, ORDER: TONE_ORDER, DEFAULT_KEY: DEFAULT_TONE,
      FADE_CHOICES: FADE_CHOICES, FADE_FLOOR: FADE_FLOOR,
      get: tone, cycleSeconds: cycleSeconds, fadeVolume: fadeVolume
    }
  };
}));

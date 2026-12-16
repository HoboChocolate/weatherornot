/*
 * Weather Or Not - browser build.
 *
 * The decisions all live in rules.js, which is a port of desktop/core and is
 * held to the same conformance suite. Nothing in this file decides whether
 * it snowed; it draws the screens, talks to Open-Meteo, keeps settings in
 * localStorage, and rings.
 */
(function () {
  'use strict';

  var R = window.Rules;
  if (!R) { document.body.innerHTML = '<p class="caveat">rules.js did not load.</p>'; return; }

  // ================================================================ storage

  var KEY = 'weatherornot.v1';

  var DEFAULTS = {
    theme: 'dark',
    twentyFourHour: false,
    metric: false,
    animate: true,
    place: { name: 'Billings, Montana', latitude: 45.7833, longitude: -108.5007,
             timezone: 'America/Denver' },
    snowThresholdInches: 0.5,
    iceTriggersAlone: true,
    scaleWithSeverity: true,
    wakeEarlyOnDataFailure: false,
    windowStartHour: 20,
    checkLeadMinutes: 90,
    recheckEveryMinutes: 20,
    missedAlarmGraceMinutes: 30,
    volume: 70,
    fadeSeconds: 15,
    cities: [
      { name: 'London', timezone: 'Europe/London' },
      { name: 'Tokyo', timezone: 'Asia/Tokyo' }
    ],
    alarms: null   // filled in on first run
  };

  /* localStorage throws in a few places - a locked-down iframe, Safari in
   * private mode, storage full. None of those should stop the app working;
   * they only mean this visit is forgotten. */
  function readStore() {
    try {
      var raw = window.localStorage.getItem(KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (err) { return null; }
  }

  var storageWorks = true;
  function writeStore() {
    try {
      window.localStorage.setItem(KEY, JSON.stringify({
        settings: strip(S), alarms: alarms
      }));
    } catch (err) { storageWorks = false; }
  }

  function strip(settings) {
    var out = {};
    Object.keys(DEFAULTS).forEach(function (k) {
      if (k !== 'alarms') out[k] = settings[k];
    });
    return out;
  }

  var S = {}, alarms = [];
  (function load() {
    var saved = readStore() || {};
    var savedSettings = saved.settings || {};
    Object.keys(DEFAULTS).forEach(function (k) {
      if (k === 'alarms') return;
      S[k] = savedSettings[k] === undefined ? DEFAULTS[k] : savedSettings[k];
    });
    if (!S.place || typeof S.place.latitude !== 'number') S.place = DEFAULTS.place;
    if (!Array.isArray(S.cities)) S.cities = DEFAULTS.cities.slice();

    if (Array.isArray(saved.alarms) && saved.alarms.length) {
      alarms = saved.alarms.map(R.makeAlarm);
    } else if (saved.alarms && saved.alarms.length === 0) {
      alarms = [];                       // they deleted them all; respect that
    } else {
      alarms = [R.makeAlarm({ label: 'Work', hour: 6, minute: 30,
                              days: R.WEEKDAYS.slice(), earlyOffsetMinutes: 30 })];
    }
  })();

  var engine = new R.Engine(S, alarms);

  function persist() { R.sortAlarms(alarms); writeStore(); }

  // ================================================================= helpers

  function $(id) { return document.getElementById(id); }
  function on(node, type, fn) { node.addEventListener(type, fn); }

  function make(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }

  var SVGNS = 'http://www.w3.org/2000/svg';
  function svg(tag, attrs) {
    var node = document.createElementNS(SVGNS, tag);
    for (var key in attrs) {
      if (Object.prototype.hasOwnProperty.call(attrs, key)) {
        node.setAttribute(key, attrs[key]);
      }
    }
    return node;
  }

  /* Time of day, in whichever clock they picked. */
  function timeText(date) {
    var h = date.getHours(), m = String(date.getMinutes()).padStart(2, '0');
    if (S.twentyFourHour) return String(h).padStart(2, '0') + ':' + m;
    var twelve = h % 12; if (twelve === 0) twelve = 12;
    return twelve + ':' + m;
  }
  function meridiem(date) {
    return S.twentyFourHour ? '' : (date.getHours() < 12 ? 'AM' : 'PM');
  }
  function alarmTime(alarm) {
    if (S.twentyFourHour) {
      return String(alarm.hour).padStart(2, '0') + ':' +
        String(alarm.minute).padStart(2, '0');
    }
    return R.alarmTimeText(alarm);
  }
  function alarmSuffix(alarm) {
    return S.twentyFourHour ? '' : R.alarmMeridiem(alarm);
  }

  function cm(value) {
    if (value === null || value === undefined) return '--';
    return S.metric ? value.toFixed(1) + ' cm' : (value / 2.54).toFixed(1) + '"';
  }
  function temp(value) {
    if (value === null || value === undefined) return '--';
    return S.metric ? Math.round(value) + '°C'
                    : Math.round(value * 9 / 5 + 32) + '°F';
  }

  var toastTimer = null;
  function toast(message) {
    var node = $('toast');
    node.textContent = message;
    node.hidden = false;
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { node.hidden = true; }, 3200);
  }

  // =================================================================== theme

  function applyTheme() {
    var theme = S.theme;
    if (theme === 'auto') {
      theme = window.matchMedia &&
        window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
    }
    $('phone').setAttribute('data-theme', theme);
  }
  if (window.matchMedia) {
    window.matchMedia('(prefers-color-scheme: light)')
      .addEventListener('change', function () { if (S.theme === 'auto') applyTheme(); });
  }

  // ==================================================================== tabs

  var TABS = [
    ['alarm', 'Alarm', 'M12 7v5l3 2M5 4 2.5 6.5M19 4l2.5 2.5',
     'M12 21a8 8 0 1 0 0-16 8 8 0 0 0 0 16Z'],
    ['timer', 'Timer', 'M12 13V8M10 2h4', 'M12 22a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z'],
    ['stopwatch', 'Stopwatch', 'M12 12l4-4', 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z'],
    ['world', 'World', 'M2.5 12h19M12 2.5c2.6 2.6 3.9 6 3.9 9.5s-1.3 6.9-3.9 9.5c-2.6-2.6-3.9-6-3.9-9.5S9.4 5.1 12 2.5Z',
     'M12 21.5a9.5 9.5 0 1 0 0-19 9.5 9.5 0 0 0 0 19Z'],
    ['settings', 'Settings', 'M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z',
     'M19.4 13.9a7.9 7.9 0 0 0 0-3.8l2-1.5-2-3.4-2.3 1a7.9 7.9 0 0 0-3.3-1.9L13.4 2h-4l-.4 2.3a7.9 7.9 0 0 0-3.3 1.9l-2.3-1-2 3.4 2 1.5a7.9 7.9 0 0 0 0 3.8l-2 1.5 2 3.4 2.3-1a7.9 7.9 0 0 0 3.3 1.9l.4 2.3h4l.4-2.3a7.9 7.9 0 0 0 3.3-1.9l2.3 1 2-3.4-2-1.5Z']
  ];
  var current = 'alarm';

  function buildTabs() {
    var bar = $('tabs');
    TABS.forEach(function (spec) {
      var button = make('button');
      button.type = 'button';
      button.dataset.go = spec[0];
      var graphic = svg('svg', { viewBox: '0 0 24 24', 'aria-hidden': 'true' });
      graphic.appendChild(svg('path', { d: spec[3] }));
      graphic.appendChild(svg('path', { d: spec[2] }));
      button.appendChild(graphic);
      button.appendChild(make('span', null, spec[1]));
      on(button, 'click', function () { go(spec[0]); });
      bar.appendChild(button);
    });
  }

  function go(name) {
    current = name;
    var screens = document.querySelectorAll('[data-screen]');
    for (var i = 0; i < screens.length; i++) {
      screens[i].classList.toggle('is-on', screens[i].dataset.screen === name);
    }
    var buttons = $('tabs').children;
    for (var j = 0; j < buttons.length; j++) {
      buttons[j].classList.toggle('is-on', buttons[j].dataset.go === name);
    }
    var spec = TABS.filter(function (t) { return t[0] === name; })[0];
    $('screenTitle').textContent = spec ? spec[1] : '';
    if (name === 'world') drawWorld();
  }

  // ============================================================ alarm screen

  function drawAlarms() {
    var now = new Date();
    var list = $('alarmList');
    clear(list);

    if (!alarms.length) {
      list.appendChild(make('div', 'empty',
        'No alarms yet. Tap + New to add one.'));
    }

    R.sortAlarms(alarms);
    alarms.forEach(function (alarm) {
      var row = make('button', 'alarm' + (alarm.enabled ? '' : ' is-off'));
      row.type = 'button';

      var main = make('div', 'alarm__main');
      var time = make('div', 'alarm__time');
      time.appendChild(document.createTextNode(alarmTime(alarm)));
      var suffix = alarmSuffix(alarm);
      if (suffix) time.appendChild(make('small', null, suffix));
      main.appendChild(time);
      main.appendChild(make('div', 'alarm__meta',
        (alarm.label || 'Alarm') + ' · ' + R.alarmScheduleText(alarm)));
      if (alarm.snowAware) {
        main.appendChild(make('div', 'alarm__snow',
          'Up to ' + alarm.earlyOffsetMinutes + ' min early for snow'));
      }
      on(main, 'click', function () { openEditor(alarm.id); });
      row.appendChild(main);

      var toggle = make('button', 'switch');
      toggle.type = 'button';
      toggle.setAttribute('role', 'switch');
      toggle.setAttribute('aria-checked', alarm.enabled ? 'true' : 'false');
      toggle.setAttribute('aria-label', 'Turn this alarm ' +
        (alarm.enabled ? 'off' : 'on'));
      toggle.appendChild(make('i'));
      on(toggle, 'click', function (event) {
        event.stopPropagation();
        alarm.enabled = !alarm.enabled;
        engine.invalidate();
        persist();
        drawAlarms();
        if (alarm.enabled) refreshForecast();
      });
      row.appendChild(toggle);

      list.appendChild(row);
    });

    var soonest = engine.soonest(now);
    if (soonest) {
      $('nextTime').textContent = timeText(soonest.targetAt) +
        (S.twentyFourHour ? '' : ' ' + meridiem(soonest.targetAt));
      var away = Math.round((soonest.targetAt - now) / 60000);
      var inWords = away < 60 ? 'in ' + away + ' min'
        : away < 1440 ? 'in ' + Math.round(away / 60) + ' h'
        : 'in ' + Math.round(away / 1440) + ' days';
      $('nextLabel').textContent = (soonest.alarm.label || 'Alarm') +
        ' · ' + inWords;
    } else {
      $('nextTime').textContent = '--:--';
      $('nextLabel').textContent = alarms.length
        ? 'Every alarm is switched off' : 'No alarms set';
    }
    $('statusLine').textContent = engine.statusLine(now);
    drawReason();
  }

  /* On a clear night the rules give no reasons and the headline just
   * repeats the status line above it, so show the check itself instead -
   * how long a stretch was looked at, and up to when. */
  function drawReason() {
    var node = $('statusReason');
    node.className = 'status__reason';
    var decision = engine.decision;
    if (!decision) { node.textContent = ''; return; }

    var text = decision.headline;
    if (!decision.trigger && decision.dataOk) {
      var until = engine.decisionWindow
        ? ' to ' + R.clockText(engine.decisionWindow[1]) : '';
      text = 'Nothing falling in the ' + decision.hoursConsidered +
        ' hours' + until + '.';
      if (decision.totalSnowCm > 0) {
        text = cm(decision.totalSnowCm) + ' of snow in the ' +
          decision.hoursConsidered + ' hours' + until +
          ' - under your threshold.';
      }
    }
    node.textContent = text;
    node.classList.add(decision.trigger ? 'is-snow'
      : !decision.dataOk ? 'is-unknown' : 'is-clear');
  }

  // ============================================================ alarm editor

  var editing = null;   // the alarm being edited, or null

  function openEditor(id) {
    editing = alarms.filter(function (a) { return a.id === id; })[0] || null;
    if (!editing) return;
    $('editorTitle').textContent = editing.label || 'Alarm';
    $('alarmLabel').value = editing.label || '';
    calMonth = new Date(editing.dates.length
      ? R.parseIsoDate(editing.dates[0]) : new Date());
    calMonth.setDate(1);
    drawEditor();
    document.querySelector('[data-editor]').hidden = false;
  }

  function closeEditor() {
    document.querySelector('[data-editor]').hidden = true;
    editing = null;
    engine.invalidate();
    persist();
    drawAlarms();
    refreshForecast();
  }

  function drawEditor() {
    if (!editing) return;
    drawTimePicker();
    drawDays();
    drawCalendar();
    $('snowSwitch').setAttribute('aria-checked', editing.snowAware ? 'true' : 'false');
    $('offsetSlider').value = editing.earlyOffsetMinutes || 30;
    $('offsetSlider').disabled = !editing.snowAware;
    $('offsetLabel').textContent = 'Wake up to ' +
      (editing.earlyOffsetMinutes || 30) + ' minutes early';
    drawTones();
    drawSnooze();
  }

  function drawTimePicker() {
    var box = $('timePicker');
    clear(box);
    var twelve = !S.twentyFourHour;
    var shown = editing.hour;
    if (twelve) { shown = editing.hour % 12; if (shown === 0) shown = 12; }

    box.appendChild(column(String(shown).padStart(twelve ? 1 : 2, '0'), 'HOUR',
      function (step) {
        editing.hour = (editing.hour + step + 24) % 24;
        drawTimePicker();
      }));
    box.appendChild(make('span', 'picker__sep', ':'));
    box.appendChild(column(String(editing.minute).padStart(2, '0'), 'MIN',
      function (step) {
        editing.minute = (editing.minute + step + 60) % 60;
        drawTimePicker();
      }));
    if (twelve) {
      box.appendChild(column(editing.hour < 12 ? 'AM' : 'PM', '',
        function () { editing.hour = (editing.hour + 12) % 24; drawTimePicker(); }));
    }
  }

  function column(value, unit, step) {
    var col = make('div', 'picker__col');
    var up = make('button', null, '▲'); up.type = 'button';
    var down = make('button', null, '▼'); down.type = 'button';
    on(up, 'click', function () { step(1); });
    on(down, 'click', function () { step(-1); });
    col.appendChild(up);
    col.appendChild(make('div', 'picker__val', value));
    if (unit) col.appendChild(make('span', 'picker__unit', unit));
    col.appendChild(down);
    return col;
  }

  function drawDays() {
    var box = $('dayPicker');
    clear(box);
    ['M', 'T', 'W', 'T', 'F', 'S', 'S'].forEach(function (letter, index) {
      var button = make('button', editing.days.indexOf(index) >= 0 ? 'is-on' : '',
        letter);
      button.type = 'button';
      button.setAttribute('aria-label', R.DAY_NAMES[index]);
      on(button, 'click', function () {
        var at = editing.days.indexOf(index);
        if (at >= 0) editing.days.splice(at, 1); else editing.days.push(index);
        editing.days.sort(function (a, b) { return a - b; });
        drawDays();
      });
      box.appendChild(button);
    });

    var presets = $('dayPresets');
    clear(presets);
    [['Weekdays', R.WEEKDAYS], ['Weekend', R.WEEKEND],
     ['Every day', [0, 1, 2, 3, 4, 5, 6]], ['Once', []]].forEach(function (spec) {
      var chip = make('button', 'chip', spec[0]);
      chip.type = 'button';
      on(chip, 'click', function () {
        editing.days = spec[1].slice();
        drawDays();
      });
      presets.appendChild(chip);
    });
  }

  var calMonth = new Date();
  calMonth.setDate(1);

  function drawCalendar() {
    var box = $('calendar');
    clear(box);

    var head = make('div', 'cal__head');
    var back = make('button', null, '‹'); back.type = 'button';
    back.setAttribute('aria-label', 'Previous month');
    var next = make('button', null, '›'); next.type = 'button';
    next.setAttribute('aria-label', 'Next month');
    on(back, 'click', function () { calMonth.setMonth(calMonth.getMonth() - 1); drawCalendar(); });
    on(next, 'click', function () { calMonth.setMonth(calMonth.getMonth() + 1); drawCalendar(); });
    head.appendChild(back);
    head.appendChild(make('span', null, calMonth.toLocaleDateString(undefined,
      { month: 'long', year: 'numeric' })));
    head.appendChild(next);
    box.appendChild(head);

    var grid = make('div', 'cal__grid');
    ['M', 'T', 'W', 'T', 'F', 'S', 'S'].forEach(function (letter) {
      grid.appendChild(make('div', 'cal__dow', letter));
    });

    var first = new Date(calMonth.getFullYear(), calMonth.getMonth(), 1);
    var lead = R.weekdayOf(first);
    for (var blank = 0; blank < lead; blank++) grid.appendChild(make('div'));

    var today = new Date();
    var todayStamp = R.isoDate(today);
    var days = new Date(calMonth.getFullYear(), calMonth.getMonth() + 1, 0).getDate();
    for (var day = 1; day <= days; day++) {
      (function (day) {
        var date = new Date(calMonth.getFullYear(), calMonth.getMonth(), day);
        var stamp = R.isoDate(date);
        var chosen = editing.dates.indexOf(stamp) >= 0;
        var past = stamp < todayStamp;
        var cell = make('button', 'cal__day' +
          (chosen ? ' is-on' : '') + (stamp === todayStamp ? ' is-today' : ''),
          String(day));
        cell.type = 'button';
        cell.disabled = past;
        on(cell, 'click', function () {
          var at = editing.dates.indexOf(stamp);
          if (at >= 0) editing.dates.splice(at, 1); else editing.dates.push(stamp);
          editing.dates.sort();
          drawCalendar();
        });
        grid.appendChild(cell);
      })(day);
    }
    box.appendChild(grid);
  }

  var TONES = [['chime', 'Chime'], ['beep', 'Beep'], ['bells', 'Bells'],
               ['pulse', 'Pulse'], ['sunrise', 'Sunrise']];

  function drawTones() {
    var box = $('toneChips');
    clear(box);
    TONES.forEach(function (spec) {
      var chip = make('button', 'chip' + (editing.sound === spec[0] ? ' is-on' : ''),
        spec[1]);
      chip.type = 'button';
      on(chip, 'click', function () {
        editing.sound = spec[0];
        drawTones();
        preview(spec[0]);
      });
      box.appendChild(chip);
    });
  }

  function drawSnooze() {
    var box = $('snoozeSeg');
    clear(box);
    R.SNOOZE_CHOICES.forEach(function (minutes) {
      var button = make('button',
        editing.snoozeMinutes === minutes ? 'is-on' : '', minutes + ' min');
      button.type = 'button';
      on(button, 'click', function () {
        editing.snoozeMinutes = minutes;
        drawSnooze();
      });
      box.appendChild(button);
    });
  }

  on($('addAlarm'), 'click', function () {
    var alarm = R.makeAlarm({ label: 'Alarm', hour: 7, minute: 0,
                              days: R.WEEKDAYS.slice() });
    alarms.push(alarm);
    persist();
    drawAlarms();
    openEditor(alarm.id);
  });
  on(document.querySelector('[data-editor-back]'), 'click', closeEditor);
  on(document.querySelector('[data-editor-delete]'), 'click', function () {
    if (!editing) return;
    alarms = alarms.filter(function (a) { return a.id !== editing.id; });
    engine.alarms = alarms;
    closeEditor();
    toast('Alarm deleted.');
  });
  on($('alarmLabel'), 'input', function () {
    if (editing) editing.label = this.value;
  });
  on($('snowSwitch'), 'click', function () {
    if (!editing) return;
    editing.snowAware = !editing.snowAware;
    drawEditor();
  });
  on($('offsetSlider'), 'input', function () {
    if (!editing) return;
    editing.earlyOffsetMinutes = Number(this.value);
    $('offsetLabel').textContent = 'Wake up to ' +
      editing.earlyOffsetMinutes + ' minutes early';
  });

  // =================================================================== timer

  var timer = new R.Countdown(300);

  function drawTimer() {
    var running = timer.state !== R.IDLE;
    $('timerIdle').hidden = running;
    $('timerRunning').hidden = !running;
    $('timerCancel').disabled = !running;
    $('timerAdd').disabled = timer.state === R.IDLE;
    $('timerMain').textContent = timer.state === R.RUNNING ? '⏸' : '▶';

    if (running) {
      $('ringTime').textContent = R.formatDuration(timer.remaining());
      $('ringSub').textContent = timer.state === R.PAUSED ? 'PAUSED'
        : timer.state === R.FINISHED ? 'DONE' : 'REMAINING';
      var circumference = 2 * Math.PI * 114;
      var fill = $('ringFill');
      fill.setAttribute('stroke-dasharray', circumference.toFixed(1));
      fill.setAttribute('stroke-dashoffset',
        (circumference * (1 - timer.progress())).toFixed(1));
      if (timer.state === R.RUNNING) {
        var ends = new Date(Date.now() + timer.remaining() * 1000);
        $('timerEnds').textContent = 'Ends at ' + timeText(ends) + ' ' + meridiem(ends);
      } else {
        $('timerEnds').textContent = '';
      }
    } else {
      drawDuration();
    }
  }

  function drawDuration() {
    var box = $('durationPicker');
    clear(box);
    var total = Math.round(timer.duration);
    var parts = [
      ['HOURS', Math.trunc(total / 3600), 3600],
      ['MIN', Math.trunc((total % 3600) / 60), 60],
      ['SEC', total % 60, 1]
    ];
    parts.forEach(function (part, index) {
      if (index) box.appendChild(make('span', 'picker__sep', ':'));
      box.appendChild(column(String(part[1]).padStart(2, '0'), part[0],
        function (step) {
          var next = timer.duration + step * part[2];
          timer.setDuration(Math.min(86399, Math.max(0, next)));
          drawDuration();
        }));
    });

    var presets = $('timerPresets');
    clear(presets);
    R.TIMER_PRESETS.forEach(function (spec) {
      var chip = make('button', 'chip', spec[0]);
      chip.type = 'button';
      on(chip, 'click', function () {
        timer.setDuration(spec[1]);
        timer.start();
        drawTimer();
      });
      presets.appendChild(chip);
    });
  }

  on($('timerMain'), 'click', function () {
    if (timer.state === R.FINISHED) { timer.reset(); drawTimer(); return; }
    if (timer.state === R.IDLE && timer.duration <= 0) {
      toast('Set a length first.');
      return;
    }
    timer.toggle();
    unlockAudio();
    drawTimer();
  });
  on($('timerCancel'), 'click', function () { timer.reset(); stopRinging(); drawTimer(); });
  on($('timerAdd'), 'click', function () {
    timer.add(60);
    drawTimer();
  });

  // =============================================================== stopwatch

  var watch = new R.Stopwatch();

  /* Stopwatch reports a state, not a boolean. Reading a .running that is
   * never set left the lap button dead and the display frozen. */
  function swRunning() { return watch.state === R.RUNNING; }

  function drawStopwatch() {
    $('swTime').textContent = R.formatDuration(watch.elapsed(), true);
    $('swMain').textContent = swRunning() ? '⏸' : '▶';
    $('swLap').textContent = swRunning() ? '⚑' : '↺';
    $('swLap').setAttribute('aria-label', swRunning() ? 'Lap' : 'Reset');
    $('swLap').disabled = !swRunning() && watch.elapsed() === 0 && !watch.laps.length;
    $('swSub').textContent = swRunning() ? 'Running'
      : watch.elapsed() > 0 ? 'Stopped' : 'Ready';
    drawLaps();
  }

  function drawLaps() {
    var box = $('lapList');
    clear(box);
    var pair = watch.bestAndWorst();
    watch.lapRows().forEach(function (row) {
      var node = make('div', 'lap' +
        (row.number === pair[0] ? ' is-best' : '') +
        (row.number === pair[1] ? ' is-worst' : ''));
      node.appendChild(make('span', 'lap__n', 'Lap ' + row.number));
      node.appendChild(make('span', 'lap__t', R.formatDuration(row.length, true)));
      node.appendChild(make('span', 'lap__n',
        R.formatDuration(row.cumulative, true)));
      box.appendChild(node);
    });
  }

  on($('swMain'), 'click', function () { watch.toggle(); drawStopwatch(); });
  on($('swLap'), 'click', function () {
    if (watch.state === R.RUNNING) watch.lap(); else watch.reset();
    drawStopwatch();
  });

  // ============================================================= world clock

  var worldEditing = false;

  function drawWorld() {
    var box = $('worldList');
    clear(box);
    var now = new Date();

    if (!S.cities.length) {
      box.appendChild(make('div', 'empty', 'No cities yet. Add one below.'));
    }

    S.cities.forEach(function (city, index) {
      var row = make('div', 'city');
      var left = make('div');
      left.appendChild(make('div', 'city__name', city.name));
      left.appendChild(make('div', 'city__off', offsetText(city.timezone, now)));
      row.appendChild(left);

      if (worldEditing) {
        var remove = make('button', 'city__x', '✕');
        remove.type = 'button';
        remove.setAttribute('aria-label', 'Remove ' + city.name);
        on(remove, 'click', function () {
          S.cities.splice(index, 1);
          writeStore();
          drawWorld();
        });
        row.appendChild(remove);
      } else {
        row.appendChild(make('div', 'city__time', cityTime(city.timezone, now)));
      }
      box.appendChild(row);
    });
  }

  /* Intl does the heavy lifting; a bad zone name should lose one row, not
   * the screen. */
  function cityTime(zone, now) {
    try {
      return new Intl.DateTimeFormat(undefined, {
        timeZone: zone, hour: 'numeric', minute: '2-digit',
        hour12: !S.twentyFourHour
      }).format(now);
    } catch (err) { return '--:--'; }
  }

  function offsetText(zone, now) {
    try {
      var there = new Date(now.toLocaleString('en-US', { timeZone: zone }));
      var here = new Date(now.toLocaleString('en-US'));
      var hours = Math.round((there - here) / 3600000);
      if (hours === 0) return 'Same time as you';
      return (hours > 0 ? '+' : '') + hours + ' hours from you';
    } catch (err) { return zone; }
  }

  on($('worldEdit'), 'click', function () {
    worldEditing = !worldEditing;
    $('worldEdit').textContent = worldEditing ? 'Done' : 'Edit';
    drawWorld();
  });

  var citySearchTimer = null;
  on($('citySearch'), 'input', function () {
    var text = this.value.trim();
    window.clearTimeout(citySearchTimer);
    if (text.length < 2) { clear($('citySuggestions')); return; }
    citySearchTimer = window.setTimeout(function () { lookUpCity(text); }, 320);
  });

  function lookUpCity(text) {
    geocode(text).then(function (results) {
      var box = $('citySuggestions');
      clear(box);
      if (!results.length) { box.appendChild(make('span', 'hint', 'Nothing found.')); return; }
      results.slice(0, 5).forEach(function (place) {
        var chip = make('button', 'chip', place.name);
        chip.type = 'button';
        on(chip, 'click', function () {
          S.cities.push({ name: place.shortName, timezone: place.timezone });
          writeStore();
          $('citySearch').value = '';
          clear(box);
          drawWorld();
        });
        box.appendChild(chip);
      });
    }).catch(function () {
      clear($('citySuggestions'));
      $('citySuggestions').appendChild(make('span', 'hint', 'Search failed.'));
    });
  }

  // ================================================================ settings

  function segment(box, options, value, choose) {
    clear(box);
    options.forEach(function (spec) {
      var button = make('button', spec[1] === value ? 'is-on' : '', spec[0]);
      button.type = 'button';
      on(button, 'click', function () { choose(spec[1]); });
      box.appendChild(button);
    });
  }

  function drawSettings() {
    segment($('themeSeg'), [['Dark', 'dark'], ['Light', 'light'], ['Auto', 'auto']],
      S.theme, function (value) {
        S.theme = value; applyTheme(); writeStore(); drawSettings(); drawArt();
      });
    segment($('unitSeg'), [['Inches', false], ['cm', true]], S.metric,
      function (value) { S.metric = value; writeStore(); drawSettings(); drawArt(); });
    segment($('fadeSeg'), [['Off', 0], ['15 s', 15], ['30 s', 30], ['1 min', 60]],
      S.fadeSeconds, function (value) {
        S.fadeSeconds = value; writeStore(); drawSettings();
      });

    $('hourSwitch').setAttribute('aria-checked', S.twentyFourHour ? 'true' : 'false');
    $('animSwitch').setAttribute('aria-checked', S.animate ? 'true' : 'false');
    $('iceSwitch').setAttribute('aria-checked', S.iceTriggersAlone ? 'true' : 'false');
    $('scaleSwitch').setAttribute('aria-checked', S.scaleWithSeverity ? 'true' : 'false');
    $('failSwitch').setAttribute('aria-checked', S.wakeEarlyOnDataFailure ? 'true' : 'false');

    $('thresholdSlider').value = S.snowThresholdInches;
    $('thresholdLabel').textContent = 'Wake early from ' +
      (S.metric ? (S.snowThresholdInches * 2.54).toFixed(1) + ' cm'
                : S.snowThresholdInches.toFixed(1) + ' inches') + ' of new snow';

    $('volumeSlider').value = S.volume;
    $('volumeLabel').textContent = 'Volume ' + S.volume + '%';

    $('placeName').textContent = S.place.name;
    $('placeCoords').textContent = S.place.latitude.toFixed(3) + ', ' +
      S.place.longitude.toFixed(3) + ' · ' + (S.place.timezone || '');

    var when = engine.lastCheckAt;
    $('forecastText').textContent = when
      ? 'Last checked at ' + R.clockText(when) + '. ' + (engine.decision
          ? engine.decision.headline : '')
      : 'Not checked yet.';
  }

  function toggleSetting(id, key, after) {
    on($(id), 'click', function () {
      S[key] = !S[key];
      writeStore();
      drawSettings();
      if (after) after();
    });
  }
  toggleSetting('hourSwitch', 'twentyFourHour', function () { drawAlarms(); drawEditor(); drawWorld(); });
  toggleSetting('animSwitch', 'animate', drawArt);
  toggleSetting('iceSwitch', 'iceTriggersAlone', recheck);
  toggleSetting('scaleSwitch', 'scaleWithSeverity', recheck);
  toggleSetting('failSwitch', 'wakeEarlyOnDataFailure', recheck);

  on($('thresholdSlider'), 'input', function () {
    S.snowThresholdInches = Number(this.value);
    drawSettings();
  });
  on($('thresholdSlider'), 'change', function () { writeStore(); recheck(); });
  on($('volumeSlider'), 'input', function () {
    S.volume = Number(this.value);
    $('volumeLabel').textContent = 'Volume ' + S.volume + '%';
  });
  on($('volumeSlider'), 'change', writeStore);
  on($('testSound'), 'click', function () { preview('chime'); });
  on($('checkNow'), 'click', function () {
    engine.invalidate();
    refreshForecast(true);
  });
  on($('resetAll'), 'click', function () {
    try { window.localStorage.removeItem(KEY); } catch (err) { /* nothing to clear */ }
    window.location.reload();
  });

  function recheck() {
    engine.invalidate();
    drawAlarms();
    refreshForecast();
  }

  var placeSearchTimer = null;
  on($('placeSearch'), 'input', function () {
    var text = this.value.trim();
    window.clearTimeout(placeSearchTimer);
    if (text.length < 2) { clear($('placeOptions')); return; }
    placeSearchTimer = window.setTimeout(function () { findPlace(text); }, 350);
  });
  on($('placeFind'), 'click', function () {
    var text = $('placeSearch').value.trim();
    if (text.length >= 2) findPlace(text);
  });

  function findPlace(text) {
    $('placeStatus').textContent = 'Looking…';
    geocode(text).then(function (results) {
      var box = $('placeOptions');
      clear(box);
      $('placeStatus').textContent = results.length ? '' : 'No town by that name.';
      results.slice(0, 5).forEach(function (place) {
        var chip = make('button', 'chip', place.name);
        chip.type = 'button';
        on(chip, 'click', function () {
          S.place = { name: place.name, latitude: place.latitude,
                      longitude: place.longitude, timezone: place.timezone };
          writeStore();
          clear(box);
          $('placeSearch').value = '';
          drawSettings();
          recheck();
          toast('Now checking the forecast for ' + place.shortName + '.');
        });
        box.appendChild(chip);
      });
    }).catch(function () {
      $('placeStatus').textContent = 'Could not reach the place lookup.';
    });
  }

  // ================================================================= weather

  var GEO = 'https://geocoding-api.open-meteo.com/v1/search';
  var FORECAST = 'https://api.open-meteo.com/v1/forecast';

  function geocode(text) {
    var url = GEO + '?name=' + encodeURIComponent(text) +
      '&count=8&language=en&format=json';
    return fetch(url).then(function (response) {
      if (!response.ok) throw new Error('geocoding ' + response.status);
      return response.json();
    }).then(function (payload) {
      return (payload.results || []).map(function (row) {
        var bits = [row.name, row.admin1, row.country].filter(Boolean);
        return {
          name: bits.join(', '),
          shortName: row.name,
          latitude: row.latitude,
          longitude: row.longitude,
          timezone: row.timezone
        };
      });
    });
  }

  var currentWeather = null;
  var fetching = false;

  function refreshForecast(loud) {
    var now = new Date();
    var window_ = engine.forecastWindow(now);
    var span = window_ ? R.fetchSpan(window_, now) : [6, 12];

    if (fetching) return;
    fetching = true;
    if (loud) toast('Checking the forecast…');

    var url = FORECAST +
      '?latitude=' + S.place.latitude + '&longitude=' + S.place.longitude +
      '&hourly=temperature_2m,precipitation,snowfall,snow_depth,weather_code' +
      '&current=temperature_2m,weather_code,wind_speed_10m' +
      '&past_hours=' + span[0] + '&forecast_hours=' + span[1] +
      '&timezone=auto';

    fetch(url).then(function (response) {
      if (!response.ok) throw new Error('forecast ' + response.status);
      return response.json();
    }).then(function (payload) {
      fetching = false;
      currentWeather = payload.current || null;
      engine.noteCheckStarted(new Date());

      var samples = R.weather.samplesFromPayload(payload);
      var fresh = new Date();
      var live = engine.forecastWindow(fresh);
      if (!live) { drawArt(); drawAlarms(); drawSettings(); return; }

      var decision = R.decide(samples, live[0], live[1],
        R.thresholdsFrom(S), samples.length > 0);
      engine.noteDecision(decision, live);
      drawAlarms();
      drawSettings();
      drawArt();
      if (loud) toast(decision.headline);
    }).catch(function (err) {
      fetching = false;
      var fresh = new Date();
      var live = engine.forecastWindow(fresh);
      if (live) {
        engine.noteDecision(
          R.decide([], live[0], live[1], R.thresholdsFrom(S), false), live);
      }
      drawAlarms();
      drawSettings();
      drawArt();
      if (loud) toast('Could not reach the forecast.');
    });
  }

  // ============================================================ weather art

  var artPhase = 0;

  function drawArt() {
    var box = $('artSvg');
    clear(box);

    var code = currentWeather ? currentWeather.weather_code : null;
    var kind = R.weather.artFor(code);
    var now = new Date();
    var night = now.getHours() < 7 || now.getHours() >= 18;
    var style = getComputedStyle($('phone'));
    var themed = function (name) { return style.getPropertyValue('--' + name).trim(); };

    /* After dark the light theme's daytime-blue sky with a grey disc on it
     * reads as a bug rather than as night, so the sky, the ground and the
     * lettering on it switch to the night set whatever the theme is. */
    var NIGHT = {
      'sky-top': '#101F2E', 'sky-bottom': '#1D3347', 'ground': '#223240',
      'text': '#F2F6F8', 'text-dim': '#9AA8B2', 'cloud': '#4A5C6B',
      'cloud-dark': '#36454F', 'moon': '#E8EEF2', 'divider': '#26323B'
    };
    var ink = function (name) {
      if (night && Object.prototype.hasOwnProperty.call(NIGHT, name)) {
        return NIGHT[name];
      }
      return themed(name);
    };

    var sky = svg('linearGradient', { id: 'sky', x1: '0', y1: '0', x2: '0', y2: '1' });
    var stopA = svg('stop', { offset: '0', 'stop-color': ink('sky-top') });
    var stopB = svg('stop', { offset: '1', 'stop-color': ink('sky-bottom') });
    sky.appendChild(stopA); sky.appendChild(stopB);
    var defs = svg('defs'); defs.appendChild(sky);
    box.appendChild(defs);
    box.appendChild(svg('rect', { x: 0, y: 0, width: 330, height: 118, fill: 'url(#sky)' }));
    box.appendChild(svg('rect', { x: 0, y: 96, width: 330, height: 22, fill: ink('ground') }));

    // the main subject
    if (kind === 'clear') {
      if (night) {
        box.appendChild(svg('circle', { cx: 62, cy: 44, r: 17, fill: ink('moon'), opacity: .9 }));
      } else {
        box.appendChild(svg('circle', { cx: 62, cy: 44, r: 18, fill: ink('sun') }));
        for (var ray = 0; ray < 8; ray++) {
          var angle = ray * Math.PI / 4;
          box.appendChild(svg('line', {
            x1: 62 + Math.cos(angle) * 24, y1: 44 + Math.sin(angle) * 24,
            x2: 62 + Math.cos(angle) * 31, y2: 44 + Math.sin(angle) * 31,
            stroke: ink('sun'), 'stroke-width': 3, 'stroke-linecap': 'round'
          }));
        }
      }
    } else if (kind === 'partly') {
      box.appendChild(svg('circle', { cx: 52, cy: 38, r: 15,
        fill: night ? ink('moon') : ink('sun') }));
      cloud(box, 72, 52, 1, ink('cloud'));
    } else if (kind === 'thunder') {
      cloud(box, 62, 44, 1.15, ink('cloud-dark'));
      box.appendChild(svg('path', {
        d: 'M64 66 L56 84 L64 84 L58 102',
        fill: 'none', stroke: ink('sun'), 'stroke-width': 4,
        'stroke-linecap': 'round', 'stroke-linejoin': 'round'
      }));
    } else {
      cloud(box, 62, 44, 1.1, kind === 'fog' ? ink('cloud') : ink('cloud-dark'));
    }

    // what is falling
    var fall = null;
    if (kind === 'snow') fall = ['snow', 14];
    else if (kind === 'rain' || kind === 'drizzle') fall = ['rain', 11];
    else if (kind === 'ice') fall = ['ice', 12];

    if (fall) {
      var colour = ink(fall[0]);
      for (var i = 0; i < fall[1]; i++) {
        var x = 24 + (i * 73) % 262 + (i % 3) * 7;
        var y = 62 + ((i * 29 + artPhase * 7) % 36);
        if (fall[0] === 'snow') {
          box.appendChild(svg('circle', { cx: x, cy: y, r: 2.4, fill: colour,
            opacity: .92 }));
        } else if (fall[0] === 'ice') {
          box.appendChild(svg('circle', { cx: x, cy: y, r: 2, fill: colour }));
          box.appendChild(svg('line', { x1: x, y1: y + 2, x2: x - 1.5, y2: y + 7,
            stroke: colour, 'stroke-width': 1.6, 'stroke-linecap': 'round' }));
        } else {
          box.appendChild(svg('line', { x1: x, y1: y, x2: x - 3, y2: y + 9,
            stroke: colour, 'stroke-width': 2, 'stroke-linecap': 'round' }));
        }
      }
    }
    if (kind === 'fog') {
      for (var band = 0; band < 3; band++) {
        box.appendChild(svg('line', {
          x1: 20, y1: 72 + band * 10, x2: 150, y2: 72 + band * 10,
          stroke: ink('cloud'), 'stroke-width': 3, opacity: .5,
          'stroke-linecap': 'round'
        }));
      }
    }

    // the reading
    var label = svg('text', { x: 316, y: 86, 'text-anchor': 'end',
      fill: ink('text'), 'font-size': 26, 'font-weight': 300,
      'font-family': 'system-ui, sans-serif' });
    label.textContent = currentWeather
      ? temp(currentWeather.temperature_2m) : '--';
    box.appendChild(label);

    var caption = svg('text', { x: 316, y: 105, 'text-anchor': 'end',
      fill: ink('text-dim'), 'font-size': 11,
      'font-family': 'system-ui, sans-serif' });
    caption.textContent = currentWeather
      ? R.weather.describeCode(code) : 'No forecast yet';
    box.appendChild(caption);

    moonBadge(box, ink);
    artPhase++;
  }

  function cloud(box, x, y, scale, colour) {
    var g = svg('g', { transform: 'translate(' + x + ',' + y + ') scale(' + scale + ')' });
    g.appendChild(svg('circle', { cx: -16, cy: 4, r: 13, fill: colour }));
    g.appendChild(svg('circle', { cx: 0, cy: -4, r: 17, fill: colour }));
    g.appendChild(svg('circle', { cx: 18, cy: 4, r: 13, fill: colour }));
    g.appendChild(svg('rect', { x: -29, y: 4, width: 58, height: 14, rx: 7, fill: colour }));
    box.appendChild(g);
  }

  /* The moon badge, upper right. The sliver floor is a drawing decision
   * only - core.moon still reports the real figure. */
  var MIN_VISIBLE_SLIVER = 0.07;

  function moonBadge(box, ink) {
    var now = new Date();
    var lit = R.moon.illumination(now);
    var waxing = R.moon.isWaxing(now);
    var cx = 296, cy = 26, r = 13;

    var unlit = ink('cloud-dark');
    box.appendChild(svg('circle', { cx: cx, cy: cy, r: r, fill: unlit }));

    var shown = lit;
    if (shown > 0 && shown < MIN_VISIBLE_SLIVER) shown = MIN_VISIBLE_SLIVER;
    if (shown > 1 - MIN_VISIBLE_SLIVER && shown < 1) shown = 1 - MIN_VISIBLE_SLIVER;

    var points = R.moon.outline(cx, cy, r, shown, waxing);
    if (points) {
      var d = points.map(function (point, index) {
        return (index ? 'L' : 'M') + point[0].toFixed(2) + ' ' + point[1].toFixed(2);
      }).join(' ') + ' Z';
      box.appendChild(svg('path', { d: d, fill: ink('moon') }));
    }
    box.appendChild(svg('circle', { cx: cx, cy: cy, r: r, fill: 'none',
      stroke: ink('divider'), 'stroke-width': 1 }));

    var title = svg('title');
    title.textContent = R.moon.name(now) + ', ' + Math.round(lit * 100) + '% lit';
    box.appendChild(title);
  }

  // =================================================================== sound
  //
  // The tone patterns are the same (frequency, seconds) lists as
  // desktop/core/alarmsound.py. The fade is an even-in-dB ramp, which is
  // what makes it sound like a steady climb rather than a jump at the end.

  var TONE_PATTERNS = {
    chime: [[880, .18], [0, .07], [1175, .18], [0, .07], [1319, .3], [0, .5]],
    beep: [[1000, .12], [0, .12], [1000, .12], [0, .64]],
    bells: [[660, .25], [880, .25], [660, .25], [0, .45]],
    pulse: [[520, .09], [0, .05], [520, .09], [0, .05], [520, .09], [0, .63]],
    sunrise: [[392, .4], [494, .4], [587, .4], [784, .5], [0, .5]]
  };
  var FADE_FLOOR = 0.05;

  var audio = null, ringingNode = null, ringStartedAt = 0, ringTone = 'chime',
      ringFade = 0, ringTimer = null;

  function unlockAudio() {
    if (!audio) {
      var Ctor = window.AudioContext || window.webkitAudioContext;
      if (!Ctor) return null;
      audio = new Ctor();
    }
    if (audio.state === 'suspended') audio.resume();
    return audio;
  }

  function playPattern(tone, gainValue) {
    var context = unlockAudio();
    if (!context) return 0;
    var pattern = TONE_PATTERNS[tone] || TONE_PATTERNS.chime;
    var at = context.currentTime;
    var master = context.createGain();
    master.gain.value = gainValue;
    master.connect(context.destination);

    pattern.forEach(function (step) {
      var frequency = step[0], seconds = step[1];
      if (frequency > 0) {
        var osc = context.createOscillator();
        var envelope = context.createGain();
        osc.type = 'sine';
        osc.frequency.value = frequency;
        /* A hard gate on a sine clicks. A couple of milliseconds either
         * side is enough to make it a note. */
        envelope.gain.setValueAtTime(0, at);
        envelope.gain.linearRampToValueAtTime(1, at + 0.008);
        envelope.gain.setValueAtTime(1, at + seconds - 0.012);
        envelope.gain.linearRampToValueAtTime(0, at + seconds);
        osc.connect(envelope);
        envelope.connect(master);
        osc.start(at);
        osc.stop(at + seconds + 0.02);
      }
      at += seconds;
    });
    ringingNode = master;
    return at - context.currentTime;
  }

  function preview(tone) {
    playPattern(tone, S.volume / 100 * 0.8);
  }

  function startRinging(tone, fadeSeconds) {
    ringTone = tone || 'chime';
    ringFade = fadeSeconds === undefined ? S.fadeSeconds : fadeSeconds;
    ringStartedAt = Date.now();
    loopRing();
  }

  function loopRing() {
    var elapsed = (Date.now() - ringStartedAt) / 1000;
    var level = 1;
    if (ringFade > 0 && elapsed < ringFade) {
      /* Exponential, so each second sounds like the same step up. */
      level = FADE_FLOOR * Math.pow(1 / FADE_FLOOR, elapsed / ringFade);
    }
    var length = playPattern(ringTone, (S.volume / 100) * level * 0.85);
    ringTimer = window.setTimeout(loopRing, Math.max(400, length * 1000));
  }

  function stopRinging() {
    window.clearTimeout(ringTimer);
    ringTimer = null;
    if (ringingNode) {
      try { ringingNode.disconnect(); } catch (err) { /* already gone */ }
      ringingNode = null;
    }
  }

  // ================================================================= ringing

  var ringingFor = null;    // the target currently going off

  function ring(target) {
    ringingFor = target;
    var alarm = target.alarm;
    $('ringBadge').textContent = target.early ? '❄' : '⏰';
    $('ringTitle').textContent = target.early ? 'Snow day' : 'Good morning';
    $('ringLabel').textContent = alarm.label || 'Alarm';
    $('ringClock').textContent = timeText(new Date()) + ' ' + meridiem(new Date());
    $('ringSnooze').textContent = 'Snooze ' + alarm.snoozeMinutes + ' min';

    var why = $('ringWhy');
    clear(why);
    if (target.early && engine.decision) {
      var card = make('div', 'ring-over__why');
      card.appendChild(make('strong', null,
        'Up ' + target.minutesEarlier + ' minutes early'));
      /* The reasons come from the rules already punctuated, so joining
       * them with another full stop gave "overnight..". */
      card.appendChild(document.createTextNode(
        engine.decision.reasons.map(function (line) {
          return /[.!?]$/.test(line) ? line : line + '.';
        }).join(' ')));
      why.appendChild(card);
    }

    $('ringOver').hidden = false;
    startRinging(alarm.sound, S.fadeSeconds);

    if (document.title.indexOf('⏰') !== 0) {
      document.title = '⏰ ' + (alarm.label || 'Alarm') + ' - Weather Or Not';
    }
  }

  function endRinging() {
    $('ringOver').hidden = true;
    stopRinging();
    document.title = 'Weather Or Not - the snow alarm, in your browser';
    ringingFor = null;
  }

  on($('ringDismiss'), 'click', function () {
    if (ringingFor) engine.markFired(ringingFor);
    endRinging();
    drawAlarms();
  });
  on($('ringSnooze'), 'click', function () {
    if (ringingFor) {
      engine.markFired(ringingFor);
      engine.snooze(ringingFor.alarm.id, ringingFor.alarm.snoozeMinutes, new Date());
      toast('Back in ' + ringingFor.alarm.snoozeMinutes + ' minutes.');
    }
    endRinging();
    drawAlarms();
  });

  // ============================================================== the ticker

  var lastMinute = -1;
  var lastArt = 0;

  function tick() {
    var now = new Date();

    $('headerClock').textContent = timeText(now) +
      (S.twentyFourHour ? '' : ' ' + meridiem(now).toLowerCase());

    if (current === 'timer' && timer.state !== R.IDLE) {
      if (timer.tick()) {
        startRinging('beep', 0);
        toast('Timer finished.');
      }
      drawTimer();
    }
    if (current === 'stopwatch' && watch.state === R.RUNNING) drawStopwatch();
    if (current === 'world' && now.getSeconds() % 10 === 0) drawWorld();

    if (!ringingFor) {
      var due = engine.due(now);
      if (due.length) {
        ring(due[0]);
      } else {
        var snoozed = engine.snoozedDue(now);
        if (snoozed.length) {
          var alarm = alarms.filter(function (a) { return a.id === snoozed[0]; })[0];
          if (alarm) {
            engine.clearSnooze(alarm.id);
            ring({ alarm: alarm, normalAt: now, targetAt: now,
                   early: false, minutesEarlier: 0 });
          } else {
            engine.clearSnooze(snoozed[0]);
          }
        }
      }
    }

    if (now.getMinutes() !== lastMinute) {
      lastMinute = now.getMinutes();
      engine.forgetOldFirings(now);
      if (R.tidyAlarms(alarms, now)) persist();
      if (current === 'alarm') drawAlarms();
      if (engine.shouldCheck(now)) refreshForecast();
    }

    if (S.animate && current === 'alarm' && Date.now() - lastArt > 900) {
      lastArt = Date.now();
      drawArt();
    }
  }

  /* A background tab gets throttled hard, so when it comes back the clock
   * may be minutes out. Redraw everything rather than trusting the ticker. */
  on(document, 'visibilitychange', function () {
    if (document.visibilityState !== 'visible') return;
    lastMinute = -1;
    drawAlarms();
    drawArt();
    tick();
  });

  // ==================================================================== boot

  buildTabs();
  applyTheme();
  go('alarm');
  drawAlarms();
  drawTimer();
  drawStopwatch();
  drawSettings();
  drawArt();

  $('locationNote').textContent = 'Forecast for ' + S.place.name +
    '. Change it in Settings.';

  window.setInterval(tick, 1000);
  tick();
  refreshForecast();

  if (!storageWorks || !readStore()) {
    /* Write once now so a visitor can tell straight away whether their
     * browser is keeping anything. */
    writeStore();
    if (!storageWorks) {
      toast('This browser will not save settings between visits.');
    }
  }

  /* Only the first click can start audio in most browsers, so take it. */
  on(document, 'click', function once() {
    unlockAudio();
    document.removeEventListener('click', once);
  });

  /* Let the project page drop this in an iframe without the frame-in-a-frame
   * look, and let it ask for a particular screen. */
  if (window.self !== window.top) document.body.classList.add('bare');
  var want = new URLSearchParams(window.location.search).get('screen');
  if (want && TABS.some(function (t) { return t[0] === want; })) go(want);
})();

package com.hobochocolate.weatherornot.core

import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import kotlin.math.abs
import kotlin.system.exitProcess

/**
 * The conformance suite: does the Kotlin agree with the Python?
 *
 * Every case in ParityVectors was run through the Python desktop app, which
 * is the reference implementation, and its answer recorded. This runs the
 * same cases through the Kotlin port and insists on the same answers. If
 * these pass, the Android build and the laptop will not quietly disagree
 * about whether it snowed.
 *
 * Deliberately no JUnit: a plain `main()` and a handful of assertions means
 * this runs with nothing but the Kotlin compiler, on any machine, with no
 * dependency resolution to go wrong. Wiring it to JUnit later is a few
 * lines if you want it in Android Studio's test runner.
 *
 *     ../run-parity.sh
 */
object ParityTest {

    private var checks = 0
    private val failures = ArrayList<String>()

    private fun check(label: String, expected: Any?, actual: Any?) {
        checks++
        if (expected != actual) {
            failures.add("$label\n      expected: $expected\n      actual:   $actual")
        }
    }

    private fun checkNear(
        label: String,
        expected: Double,
        actual: Double,
        tolerance: Double = 1e-5,
    ) {
        checks++
        if (abs(expected - actual) > tolerance) {
            failures.add(
                "$label\n      expected: $expected\n      actual:   $actual" +
                    "\n      off by:   ${abs(expected - actual)}"
            )
        }
    }

    /** Like [checkNear], but either side may legitimately be absent. */
    private fun checkNearOrNull(
        label: String,
        expected: Double?,
        actual: Double?,
        tolerance: Double = 1e-6,
    ) {
        checks++
        val agree = when {
            expected == null && actual == null -> true
            expected == null || actual == null -> false
            else -> abs(expected - actual) <= tolerance
        }
        if (!agree) {
            failures.add(
                "$label\n      expected: $expected\n      actual:   $actual")
        }
    }

    /**
     * LocalDateTime.toString() drops ":00" seconds; Python's isoformat here
     * always writes them. Compare through one explicit format rather than
     * letting a display convention look like a disagreement.
     */
    private val ISO_SECONDS: DateTimeFormatter =
        DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss")

    private fun stamp(moment: LocalDateTime?): String? =
        moment?.format(ISO_SECONDS)

    private fun utc(stamp: String): Instant =
        LocalDateTime.parse(stamp).toInstant(ZoneOffset.UTC)

    private fun local(stamp: String): LocalDateTime = LocalDateTime.parse(stamp)

    // -- the groups ----------------------------------------------------------

    private fun moon() {
        for (case in ParityVectors.moon) {
            val moment = utc(case.instant)
            checkNear("moon lit @ ${case.instant}", case.lit,
                Moon.illumination(moment))
            check("moon name @ ${case.instant}", case.name, Moon.name(moment))
            check("moon waxing @ ${case.instant}", case.waxing,
                Moon.isWaxing(moment))
        }
    }

    private fun decisions() {
        for (case in ParityVectors.decisions) {
            val samples = case.hours.map {
                Decide.HourSample(
                    time = local(it.time),
                    temperatureC = it.tempC,
                    precipitationMm = it.precipMm,
                    snowfallCm = it.snowCm,
                    snowDepthCm = it.depthCm,
                    weatherCode = it.code,
                )
            }
            val thresholds = Decide.Thresholds(
                snowCm = case.thresholds.snowCm,
                iceTriggersAlone = case.thresholds.iceAlone,
                wakeEarlyOnDataFailure = case.thresholds.wakeOnFailure,
                moderateBonusMinutes = case.thresholds.moderateBonus,
                heavyBonusMinutes = case.thresholds.heavyBonus,
            )
            val result = Decide.decide(
                samples, local(case.windowStart), local(case.windowEnd),
                thresholds, case.dataOk,
            )
            val where = "decide [${case.label}]"
            check("$where trigger", case.trigger, result.trigger)
            check("$where severity", case.severity, result.severity)
            check("$where extraMinutes", case.extraMinutes, result.extraMinutes)
            checkNear("$where totalSnowCm", case.totalSnowCm, result.totalSnowCm)
            checkNear("$where depthChangeCm", case.depthChangeCm,
                result.depthChangeCm)
            check("$where iceSeen", case.iceSeen, result.iceSeen)
            check("$where hoursConsidered", case.hoursConsidered,
                result.hoursConsidered)
        }
    }

    private fun alarms() {
        for (case in ParityVectors.alarms) {
            val alarm = Alarm(
                hour = case.hour,
                minute = case.minute,
                days = case.days,
                dates = case.dates,
                enabled = case.enabled,
                snowAware = case.snowAware,
                earlyOffsetMinutes = case.earlyOffset,
                snoozeMinutes = case.snooze,
            )
            val now = local(case.now)
            val where = "alarm [${case.label}]"
            check("$where next", case.next, stamp(alarm.nextOccurrence(now)))
            check("$where earliest", case.earliest, stamp(alarm.earliestPossible(now)))
            check("$where scheduleText", case.scheduleText, alarm.scheduleText())
            check("$where timeText", case.timeText,
                alarm.timeText() + " " + alarm.meridiem())
            check("$where snooze", case.snooze, alarm.snoozeMinutes)
        }
    }

    private fun engines() {
        for (case in ParityVectors.engines) {
            val settings = EngineSettings(
                snowThresholdInches = case.snowThresholdInches,
                scaleWithSeverity = case.scaleWithSeverity,
                windowStartHour = case.windowStartHour,
                checkLeadMinutes = case.checkLeadMinutes,
                missedAlarmGraceMinutes = case.graceMinutes,
            )
            val list = AlarmList(case.alarms.map {
                Alarm(
                    id = it.id,
                    label = it.label,
                    hour = it.hour,
                    minute = it.minute,
                    days = it.days,
                    snowAware = it.snowAware,
                    earlyOffsetMinutes = it.earlyOffset,
                )
            })
            val engine = Engine(settings, list)
            val now = local(case.now)
            val window = engine.forecastWindow(now)

            val where = "engine [${case.label}]"
            check("$where windowStart", case.windowStart, stamp(window?.first))
            check("$where windowEnd", case.windowEnd, stamp(window?.second))

            if (case.decisionSeverity != null && window != null) {
                engine.noteDecision(
                    Decide.Decision(
                        trigger = case.decisionTrigger,
                        severity = case.decisionSeverity,
                        extraMinutes = case.decisionExtra,
                        reasons = listOf("vector"),
                        headline = "vector",
                    ),
                    window,
                )
            }

            val targets = engine.targets(now)
            check("$where target count", case.targets.size, targets.size)
            case.targets.forEachIndexed { index, expected ->
                val actual = targets.getOrNull(index)
                check("$where target[$index] id", expected.id, actual?.alarm?.id)
                check("$where target[$index] normalAt", expected.normalAt,
                    stamp(actual?.normalAt))
                check("$where target[$index] targetAt", expected.targetAt,
                    stamp(actual?.targetAt))
                check("$where target[$index] early", expected.early, actual?.early)
            }
            check("$where statusLine", case.statusLine, engine.statusLine(now))
        }
    }

    /** The tones themselves, so the three builds sound alike. */
    private fun tones() {
        for (case in ParityVectors.tones) {
            val tone = Tones.BY_KEY[case.key]
            val where = "tone [${case.key}]"
            if (tone == null) {
                check("$where exists", true, false)
                continue
            }
            check("$where label", case.label, tone.label)
            check("$where note", case.note, tone.note)
            check("$where step count", case.steps, tone.pattern.size)
            checkNear("$where cycleSeconds", case.cycleSeconds, tone.cycleSeconds,
                1e-6)
            case.pattern.forEachIndexed { index, step ->
                val actual = tone.pattern.getOrNull(index)
                checkNear("$where step[$index] hz", step.hz,
                    actual?.first ?: -1.0, 1e-6)
                checkNear("$where step[$index] seconds", step.seconds,
                    actual?.second ?: -1.0, 1e-6)
            }
        }
        check("every tone in the vectors is in Tones.ORDER",
            ParityVectors.tones.size, Tones.ORDER.size)
        check("the default tone is one of them", true,
            Tones.BY_KEY.containsKey(Tones.DEFAULT_KEY))
    }

    /** Raw responses, decoded. Where a port goes wrong quietly. */
    private fun payloads() {
        for (case in ParityVectors.payloads) {
            val samples = OpenMeteo.samplesFrom(case.json)
            val where = "payload [${case.label}]"
            check("$where sample count", case.samples.size, samples.size)
            case.samples.forEachIndexed { index, expected ->
                val actual = samples.getOrNull(index)
                check("$where [$index] time", expected.time, stamp(actual?.time))
                checkNearOrNull("$where [$index] tempC", expected.tempC,
                    actual?.temperatureC)
                checkNearOrNull("$where [$index] precipMm", expected.precipMm,
                    actual?.precipitationMm)
                checkNearOrNull("$where [$index] snowCm", expected.snowCm,
                    actual?.snowfallCm)
                checkNearOrNull("$where [$index] depthCm", expected.depthCm,
                    actual?.snowDepthCm)
                check("$where [$index] code", expected.code, actual?.weatherCode)
            }
        }
    }

    /** Does it actually go off? */
    private fun ringing() {
        for (case in ParityVectors.ringing) {
            val settings = EngineSettings(
                snowThresholdInches = case.snowThresholdInches,
                scaleWithSeverity = case.scaleWithSeverity,
                windowStartHour = case.windowStartHour,
                checkLeadMinutes = case.checkLeadMinutes,
                missedAlarmGraceMinutes = case.graceMinutes,
            )
            val list = AlarmList(case.alarms.map {
                Alarm(id = it.id, label = it.label, hour = it.hour,
                    minute = it.minute, days = it.days, dates = it.dates,
                    enabled = it.enabled, snowAware = it.snowAware,
                    earlyOffsetMinutes = it.earlyOffset)
            })
            val engine = Engine(settings, list)

            if (case.decisionSeverity != null && case.decisionNotedAt != null) {
                val at = local(case.decisionNotedAt)
                engine.forecastWindow(at)?.let { window ->
                    engine.noteDecision(
                        Decide.Decision(
                            trigger = case.decisionTrigger,
                            severity = case.decisionSeverity,
                            extraMinutes = case.decisionExtra,
                            reasons = listOf("vector"), headline = "vector"),
                        window)
                }
            }

            for (step in case.steps) {
                val now = local(step.now)
                val ids = engine.due(now).map { it.alarm.id }
                check("ringing [${case.label}] @ ${step.now}",
                    step.dueIds.joinToString(","), ids.joinToString(","))
            }
        }
    }

    /**
     * The settings file. No Python counterpart - the desktop keeps its own
     * format - but it is the one thing in the app that must survive an
     * upgrade, and the usual way to learn it didn't is from somebody whose
     * alarms are gone.
     */
    private fun store() {
        // A full round trip has to come back identical.
        val original = AppState(
            settings = AppSettings(
                engine = EngineSettings(
                    snowThresholdInches = 0.75,
                    iceTriggersAlone = false,
                    scaleWithSeverity = false,
                    wakeEarlyOnDataFailure = true,
                    windowStartHour = 21,
                    checkLeadMinutes = 150,
                    recheckEveryMinutes = 30,
                    missedAlarmGraceMinutes = 20,
                ),
                place = Place("Laurel, Montana", 45.6721, -108.7707,
                    "America/Denver"),
                cities = listOf(City("Oahu", "Pacific/Honolulu"),
                    City("Reykjav\u00edk", "Atlantic/Reykjavik")),
                theme = "light",
                units = "metric",
                twentyFourHour = true,
                animate = false,
                volume = 45,
                fadeSeconds = 30,
                vibrate = false,
            ),
            alarms = listOf(
                Alarm(id = "aaa", label = "Work", hour = 6, minute = 30,
                    days = listOf(0, 1, 2, 3, 4), dates = listOf("2026-12-24"),
                    earlyOffsetMinutes = 45, snoozeMinutes = 10,
                    sound = "bells"),
                Alarm(id = "bbb", label = "Gym \"early\"", hour = 5, minute = 0,
                    days = listOf(1, 3), enabled = false, snowAware = false),
            ),
        )
        val text = Store.encode(original)
        val back = Store.decode(text)

        check("store round trip, settings", original.settings, back.settings)
        check("store round trip, alarm count", original.alarms.size, back.alarms.size)
        original.alarms.forEachIndexed { index, alarm ->
            check("store round trip, alarm[$index]", alarm, back.alarms[index])
        }
        check("encoding twice gives the same text", text, Store.encode(back))
        check("a quote in a label survives", "Gym \"early\"",
            back.alarms[1].label)

        // Rubbish in must not cost anybody their alarms. Compare the
        // settings and the shape rather than the whole state: a default
        // AppState mints a fresh alarm id every time it is built, so two
        // of them are never equal and never should be.
        for ((what, decoded) in listOf(
            "empty text" to Store.decode(""),
            "broken JSON" to Store.decode("{oh no"),
            "null" to Store.decode(null),
        )) {
            check("$what gives the default settings",
                AppSettings(), decoded.settings)
            check("$what keeps one default alarm", 1, decoded.alarms.size)
            check("$what default alarm is 6:30", "6:30",
                "${decoded.alarms[0].hour}:${decoded.alarms[0].minute}")
            check("$what default alarm has a non-blank id", true,
                decoded.alarms[0].id.isNotBlank())
        }

        // Half a file: keep what parsed, default the rest.
        val partial = Store.decode("""{"theme":"light","volume":10}""")
        check("partial file keeps what it had, theme", "light",
            partial.settings.theme)
        check("partial file keeps what it had, volume", 10,
            partial.settings.volume)
        check("partial file defaults the rest", AppSettings().units,
            partial.settings.units)
        check("partial file keeps the default alarm", 1, partial.alarms.size)

        // Values outside what the screens can produce get clamped, not kept.
        val silly = Store.decode(
            """{"volume":5000,"fadeSeconds":7,"theme":"neon",""" +
            """"engine":{"snowThresholdInches":-4,"windowStartHour":99},""" +
            """"alarms":[{"id":"x","hour":47,"minute":-3,"days":[0,9,3,3],""" +
            """"snoozeMinutes":9,"sound":"airhorn"}]}"""
        )
        check("volume is clamped", 100, silly.settings.volume)
        check("an unknown theme falls back", "dark", silly.settings.theme)
        check("fade snaps to a real choice", 0, silly.settings.fadeSeconds)
        check("a negative threshold is clamped", 0.05,
            silly.settings.engine.snowThresholdInches)
        check("a silly window hour is clamped", 23,
            silly.settings.engine.windowStartHour)
        check("an out-of-range hour is clamped", 23, silly.alarms[0].hour)
        check("a negative minute is clamped", 0, silly.alarms[0].minute)
        check("bad weekdays are dropped and sorted", listOf(0, 3),
            silly.alarms[0].days)
        check("snooze snaps to a real choice", 10, silly.alarms[0].snoozeMinutes)
        check("an unknown sound falls back", Tones.DEFAULT_KEY,
            silly.alarms[0].sound)

        // Removing every city is a real choice; a missing key is not.
        check("no cities key means the defaults",
            AppSettings.DEFAULT_CITIES.size, Store.decode("{}").settings.cities.size)
        check("an empty cities list is respected", 0,
            Store.decode("""{"cities":[]}""").settings.cities.size)

        // Two alarms with one id would collide in the pending-intent table.
        val clashing = Store.decode(
            """{"alarms":[{"id":"same","hour":6},{"id":"same","hour":7}]}""")
        check("a duplicate id is replaced", 2, clashing.alarms.size)
        check("...and the two ids differ", true,
            clashing.alarms[0].id != clashing.alarms[1].id)

        // The writer must never emit something it cannot read back.
        val odd = AppState(settings = AppSettings(
            place = Place("Tab\there\nand \\ slash", 0.0, 0.0, "UTC")))
        check("control characters survive the round trip",
            odd.settings.place.name,
            Store.decode(Store.encode(odd)).settings.place.name)
        check("NaN is never written", true,
            !JsonText.number(Double.NaN).contains("NaN"))
        check("infinity is never written", true,
            !JsonText.number(Double.POSITIVE_INFINITY).contains("Inf"))
    }

    /** What the Android layer will be told to schedule. */
    private fun planner() {
        fun engineWith(vararg alarms: Alarm, settings: EngineSettings =
            EngineSettings(windowStartHour = 20, checkLeadMinutes = 120)) =
            Engine(settings, AlarmList(alarms.toList()))

        val work = Alarm(id = "work", label = "Work", hour = 6, minute = 30,
            days = listOf(0, 1, 2, 3, 4), snowAware = true,
            earlyOffsetMinutes = 30)

        // Thursday, small hours: the check has not come round yet.
        val engine = engineWith(work.copy())
        val night = LocalDateTime.of(2026, 12, 17, 1, 0)
        val plan = Planner.plan(engine, night)
        check("plan rings at the normal time", "2026-12-17T06:30:00",
            stamp(plan.ringAt))
        check("plan names the alarm", "work", plan.ringAlarmId)
        check("plan is not early yet", false, plan.ringIsEarly)
        // The lead is counted back from the earliest the alarm could ring,
        // not from the alarm: 6:30 less 30 early and 20 of severity bonus
        // is 5:40, less the 120-minute lead is 3:40.
        check("plan has a check", "2026-12-17T03:40:00", stamp(plan.checkAt))
        check("plan has work to do", true, plan.hasWork)

        // Once a snow decision is in, the ring moves earlier.
        val snowy = engineWith(work.copy())
        val window = snowy.forecastWindow(night)!!
        snowy.noteDecision(
            Decide.Decision(trigger = true, severity = "heavy",
                extraMinutes = 20, reasons = listOf("vector"),
                headline = "vector"), window)
        val snowPlan = Planner.plan(snowy, night)
        check("a snow day rings early", "2026-12-17T05:40:00",
            stamp(snowPlan.ringAt))
        check("...and says so", true, snowPlan.ringIsEarly)

        // Inside the grace period, the plan says ring now rather than
        // scheduling the next one - the reboot-at-6:35 case.
        val late = engineWith(work.copy())
        val justAfter = LocalDateTime.of(2026, 12, 17, 6, 35)
        val latePlan = Planner.plan(late, justAfter)
        check("a missed alarm is due now", "work", latePlan.dueNowAlarmId)

        // Past the grace period it is simply the next one.
        val missed = engineWith(work.copy())
        val wellAfter = LocalDateTime.of(2026, 12, 17, 9, 0)
        val missedPlan = Planner.plan(missed, wellAfter)
        check("past the grace period, nothing is due", null,
            missedPlan.dueNowAlarmId)
        check("...and the next day is planned", "2026-12-18T06:30:00",
            stamp(missedPlan.ringAt))

        // A snooze beats the next alarm when it lands sooner.
        //
        // markFired has to be given the target that due() returned, not
        // one from targets(): targets() looks forward, so at 6:31 it hands
        // back *tomorrow's* 6:30 and marking that leaves this morning's
        // still ringing.
        val snoozing = engineWith(work.copy())
        val morning = LocalDateTime.of(2026, 12, 17, 6, 31)
        snoozing.markFired(snoozing.due(morning).first())
        snoozing.snooze("work", 10, morning)
        val snoozePlan = Planner.plan(snoozing, morning)
        check("a snooze is the next ring", "2026-12-17T06:41:00",
            stamp(snoozePlan.ringAt))
        check("...and is marked as one", true, snoozePlan.ringIsSnooze)

        // A snooze whose moment has arrived is due now.
        val snoozeUp = engineWith(work.copy())
        snoozeUp.markFired(snoozeUp.due(morning).first())
        snoozeUp.snooze("work", 10, morning)
        val upPlan = Planner.plan(snoozeUp, morning.plusMinutes(11))
        check("an elapsed snooze is due now", "work", upPlan.dueNowAlarmId)
        check("...and is marked as a snooze", true, upPlan.ringIsSnooze)

        // No alarms at all: nothing to hold a slot for.
        val idle = Planner.plan(engineWith(), night)
        check("no alarms means no work", false, idle.hasWork)
        check("no alarms means no ring", null, idle.ringAt)
        check("no alarms means no check", null, idle.checkAt)

        // A dated alarm months out should not hold an exact-alarm slot.
        val distant = engineWith(Alarm(id = "spring", hour = 4, minute = 0,
            days = emptyList(), dates = listOf("2027-03-01")))
        val distantPlan = Planner.plan(distant, night)
        check("a distant alarm is left for later", null, distantPlan.ringAt)

        // A fixed alarm never moves, whatever the forecast says.
        val fixed = engineWith(Alarm(id = "gym", label = "Gym", hour = 5,
            minute = 0, days = listOf(0, 1, 2, 3, 4), snowAware = false))
        val fixedWindow = fixed.forecastWindow(night)
        check("a fixed alarm gives no forecast window", null, fixedWindow)
        val fixedPlan = Planner.plan(fixed, night)
        check("a fixed alarm still rings", "2026-12-17T05:00:00",
            stamp(fixedPlan.ringAt))
        check("...with no check scheduled", null, fixedPlan.checkAt)
    }

    private fun durations() {
        for (case in ParityVectors.durations) {
            check(
                "formatDuration(${case.seconds}, tenths=${case.tenths})",
                case.text, formatDuration(case.seconds, case.tenths),
            )
        }
    }

    private fun countdown() {
        var now = 0.0
        val timer = Countdown(60.0) { now }
        for (step in ParityVectors.countdown) {
            when (step.action) {
                "advance" -> now += step.amount
                "start" -> timer.start()
                "pause" -> timer.pause()
                "resume" -> timer.resume()
                "add" -> timer.add(step.amount)
            }
            val fired = timer.tick()
            val where = "countdown after ${step.action}(${step.amount})"
            checkNear("$where remaining", step.remaining, timer.remaining(), 1e-6)
            check("$where state", step.state, timer.state)
            check("$where fired", step.fired, fired)
            checkNear("$where progress", step.progress, timer.progress(), 1e-6)
        }
    }

    private fun stopwatch() {
        var now = 0.0
        val watch = Stopwatch { now }
        watch.start()
        val lapCases = ParityVectors.stopwatch.dropLast(1)
        for (case in lapCases) {
            now += case.advance
            val length = watch.lap()
            checkNear("stopwatch lap after ${case.advance}s",
                case.a ?: 0.0, length ?: -1.0, 1e-6)
            checkNear("stopwatch elapsed after ${case.advance}s",
                case.b ?: 0.0, watch.elapsed(), 1e-6)
        }
        val summary = ParityVectors.stopwatch.last()
        val (best, worst) = watch.bestAndWorst()
        check("stopwatch fastest lap", summary.a?.toInt(), best)
        check("stopwatch slowest lap", summary.b?.toInt(), worst)
    }

    /**
     * Not parity - things the Python has no equivalent for, or that depend
     * on a zone the Python test run happened to be in.
     */
    private fun kotlinOnly() {
        val denver = ZoneId.of("America/Denver")
        val moment = LocalDateTime.of(2026, 12, 10, 3, 14)
            .atZone(denver).toInstant()

        val london = WorldClock("Europe/London")
        check("London is available", true, london.available)
        check("London time", "10:14", london.timeText(moment))
        check("London meridiem", "AM", london.meridiem(moment))
        check("London offset", "Today, +7HRS", london.offsetText(moment, denver))

        val tokyo = WorldClock("Asia/Tokyo")
        check("Tokyo time", "7:14", tokyo.timeText(moment))
        check("Tokyo meridiem", "PM", tokyo.meridiem(moment))
        check("Tokyo offset", "Today, +16HRS", tokyo.offsetText(moment, denver))

        val home = WorldClock("America/Denver")
        check("Denver offset", "Today, same time", home.offsetText(moment, denver))

        val nonsense = WorldClock("Mars/Olympus")
        check("unknown zone is handled", false, nonsense.available)
        check("unknown zone time", "--:--", nonsense.timeText(moment))

        check("city lookup", "Tokyo", cityName("Asia/Tokyo"))
        check("city search", listOf("Paris" to "Europe/Paris"),
            searchCities("paris"))

        check("tone count", 5, Tones.ORDER.size)
        check("unknown tone falls back", "Chime", Tones.label("banjo"))
        check("fade labels", listOf("Off", "15s", "30s", "60s"),
            Tones.FADE_CHOICES.map { Tones.fadeLabel(it) })
        // The fade must end at full volume and start near the floor.
        checkNear("fade starts quiet", 0.6 * Tones.FADE_FLOOR,
            Tones.fadeVolume(0.6, 0.0), 1e-9)
        checkNear("fade ends full", 0.6, Tones.fadeVolume(0.6, 1.0), 1e-9)

        check("snooze choices", listOf(1, 5, 10, 30), SNOOZE_CHOICES)
        check("snooze snaps 9", 10, nearestSnooze(9))
        check("snooze snaps 7", 5, nearestSnooze(7))

        // Unit normalisation: the provider tells us what it used.
        checkNear("metres to cm", 600.0, Units.toCm(6.0, "m") ?: 0.0, 1e-9)
        checkNear("inches to cm", 2.54, Units.toCm(1.0, "inch") ?: 0.0, 1e-9)
        checkNear("fahrenheit to celsius", 0.0,
            Units.toCelsius(32.0, "°F") ?: -1.0, 1e-9)
        checkNear("celsius stays", 5.0, Units.toCelsius(5.0, "°C") ?: -1.0, 1e-9)
        checkNear("mph to kph", 1.609344,
            Units.toKph(1.0, "mph") ?: 0.0, 1e-4)

        // A short column must not shift the series out of step.
        val payload = HourlyPayload(
            times = listOf("2026-12-10T00:00", "2026-12-10T01:00",
                "2026-12-10T02:00"),
            temperatureC = listOf(-4.0, -5.0),
            snowfall = listOf(1.0),
            units = mapOf("snowfall" to "cm", "temperature_2m" to "°C"),
        )
        val samples = OpenMeteo.toSamples(payload)
        check("payload length", 3, samples.size)
        check("third hour temp is null", null, samples[2].temperatureC)
        checkNear("first hour snow", 1.0, samples[0].snowfallCm ?: -1.0, 1e-9)

        // fetchSpan: the request must always reach the window, whatever
        // the hour. Fixed 18/18 failed this after about 8am.
        val window = Pair(
            LocalDateTime.of(2026, 12, 11, 20, 0),
            LocalDateTime.of(2026, 12, 12, 5, 40),
        )
        for (hour in 0..23) {
            val at = LocalDateTime.of(2026, 12, 11, hour, 11)
            if (!window.second.isAfter(at)) continue
            val (_, ahead) = fetchSpan(window, at)
            check(
                "fetchSpan reaches the window end at ${hour}:11", true,
                !at.plusHours(ahead.toLong()).isBefore(window.second),
            )
        }
        val (farPast, farAhead) = fetchSpan(
            Pair(LocalDateTime.of(2026, 1, 1, 20, 0),
                LocalDateTime.of(2027, 1, 1, 5, 40)),
            LocalDateTime.of(2026, 6, 1, 12, 0),
        )
        check("fetchSpan clamps past", 48, farPast)
        check("fetchSpan clamps ahead", 48, farAhead)

        check("moon outline is null at new", null,
            Moon.outline(0f, 0f, 10f, 0.0, true))
        val quarter = Moon.outline(0f, 0f, 10f, 0.5, true)!!
        checkNear("quarter is a half disc",
            0.0, quarter.minOf { it.first }.toDouble(), 0.01)
        val waning = Moon.outline(0f, 0f, 10f, 0.25, false)!!
        check("waning is lit on the left", true,
            waning.minOf { it.first } < -9f)
    }

    // -- runner -----------------------------------------------------------------

    @JvmStatic
    fun main(args: Array<String>) {
        val groups = listOf<Pair<String, () -> Unit>>(
            "moon" to ::moon,
            "decisions" to ::decisions,
            "alarms" to ::alarms,
            "engine" to ::engines,
            "durations" to ::durations,
            "countdown" to ::countdown,
            "stopwatch" to ::stopwatch,
            "ringing" to ::ringing,
            "tones" to ::tones,
            "payloads" to ::payloads,
            "store" to ::store,
            "planner" to ::planner,
            "kotlin-only" to ::kotlinOnly,
        )

        println("Weather Or Not - Kotlin conformance against the Python reference")
        println("-".repeat(66))
        for ((name, run) in groups) {
            val before = failures.size
            val checksBefore = checks
            run()
            val failed = failures.size - before
            val ran = checks - checksBefore
            val mark = if (failed == 0) "ok  " else "FAIL"
            println(String.format("  %-12s %4d checks  %s", name, ran, mark))
        }
        println("-".repeat(66))

        if (failures.isEmpty()) {
            println("$checks checks passed - the Kotlin agrees with the Python.")
            exitProcess(0)
        }

        println("${failures.size} of $checks checks FAILED:\n")
        failures.take(40).forEach { println("  - $it\n") }
        if (failures.size > 40) {
            println("  ... and ${failures.size - 40} more")
        }
        exitProcess(1)
    }
}

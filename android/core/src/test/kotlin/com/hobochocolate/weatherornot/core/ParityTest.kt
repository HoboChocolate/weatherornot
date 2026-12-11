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

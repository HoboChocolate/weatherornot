package com.hobochocolate.weatherornot.core

import java.time.Duration
import java.time.LocalDateTime
import java.time.LocalTime
import java.util.Locale
import kotlin.math.roundToInt

/**
 * The bit that decides what rings and when - a port of
 * `desktop/core/engine.py`.
 *
 * Lives apart from the interface so it can be tested against a fixed clock.
 * The app's job is to call it and do as it's told.
 *
 * One forecast serves every snow-aware alarm: the weather doesn't differ
 * between your 6:30 and your partner's 7:00, so the window runs from the
 * evening before to the earliest moment any snow-aware alarm could ring.
 */

/** Only the settings the engine actually reads. */
data class EngineSettings(
    val snowThresholdInches: Double = 0.4,
    val iceTriggersAlone: Boolean = true,
    val scaleWithSeverity: Boolean = true,
    val wakeEarlyOnDataFailure: Boolean = false,
    val windowStartHour: Int = 20,
    val checkLeadMinutes: Int = 120,
    val recheckEveryMinutes: Int = 20,
    val missedAlarmGraceMinutes: Int = 45,
)

fun thresholdsFrom(settings: EngineSettings): Decide.Thresholds =
    Decide.Thresholds(
        snowCm = maxOf(0.05, settings.snowThresholdInches * Decide.CM_PER_INCH),
        iceTriggersAlone = settings.iceTriggersAlone,
        wakeEarlyOnDataFailure = settings.wakeEarlyOnDataFailure,
        moderateBonusMinutes = if (settings.scaleWithSeverity) 10 else 0,
        heavyBonusMinutes = if (settings.scaleWithSeverity) 20 else 0,
    )

/** One alarm and the moment it will actually ring. */
data class Target(
    val alarm: Alarm,
    val normalAt: LocalDateTime,
    val targetAt: LocalDateTime,
    val early: Boolean = false,
    val extraMinutes: Int = 0,
) {
    val minutesEarlier: Int
        get() = (Duration.between(targetAt, normalAt).seconds / 60.0).roundToInt()
}

class Engine(
    var settings: EngineSettings,
    var alarms: AlarmList,
) {
    var decision: Decide.Decision? = null
        private set
    var decisionWindow: Pair<LocalDateTime, LocalDateTime>? = null
        private set
    var lastCheckAt: LocalDateTime? = null
        private set
    var checking: Boolean = false
        private set

    private val fired = HashMap<String, LocalDateTime>()
    private val snoozes = HashMap<String, LocalDateTime>()

    /** Forget the current forecast - thresholds or alarms changed. */
    fun invalidate() {
        decision = null
        decisionWindow = null
        lastCheckAt = null
    }

    fun maxBonus(): Int = if (settings.scaleWithSeverity) 20 else 0

    // -- what rings when ---------------------------------------------------

    fun targetFor(alarm: Alarm, now: LocalDateTime): Target? {
        val normalAt = alarm.nextOccurrence(now) ?: return null
        var targetAt = normalAt
        var early = false
        var extra = 0
        if (alarm.snowAware && decisionApplies(normalAt)) {
            val current = decision
            if (current != null && current.trigger) {
                extra = current.extraMinutes
                targetAt = normalAt.minusMinutes(
                    (alarm.earlyOffsetMinutes + extra).toLong())
                early = true
            }
        }
        return Target(alarm, normalAt, targetAt, early, extra)
    }

    fun targets(now: LocalDateTime): List<Target> =
        alarms.enabledAlarms()
            .mapNotNull { targetFor(it, now) }
            .sortedBy { it.targetAt }

    fun soonest(now: LocalDateTime): Target? = targets(now).firstOrNull()

    // -- the forecast window -------------------------------------------------

    /** (start, end) of the overnight stretch we judge, or null. */
    fun forecastWindow(now: LocalDateTime): Pair<LocalDateTime, LocalDateTime>? {
        var earliest: LocalDateTime? = null
        for (alarm in alarms.snowAwareAlarms()) {
            val moment = alarm.nextOccurrence(now) ?: continue
            val candidate = moment.minusMinutes(
                (alarm.earlyOffsetMinutes + maxBonus()).toLong())
            if (earliest == null || candidate.isBefore(earliest)) {
                earliest = candidate
            }
        }
        val end = earliest ?: return null
        var start = LocalDateTime.of(
            end.toLocalDate().minusDays(1),
            LocalTime.of(settings.windowStartHour.coerceIn(0, 23), 0),
        )
        // An alarm later the same day (an afternoon nap alarm, say) would
        // otherwise get a window starting 30-odd hours back.
        if (Duration.between(start, end) > Duration.ofHours(26)) {
            start = end.minusHours(14)
        }
        return Pair(start, end)
    }

    fun firstCheckAt(now: LocalDateTime): LocalDateTime? {
        val window = forecastWindow(now) ?: return null
        return window.second.minusMinutes(
            maxOf(5, settings.checkLeadMinutes).toLong())
    }

    /** Is the forecast we hold the right one for this alarm? */
    private fun decisionApplies(normalAt: LocalDateTime): Boolean {
        val window = decisionWindow ?: return false
        if (decision == null) return false
        val gap = Duration.between(window.second, normalAt)
        return !gap.isNegative && gap <= Duration.ofHours(18)
    }

    fun shouldCheck(now: LocalDateTime): Boolean {
        if (checking) return false
        val window = forecastWindow(now) ?: return false
        val first = firstCheckAt(now) ?: return false
        if (now.isBefore(first) || !now.isBefore(window.second)) return false
        if (decisionWindow != window) return true
        val last = lastCheckAt ?: return true
        return Duration.between(last, now) >=
            Duration.ofMinutes(maxOf(5, settings.recheckEveryMinutes).toLong())
    }

    fun noteCheckStarted(now: LocalDateTime) {
        checking = true
        lastCheckAt = now
    }

    fun noteDecision(
        result: Decide.Decision,
        window: Pair<LocalDateTime, LocalDateTime>,
    ) {
        checking = false
        decision = result
        decisionWindow = window
    }

    // -- ringing ---------------------------------------------------------------

    /** Alarms that should be ringing right now. */
    /**
     * Alarms that should be ringing right now.
     *
     * Note the look-back. [Alarm.nextOccurrence] only ever returns a
     * moment strictly in the future, so a target even a fraction of a
     * second old is invisible to it. Asking for targets as of
     * `now - grace` is what lets this see an alarm whose time has just
     * arrived, or arrived while the phone was dozing.
     *
     * Without that, the only alarms that ever rang were snow-aware ones on
     * a snow morning - those have a targetAt pushed earlier than
     * nextOccurrence, so they sat in a real window. A plain alarm's
     * targetAt *is* nextOccurrence, which is always in the future, so it
     * was never due at any moment whatsoever.
     */
    fun due(now: LocalDateTime): List<Target> {
        val grace = Duration.ofMinutes(
            maxOf(1, settings.missedAlarmGraceMinutes).toLong())
        // One second past the grace, because nextOccurrence wants a moment
        // strictly after the one it is given: looking back exactly `grace`
        // would make the inclusive upper bound below unreachable.
        return targets(now.minus(grace).minusSeconds(1)).filter { target ->
            if (fired[target.alarm.id] == target.targetAt) {
                false
            } else {
                !now.isBefore(target.targetAt) &&
                    !now.isAfter(target.targetAt.plus(grace))
            }
        }
    }

    fun snoozedDue(now: LocalDateTime): List<String> =
        snoozes.filter { !now.isBefore(it.value) }.keys.toList().sorted()

    fun markFired(target: Target) {
        fired[target.alarm.id] = target.targetAt
        snoozes.remove(target.alarm.id)
    }

    fun snooze(alarmId: String, minutes: Int, now: LocalDateTime): LocalDateTime {
        val moment = now.plusMinutes(maxOf(1, minutes).toLong())
        snoozes[alarmId] = moment
        return moment
    }

    fun clearSnooze(alarmId: String) {
        snoozes.remove(alarmId)
    }

    fun snoozeUntil(alarmId: String): LocalDateTime? = snoozes[alarmId]

    // -- saving and restoring ------------------------------------------
    //
    // On a phone the process between the forecast check and the alarm is
    // gone, so this state has to go to disk. See EngineState, which owns
    // the format; these are only the doors in and out.

    fun firedSnapshot(): Map<String, LocalDateTime> = HashMap(fired)

    fun snoozeSnapshot(): Map<String, LocalDateTime> = HashMap(snoozes)

    fun restoreFired(values: Map<String, LocalDateTime>) {
        fired.clear()
        fired.putAll(values)
    }

    fun restoreSnoozes(values: Map<String, LocalDateTime>) {
        snoozes.clear()
        snoozes.putAll(values)
    }

    fun restoreLastCheckAt(moment: LocalDateTime) {
        lastCheckAt = moment
    }

    /** Housekeeping so the fired map can't grow forever. */
    fun forgetOldFirings(now: LocalDateTime) {
        val cutoff = now.minusDays(2)
        fired.entries.removeAll { it.value.isBefore(cutoff) }
    }

    // -- a sentence for the status line -----------------------------------------

    fun statusLine(now: LocalDateTime): String {
        if (alarms.enabledAlarms().isEmpty()) return "No alarms set"

        // The weather line is about the soonest alarm that actually cares.
        val snowTarget = targets(now).firstOrNull { it.alarm.snowAware }
            ?: return "Snow checks off for every alarm"

        val current = decision
        if (current != null && decisionApplies(snowTarget.normalAt)) {
            if (current.trigger) {
                return String.format(
                    Locale.US, "Snow day - %s rings %d min early",
                    snowTarget.alarm.label, snowTarget.minutesEarlier)
            }
            if (!current.dataOk) return "Forecast unavailable - normal alarm stands"
            return "Clear overnight - normal alarm"
        }

        val first = firstCheckAt(now)
        if (first != null && now.isBefore(first)) {
            return "Forecast check at ${clockText(first)}"
        }
        return "Checking the forecast"
    }
}

/**
 * How many hours of forecast to ask for, either side of now.
 *
 * A fixed "18 back, 18 forward" is fine at 4am and wrong at 9am: the
 * overnight window for tomorrow's alarm then ends beyond the data, and the
 * rules get asked to judge hours nobody fetched. So size the request from
 * the window itself, with an hour's slack at each end, clamped to what the
 * provider will serve.
 */
fun fetchSpan(
    window: Pair<LocalDateTime, LocalDateTime>,
    now: LocalDateTime,
    minimum: Int = 6,
    maximum: Int = 48,
): Pair<Int, Int> {
    val past = (Duration.between(window.first, now).toHours() + 2).toInt()
    val ahead = (Duration.between(now, window.second).toHours() + 2).toInt()
    return Pair(
        past.coerceIn(minimum, maximum),
        ahead.coerceIn(minimum, maximum),
    )
}

internal fun clockText(moment: LocalDateTime): String {
    val hour = if (moment.hour % 12 == 0) 12 else moment.hour % 12
    val half = if (moment.hour < 12) "am" else "pm"
    return String.format(Locale.US, "%d:%02d %s", hour, moment.minute, half)
}

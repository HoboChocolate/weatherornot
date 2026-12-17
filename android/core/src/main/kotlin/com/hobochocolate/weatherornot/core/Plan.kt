package com.hobochocolate.weatherornot.core

import java.time.Duration
import java.time.LocalDateTime

/**
 * What the platform should be told to do next.
 *
 * Android's AlarmManager holds one pending intent per request code, so the
 * app has to decide, every time anything changes, exactly which moments it
 * wants to be woken at. Working that out from the engine is arithmetic
 * with several edge cases in it - a snooze that lands before the next
 * alarm, an alarm already inside its grace period after a reboot, a window
 * whose check time has already gone by - and arithmetic with edge cases
 * belongs where it can be tested.
 *
 * So the Android layer does not reason about any of this. It asks for a
 * [SchedulePlan] and sets exactly the alarms the plan names.
 */
data class SchedulePlan(
    /** When to wake the user, and which alarm it is. */
    val ringAt: LocalDateTime? = null,
    val ringAlarmId: String? = null,
    /** True when that moment is a snooze coming back, not the alarm itself. */
    val ringIsSnooze: Boolean = false,
    /** True when the forecast has already moved this one earlier. */
    val ringIsEarly: Boolean = false,

    /** When to go and look at the forecast, if at all. */
    val checkAt: LocalDateTime? = null,

    /**
     * Something is due right now and the app should ring before doing
     * anything else - a missed alarm found after a reboot, say.
     */
    val dueNowAlarmId: String? = null,

    /** One line for the log and for the settings screen. */
    val reason: String = "",
) {
    val hasWork: Boolean
        get() = ringAt != null || checkAt != null || dueNowAlarmId != null

    /** Minutes from [now] until the next thing happens, for logging. */
    fun minutesUntilRing(now: LocalDateTime): Long? = ringAt?.let {
        Duration.between(now, it).toMinutes()
    }
}

object Planner {

    /**
     * Work out the next ring and the next forecast check.
     *
     * [horizonDays] stops a plan being made for an alarm weeks away - a
     * single dated alarm next March should not hold an exact alarm slot
     * all winter. The app re-plans whenever anything changes and at least
     * daily, so a nearer horizon costs nothing.
     */
    fun plan(engine: Engine, now: LocalDateTime, horizonDays: Long = 3):
        SchedulePlan {

        // Anything already due takes precedence: after a reboot or a doze
        // the app may be starting up inside an alarm's grace period, and
        // scheduling a future alarm while ignoring that would mean the
        // user simply never got woken.
        val due = engine.due(now).firstOrNull()
        if (due != null) {
            return SchedulePlan(
                dueNowAlarmId = due.alarm.id,
                ringAt = due.targetAt,
                ringAlarmId = due.alarm.id,
                ringIsEarly = due.early,
                reason = "${due.alarm.label} is due now",
            )
        }
        val snoozeDue = engine.snoozedDue(now).firstOrNull()
        if (snoozeDue != null) {
            return SchedulePlan(
                dueNowAlarmId = snoozeDue,
                ringAt = now,
                ringAlarmId = snoozeDue,
                ringIsSnooze = true,
                reason = "a snooze is up",
            )
        }

        // The soonest of: the next alarm, and any snooze still counting.
        val target = engine.soonest(now)
        var ringAt = target?.targetAt
        var ringId = target?.alarm.let { it?.id }
        var isSnooze = false
        var isEarly = target?.early ?: false

        for (alarm in engine.alarms) {
            val until = engine.snoozeUntil(alarm.id) ?: continue
            if (until.isAfter(now) && (ringAt == null || until.isBefore(ringAt))) {
                ringAt = until
                ringId = alarm.id
                isSnooze = true
                isEarly = false
            }
        }

        val horizon = now.plusDays(horizonDays)
        if (ringAt != null && ringAt.isAfter(horizon) && !isSnooze) {
            // Too far out to hold a slot for; re-plan nearer the time.
            ringAt = null
            ringId = null
            isEarly = false
        }

        // The forecast check. If its moment has already passed but the
        // window is still open, check straight away rather than waiting
        // for the next window - that is the reboot-at-4am case.
        val window = engine.forecastWindow(now)
        val first = engine.firstCheckAt(now)
        var checkAt: LocalDateTime? = null
        if (window != null && first != null && now.isBefore(window.second)) {
            checkAt = when {
                now.isBefore(first) -> first
                engine.shouldCheck(now) -> now
                else -> {
                    val last = engine.lastCheckAt
                    val gap = maxOf(5, engine.settings.recheckEveryMinutes).toLong()
                    val next = (last ?: now).plusMinutes(gap)
                    if (next.isBefore(window.second)) next else null
                }
            }
            if (checkAt != null && checkAt.isAfter(horizon)) checkAt = null
        }

        val reason = when {
            ringAt == null && checkAt == null -> "nothing to schedule"
            ringAt == null -> "forecast check only"
            isSnooze -> "snooze, then nothing until the next alarm"
            isEarly -> "snow day - ringing early"
            else -> "normal alarm"
        }

        return SchedulePlan(
            ringAt = ringAt,
            ringAlarmId = ringId,
            ringIsSnooze = isSnooze,
            ringIsEarly = isEarly,
            checkAt = checkAt,
            reason = reason,
        )
    }
}

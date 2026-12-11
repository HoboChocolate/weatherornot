package com.hobochocolate.weatherornot.core

import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.format.TextStyle
import java.util.Locale
import java.util.UUID
import kotlin.math.abs

/**
 * Several alarms, each with its own schedule - a port of
 * `desktop/core/alarms.py`.
 *
 * Two ways to schedule one, and they add together:
 *  - repeat days: "every Mon-Fri", the usual weekly pattern
 *  - exact dates: picked off the calendar, for one-offs like an airport run
 *
 * An alarm with neither is a plain one-shot: it rings at the next
 * occurrence of its clock time and then switches itself off.
 *
 * Every function takes `now`, which is what makes it testable and what
 * keeps it free of platform clocks.
 */

val DAY_NAMES = listOf("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
val WEEKDAYS = listOf(0, 1, 2, 3, 4)
val WEEKEND = listOf(5, 6)

/**
 * Snooze is a fixed set rather than a free number. Nobody wants a 7-minute
 * snooze, and four clear choices are one tap instead of a fiddly slider.
 */
val SNOOZE_CHOICES = listOf(1, 5, 10, 30)
const val DEFAULT_SNOOZE = 5

/** The tone key; Tones owns the catalogue and falls back on its own. */
const val DEFAULT_SOUND = "chime"

/** Snap any stored value to the nearest offered choice. */
fun nearestSnooze(minutes: Int): Int =
    SNOOZE_CHOICES.minWithOrNull(
        compareBy<Int>({ abs(it - minutes) }, { it })
    ) ?: DEFAULT_SNOOZE

fun newAlarmId(): String = UUID.randomUUID().toString().replace("-", "").take(12)

data class Alarm(
    var id: String = newAlarmId(),
    var label: String = "Alarm",
    var hour: Int = 6,
    var minute: Int = 30,
    var days: List<Int> = WEEKDAYS,
    var dates: List<String> = emptyList(),
    var enabled: Boolean = true,
    var snowAware: Boolean = true,
    var earlyOffsetMinutes: Int = 30,
    var snoozeMinutes: Int = DEFAULT_SNOOZE,
    var sound: String = DEFAULT_SOUND,
) {
    init {
        hour = hour.coerceIn(0, 23)
        minute = minute.coerceIn(0, 59)
        days = days.filter { it in 0..6 }.distinct().sorted()
        dates = dates.filter { parseDate(it) != null }.distinct().sorted()
        earlyOffsetMinutes = maxOf(0, earlyOffsetMinutes)
        // A config written before the fixed choices existed (or edited by
        // hand) gets snapped, so the picker can never show a value it has
        // no button for.
        snoozeMinutes = nearestSnooze(snoozeMinutes)
        if (sound.isBlank()) sound = DEFAULT_SOUND
    }

    val clockTime: LocalTime get() = LocalTime.of(hour, minute)

    val isOneShot: Boolean get() = days.isEmpty() && dates.isEmpty()

    fun timeText(twentyFourHour: Boolean = false): String =
        if (twentyFourHour) {
            String.format(Locale.US, "%02d:%02d", hour, minute)
        } else {
            val shown = if (hour % 12 == 0) 12 else hour % 12
            String.format(Locale.US, "%d:%02d", shown, minute)
        }

    fun meridiem(): String = if (hour < 12) "AM" else "PM"

    /** 'Mon-Fri', 'Weekends', 'Every day', 'Dec 25', 'Once'. */
    fun scheduleText(): String {
        val parts = ArrayList<String>()
        if (days.isNotEmpty()) {
            parts.add(
                when (days) {
                    (0..6).toList() -> "Every day"
                    WEEKDAYS -> "Mon-Fri"
                    WEEKEND -> "Weekends"
                    else -> days.joinToString(" ") { DAY_NAMES[it] }
                }
            )
        }
        if (dates.isNotEmpty()) {
            val shown = dates.take(2).map { prettyDate(it) }.toMutableList()
            if (dates.size > 2) shown.add("+${dates.size - 2}")
            parts.add(shown.joinToString(", "))
        }
        if (parts.isEmpty()) parts.add("Once")
        return parts.joinToString("  -  ")
    }

    /** The next time this alarm should ring, or null if it never will. */
    fun nextOccurrence(now: LocalDateTime): LocalDateTime? {
        if (!enabled) return null
        val candidates = ArrayList<LocalDateTime>()

        if (days.isNotEmpty()) {
            for (ahead in 0..8) {
                val day = now.plusDays(ahead.toLong()).toLocalDate()
                // java.time counts Monday as 1; Python counts it as 0.
                if ((day.dayOfWeek.value - 1) in days) {
                    val moment = LocalDateTime.of(day, clockTime)
                    if (moment.isAfter(now)) {
                        candidates.add(moment)
                        break
                    }
                }
            }
        }

        for (iso in dates) {
            val parsed = parseDate(iso) ?: continue
            val moment = LocalDateTime.of(parsed, clockTime)
            if (moment.isAfter(now)) candidates.add(moment)
        }

        if (isOneShot) {
            var moment = LocalDateTime.of(now.toLocalDate(), clockTime)
            if (!moment.isAfter(now)) moment = moment.plusDays(1)
            candidates.add(moment)
        }

        return candidates.minOrNull()
    }

    /** How early this alarm could ring on a snow day. */
    fun earliestPossible(now: LocalDateTime): LocalDateTime? {
        val moment = nextOccurrence(now) ?: return null
        if (!snowAware) return moment
        return moment.minusMinutes(earlyOffsetMinutes.toLong())
    }

    /** Drop calendar dates that have gone by. True if anything changed. */
    fun retirePastDates(now: LocalDateTime): Boolean {
        val today = now.toLocalDate()
        val keep = dates.filter { iso ->
            val parsed = parseDate(iso)
            parsed == null || !parsed.isBefore(today)
        }
        val changed = keep != dates
        dates = keep
        return changed
    }

    /** Add or remove a calendar date. True if it is now set. */
    fun toggleDate(day: LocalDate): Boolean {
        val iso = day.toString()
        return if (iso in dates) {
            dates = dates.filterNot { it == iso }
            false
        } else {
            dates = (dates + iso).sorted()
            true
        }
    }

    fun toggleDay(weekday: Int): Boolean =
        if (weekday in days) {
            days = days.filterNot { it == weekday }
            false
        } else {
            days = (days + weekday).sorted()
            true
        }
}

/** The user's alarms, in display order (earliest clock time first). */
class AlarmList(alarms: List<Alarm> = emptyList()) : Iterable<Alarm> {

    val alarms: MutableList<Alarm> = alarms.toMutableList()

    val size: Int get() = alarms.size

    override fun iterator(): Iterator<Alarm> = sorted().iterator()

    fun sorted(): List<Alarm> =
        alarms.sortedWith(compareBy({ it.hour }, { it.minute }, { it.label }))

    fun get(alarmId: String): Alarm? = alarms.firstOrNull { it.id == alarmId }

    fun add(alarm: Alarm = Alarm(label = "Alarm")): Alarm {
        alarms.add(alarm)
        return alarm
    }

    fun remove(alarmId: String): Boolean = alarms.removeAll { it.id == alarmId }

    fun enabledAlarms(): List<Alarm> = alarms.filter { it.enabled }

    fun snowAwareAlarms(): List<Alarm> = enabledAlarms().filter { it.snowAware }

    /** The alarm that rings soonest, with the moment it does. */
    fun nextDue(now: LocalDateTime): Pair<Alarm, LocalDateTime>? {
        var best: Pair<Alarm, LocalDateTime>? = null
        for (alarm in alarms) {
            val moment = alarm.nextOccurrence(now) ?: continue
            if (best == null || moment.isBefore(best!!.second)) {
                best = Pair(alarm, moment)
            }
        }
        return best
    }

    /**
     * Retire past one-off dates, and switch off spent alarms.
     *
     * The order matters: once a dated alarm's last date has gone by,
     * clearing it would leave an alarm with no repeats and no dates, which
     * [Alarm] treats as a plain one-shot - so it would quietly start
     * ringing every morning at a time nobody asked for.
     */
    fun tidy(now: LocalDateTime): Boolean {
        var changed = false
        for (alarm in alarms) {
            val hadDates = alarm.dates.isNotEmpty()
            if (alarm.retirePastDates(now)) changed = true
            if (!alarm.enabled) continue
            val spentDated = hadDates && alarm.dates.isEmpty() &&
                alarm.days.isEmpty()
            if (spentDated || alarm.nextOccurrence(now) == null) {
                alarm.enabled = false
                changed = true
            }
        }
        return changed
    }

    companion object {
        fun default(): AlarmList = AlarmList(
            listOf(
                Alarm(label = "Work", hour = 6, minute = 30, days = WEEKDAYS,
                    snowAware = true, earlyOffsetMinutes = 30)
            )
        )
    }
}

internal fun parseDate(iso: String?): LocalDate? = try {
    if (iso.isNullOrBlank()) null else LocalDate.parse(iso)
} catch (error: Exception) {
    null
}

internal fun prettyDate(iso: String): String {
    val parsed = parseDate(iso) ?: return iso
    val month = parsed.month.getDisplayName(TextStyle.SHORT, Locale.US)
    return "$month ${parsed.dayOfMonth}"
}

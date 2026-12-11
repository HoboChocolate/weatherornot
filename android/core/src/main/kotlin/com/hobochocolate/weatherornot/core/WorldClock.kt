package com.hobochocolate.weatherornot.core

import java.time.Instant
import java.time.ZoneId
import java.time.ZonedDateTime
import java.util.Locale
import kotlin.math.abs
import kotlin.math.roundToInt

/**
 * World clock - a port of `desktop/core/worldclock.py`.
 *
 * Uses java.time's zone database, so daylight saving is handled for free
 * rather than hard-coded as offsets that go stale twice a year.
 */

/** A short list worth offering, rather than all 600 IANA zones. */
val CITIES: List<Pair<String, String>> = listOf(
    "Billings" to "America/Denver",
    "Honolulu" to "Pacific/Honolulu",
    "Anchorage" to "America/Anchorage",
    "Los Angeles" to "America/Los_Angeles",
    "Phoenix" to "America/Phoenix",
    "Denver" to "America/Denver",
    "Chicago" to "America/Chicago",
    "Mexico City" to "America/Mexico_City",
    "New York" to "America/New_York",
    "Toronto" to "America/Toronto",
    "Bogota" to "America/Bogota",
    "Sao Paulo" to "America/Sao_Paulo",
    "Buenos Aires" to "America/Argentina/Buenos_Aires",
    "Reykjavik" to "Atlantic/Reykjavik",
    "London" to "Europe/London",
    "Dublin" to "Europe/Dublin",
    "Lisbon" to "Europe/Lisbon",
    "Madrid" to "Europe/Madrid",
    "Paris" to "Europe/Paris",
    "Amsterdam" to "Europe/Amsterdam",
    "Berlin" to "Europe/Berlin",
    "Rome" to "Europe/Rome",
    "Stockholm" to "Europe/Stockholm",
    "Warsaw" to "Europe/Warsaw",
    "Athens" to "Europe/Athens",
    "Kyiv" to "Europe/Kyiv",
    "Istanbul" to "Europe/Istanbul",
    "Cairo" to "Africa/Cairo",
    "Lagos" to "Africa/Lagos",
    "Nairobi" to "Africa/Nairobi",
    "Johannesburg" to "Africa/Johannesburg",
    "Moscow" to "Europe/Moscow",
    "Dubai" to "Asia/Dubai",
    "Karachi" to "Asia/Karachi",
    "Delhi" to "Asia/Kolkata",
    "Dhaka" to "Asia/Dhaka",
    "Bangkok" to "Asia/Bangkok",
    "Jakarta" to "Asia/Jakarta",
    "Singapore" to "Asia/Singapore",
    "Hong Kong" to "Asia/Hong_Kong",
    "Shanghai" to "Asia/Shanghai",
    "Taipei" to "Asia/Taipei",
    "Seoul" to "Asia/Seoul",
    "Tokyo" to "Asia/Tokyo",
    "Perth" to "Australia/Perth",
    "Adelaide" to "Australia/Adelaide",
    "Brisbane" to "Australia/Brisbane",
    "Sydney" to "Australia/Sydney",
    "Auckland" to "Pacific/Auckland",
)

val DEFAULT_CLOCKS = listOf("Europe/London", "Asia/Tokyo", "America/New_York")

fun cityName(zone: String): String =
    CITIES.firstOrNull { it.second == zone }?.first
        ?: zone.substringAfterLast('/').replace('_', ' ')

fun zoneExists(zone: String): Boolean = try {
    ZoneId.of(zone)
    true
} catch (error: Exception) {
    false
}

fun searchCities(text: String?): List<Pair<String, String>> {
    val needle = text?.trim()?.lowercase(Locale.US).orEmpty()
    if (needle.isEmpty()) return CITIES
    return CITIES.filter {
        it.first.lowercase(Locale.US).contains(needle) ||
            it.second.lowercase(Locale.US).contains(needle)
    }
}

/** One row on the world clock screen. */
class WorldClock(val zone: String) {

    val name: String = cityName(zone)

    private val zoneId: ZoneId? = try {
        ZoneId.of(zone)
    } catch (error: Exception) {
        null
    }

    val available: Boolean get() = zoneId != null

    fun now(reference: Instant = Instant.now()): ZonedDateTime? =
        zoneId?.let { reference.atZone(it) }

    fun timeText(
        reference: Instant = Instant.now(),
        twentyFourHour: Boolean = false,
    ): String {
        val there = now(reference) ?: return "--:--"
        return if (twentyFourHour) {
            String.format(Locale.US, "%02d:%02d", there.hour, there.minute)
        } else {
            val hour = if (there.hour % 12 == 0) 12 else there.hour % 12
            String.format(Locale.US, "%d:%02d", hour, there.minute)
        }
    }

    fun meridiem(reference: Instant = Instant.now()): String {
        val there = now(reference) ?: return ""
        return if (there.hour < 12) "AM" else "PM"
    }

    fun isDaytime(reference: Instant = Instant.now()): Boolean {
        val there = now(reference) ?: return true
        return there.hour in 6..18
    }

    /**
     * 'Today, +7HRS' the way a phone puts it.
     *
     * [here] is explicit rather than implicitly the system zone, so the
     * same call gives the same answer on a test runner and on a phone.
     */
    fun offsetText(
        reference: Instant = Instant.now(),
        here: ZoneId = ZoneId.systemDefault(),
    ): String {
        val there = now(reference) ?: return "unavailable"
        val local = reference.atZone(here)
        val difference =
            (there.offset.totalSeconds - local.offset.totalSeconds) / 3600.0

        val dayWord = when {
            there.toLocalDate().isAfter(local.toLocalDate()) -> "Tomorrow"
            there.toLocalDate().isBefore(local.toLocalDate()) -> "Yesterday"
            else -> "Today"
        }

        if (abs(difference) < 0.01) return "$dayWord, same time"
        val amount = if (abs(difference - difference.roundToInt()) < 0.01) {
            String.format(Locale.US, "%+d", difference.roundToInt())
        } else {
            String.format(Locale.US, "%+.1f", difference)
        }
        val unit = if (abs(difference) == 1.0) "HR" else "HRS"
        return "$dayWord, $amount$unit"
    }
}

class ClockList(zones: List<String> = DEFAULT_CLOCKS) : Iterable<WorldClock> {

    private val clocks = ArrayList<WorldClock>()

    init {
        zones.forEach { add(it) }
    }

    override fun iterator(): Iterator<WorldClock> = clocks.iterator()

    val size: Int get() = clocks.size

    fun add(zone: String): Boolean {
        if (clocks.any { it.zone == zone }) return false
        clocks.add(WorldClock(zone))
        return true
    }

    fun remove(zone: String): Boolean = clocks.removeAll { it.zone == zone }

    fun zones(): List<String> = clocks.map { it.zone }
}

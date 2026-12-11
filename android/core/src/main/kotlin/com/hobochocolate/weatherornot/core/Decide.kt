package com.hobochocolate.weatherornot.core

import java.time.LocalDateTime
import java.util.Locale

/**
 * The snow rules - a port of `desktop/core/decide.py`.
 *
 * Deliberately free of Android, network and UI calls: samples in, a
 * decision out. That makes it the one place where "should we wake up
 * early?" is answered, and the thing the conformance suite checks against
 * the Python.
 *
 * See RULES.md at the repo root for the plain-English version.
 */
object Decide {

    /** WMO weather codes, as Open-Meteo and most providers report them. */
    val SNOW_CODES = setOf(71, 73, 75, 77, 85, 86)
    val ICE_CODES = setOf(56, 57, 66, 67)

    val SEVERITY_ORDER = listOf("none", "light", "moderate", "heavy")

    const val CM_PER_INCH = 2.54

    /** One hour of weather at the alarm's location. */
    data class HourSample(
        val time: LocalDateTime,
        val temperatureC: Double? = null,
        val precipitationMm: Double? = null,
        val snowfallCm: Double? = null,
        val snowDepthCm: Double? = null,
        val weatherCode: Int? = null,
    )

    /** Everything tunable about the decision, in one place. */
    data class Thresholds(
        val snowCm: Double = 1.0,
        val iceTriggersAlone: Boolean = true,
        val glazePrecipMm: Double = 0.2,
        val glazeTempC: Double = 0.5,
        val depthIncreaseCm: Double = 1.0,
        val moderateMultiple: Double = 2.0,
        val heavyMultiple: Double = 4.0,
        val moderateBonusMinutes: Int = 10,
        val heavyBonusMinutes: Int = 20,
        val wakeEarlyOnDataFailure: Boolean = false,
    ) {
        companion object {
            fun fromImperial(snowInches: Double = 0.4): Thresholds =
                Thresholds(snowCm = snowInches * CM_PER_INCH)
        }
    }

    /** The answer, plus enough detail to explain itself at 5am. */
    data class Decision(
        val trigger: Boolean,
        val severity: String = "none",
        val reasons: List<String> = emptyList(),
        val extraMinutes: Int = 0,
        val totalSnowCm: Double = 0.0,
        val depthChangeCm: Double = 0.0,
        val iceSeen: Boolean = false,
        val hoursConsidered: Int = 0,
        val dataOk: Boolean = true,
        val headline: String = "",
    ) {
        val totalSnowInches: Double get() = totalSnowCm / CM_PER_INCH
    }

    private fun worse(a: String, b: String): String =
        if (SEVERITY_ORDER.indexOf(a) >= SEVERITY_ORDER.indexOf(b)) a else b

    /** Portable "3 am" / "11 pm". */
    private fun formatHour(moment: LocalDateTime): String {
        val hour = if (moment.hour % 12 == 0) 12 else moment.hour % 12
        return "$hour ${if (moment.hour < 12) "am" else "pm"}"
    }

    /**
     * Locale.US on purpose: a phone set to German would otherwise render
     * "2,5 cm", and the display layer strips the metric half by looking for
     * a full stop.
     */
    private fun formatDepth(cm: Double): String =
        String.format(Locale.US, "%.1f cm (%.1f\")", cm, cm / CM_PER_INCH)

    private fun formatTemp(celsius: Double): String =
        String.format(Locale.US, "%.1f C (%.0f F)", celsius + 0.0,
            celsius * 9.0 / 5.0 + 32.0)

    /**
     * Decide whether to move the alarm earlier.
     *
     * [samples] may cover more than the window; anything outside
     * `[windowStart, windowEnd]` is ignored, so callers can hand over a
     * whole forecast without trimming it first.
     */
    fun decide(
        samples: List<HourSample>,
        windowStart: LocalDateTime,
        windowEnd: LocalDateTime,
        thresholds: Thresholds = Thresholds(),
        dataOk: Boolean = true,
    ): Decision {
        if (!dataOk) {
            val trigger = thresholds.wakeEarlyOnDataFailure
            return Decision(
                trigger = trigger,
                severity = if (trigger) "light" else "none",
                reasons = listOf("Could not reach the weather service."),
                extraMinutes = 0,
                dataOk = false,
                headline = if (trigger)
                    "No forecast available - waking you early to be safe."
                else
                    "No forecast available - keeping your normal alarm.",
            )
        }

        val window = samples.filter {
            !it.time.isBefore(windowStart) && !it.time.isAfter(windowEnd)
        }
        if (window.isEmpty()) {
            return Decision(
                trigger = thresholds.wakeEarlyOnDataFailure,
                severity = "none",
                reasons = listOf(
                    "Forecast contained no hours inside the overnight window."),
                dataOk = false,
                headline =
                    "No overnight hours in the forecast - keeping your normal alarm.",
            )
        }

        val reasons = ArrayList<String>()
        var severity = "none"

        val totalSnow = window.sumOf { it.snowfallCm ?: 0.0 }

        // `it.weatherCode in ICE_CODES` will not compile: weatherCode is
        // Int? and Kotlin's `contains` refuses a nullable element against a
        // Set<Int>. Unwrap first.
        val iceHours = window.filter { sample ->
            sample.weatherCode?.let { it in ICE_CODES } == true
        }
        val snowCodedHours = window.filter { sample ->
            sample.weatherCode?.let { it in SNOW_CODES } == true
        }

        val glazeHours = window.filter {
            (it.precipitationMm ?: 0.0) >= thresholds.glazePrecipMm &&
                it.temperatureC != null &&
                it.temperatureC <= thresholds.glazeTempC
        }

        val depths = window.mapNotNull { it.snowDepthCm }
        val depthChange =
            if (depths.size >= 2) depths.last() - depths.first() else 0.0

        // --- Rule 1: new snow over the threshold --------------------------
        if (totalSnow >= thresholds.snowCm) {
            reasons.add("${formatDepth(totalSnow)} of new snow forecast overnight.")
            severity = when {
                totalSnow >= thresholds.snowCm * thresholds.heavyMultiple ->
                    worse(severity, "heavy")
                totalSnow >= thresholds.snowCm * thresholds.moderateMultiple ->
                    worse(severity, "moderate")
                else -> worse(severity, "light")
            }
        }

        // --- Rule 2: ice ---------------------------------------------------
        if (iceHours.isNotEmpty() && thresholds.iceTriggersAlone) {
            reasons.add(
                "Freezing rain or drizzle expected around " +
                    "${formatHour(iceHours.first().time)}.")
            // Ice means scraping, not sweeping. Never merely light.
            severity = worse(severity, "moderate")
            if (totalSnow >= thresholds.snowCm * thresholds.moderateMultiple) {
                severity = worse(severity, "heavy")
            }
        }

        // --- Rule 3: snow-coded hours without much accumulation ------------
        if (snowCodedHours.isNotEmpty() && totalSnow < thresholds.snowCm) {
            if (totalSnow >= thresholds.snowCm * 0.5) {
                reasons.add(
                    "Snow falling overnight, ${formatDepth(totalSnow)} - " +
                        "enough to need brushing off.")
                severity = worse(severity, "light")
            }
        }

        // --- Rule 4: glaze --------------------------------------------------
        if (glazeHours.isNotEmpty() && iceHours.isEmpty() &&
            totalSnow < thresholds.snowCm
        ) {
            val coldest = glazeHours.minOf { it.temperatureC!! }
            reasons.add(
                "Precipitation at ${formatTemp(coldest)} or colder - " +
                    "icy glaze likely.")
            severity = worse(severity, "light")
        }

        // --- Rule 5: standing snow got deeper -------------------------------
        if (depthChange >= thresholds.depthIncreaseCm &&
            totalSnow < thresholds.snowCm
        ) {
            reasons.add("Snow on the ground deepened by ${formatDepth(depthChange)}.")
            severity = worse(severity, "light")
        }

        val trigger = severity != "none"

        val extra = when (severity) {
            "moderate" -> thresholds.moderateBonusMinutes
            "heavy" -> thresholds.heavyBonusMinutes
            else -> 0
        }

        val headline = if (trigger) {
            when (severity) {
                "light" -> "Light winter weather overnight - getting you up early."
                "moderate" -> "Snow and ice overnight - up early, with extra time."
                else -> "Heavy snow overnight - up early, with plenty of extra time."
            }
        } else {
            "Clear overnight - sleeping in until your normal alarm."
        }

        return Decision(
            trigger = trigger,
            severity = severity,
            reasons = reasons,
            extraMinutes = extra,
            totalSnowCm = totalSnow,
            depthChangeCm = depthChange,
            iceSeen = iceHours.isNotEmpty(),
            hoursConsidered = window.size,
            dataOk = true,
            headline = headline,
        )
    }
}

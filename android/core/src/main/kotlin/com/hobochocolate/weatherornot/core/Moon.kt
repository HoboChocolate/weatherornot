package com.hobochocolate.weatherornot.core

import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneOffset
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin

/**
 * Moon phase.
 *
 * A port of `desktop/core/moon.py`. A mean-lunation model (days since a
 * known new moon, divided by the average month) is easy but drifts: the
 * Moon's orbit is elliptical, so a real new moon can fall half a day either
 * side of the average, and on those days the model names the wrong phase.
 *
 * So this uses the standard low-precision series from Meeus' *Astronomical
 * Algorithms* (chapter 48). Six correction terms, no tables, and the lit
 * fraction lands within a fraction of a percent.
 *
 * Checked against the published December 2026 times by ParityTest.
 */
object Moon {

    const val SYNODIC_MONTH = 29.530588853

    const val NEW = "New moon"
    const val WAXING_CRESCENT = "Waxing crescent"
    const val FIRST_QUARTER = "First quarter"
    const val WAXING_GIBBOUS = "Waxing gibbous"
    const val FULL = "Full moon"
    const val WANING_GIBBOUS = "Waning gibbous"
    const val LAST_QUARTER = "Last quarter"
    const val WANING_CRESCENT = "Waning crescent"

    /** How close to exactly new, quarter or full still gets that name. */
    const val NEW_EDGE = 0.02
    const val FULL_EDGE = 0.98
    const val QUARTER_EDGE = 0.03

    /** Julian Day number for an instant. */
    fun julianDay(moment: Instant): Double {
        val utc = moment.atZone(ZoneOffset.UTC)
        var year = utc.year
        var month = utc.monthValue
        val day = utc.dayOfMonth +
            (utc.hour + utc.minute / 60.0 +
                (utc.second + utc.nano / 1e9) / 3600.0) / 24.0
        if (month <= 2) {
            year -= 1
            month += 12
        }
        // Python uses floor division here; Math.floorDiv keeps the two in
        // step for the BC dates nobody will ever pass in.
        val century = Math.floorDiv(year, 100)
        val gregorian = 2 - century + Math.floorDiv(century, 4)
        return (365.25 * (year + 4716)).toInt() +
            (30.6001 * (month + 1)).toInt() +
            day + gregorian - 1524.5
    }

    private data class Elements(
        val elongation: Double,
        val sunAnomaly: Double,
        val moonAnomaly: Double,
    )

    /**
     * Kotlin's `%` keeps the sign of the dividend where Python's does not,
     * so every wrap in this file goes through here. Getting this wrong puts
     * the Moon half a cycle out for a fortnight each month.
     */
    private fun wrap360(value: Double): Double = ((value % 360.0) + 360.0) % 360.0

    private fun elements(moment: Instant): Elements {
        val t = (julianDay(moment) - 2451545.0) / 36525.0
        val elongation = 297.8501921 + 445267.1114034 * t - 0.0018819 * t * t +
            t * t * t / 545868.0 - t * t * t * t / 113065000.0
        val sunAnomaly = 357.5291092 + 35999.0502909 * t - 0.0001536 * t * t +
            t * t * t / 24490000.0
        val moonAnomaly = 134.9633964 + 477198.8675055 * t + 0.0087414 * t * t +
            t * t * t / 69699.0 - t * t * t * t / 14712000.0
        return Elements(wrap360(elongation), wrap360(sunAnomaly),
            wrap360(moonAnomaly))
    }

    /** Sun-Moon-Earth angle in degrees: 180 at new moon, 0 at full. */
    fun phaseAngle(moment: Instant): Double {
        val (elongation, sunAnomaly, moonAnomaly) = elements(moment)
        val d = Math.toRadians(elongation)
        val m = Math.toRadians(sunAnomaly)
        val mp = Math.toRadians(moonAnomaly)
        val angle = 180.0 - elongation -
            6.289 * sin(mp) +
            2.100 * sin(m) -
            1.274 * sin(2 * d - mp) -
            0.658 * sin(2 * d) -
            0.214 * sin(2 * mp) -
            0.110 * sin(d)
        return wrap360(angle)
    }

    /** Fraction of the disc that is lit, 0.0 at new to 1.0 at full. */
    fun illumination(moment: Instant): Double =
        (1.0 + cos(Math.toRadians(phaseAngle(moment)))) / 2.0

    /** True while the lit part is growing - lit on the right up north. */
    fun isWaxing(moment: Instant): Boolean = elements(moment).elongation < 180.0

    /** Where we are in the cycle: 0.0 new, 0.25 first quarter, 0.5 full. */
    fun phase(moment: Instant): Double = elements(moment).elongation / 360.0

    /** Roughly how many days since the last new moon. */
    fun ageDays(moment: Instant): Double = phase(moment) * SYNODIC_MONTH

    fun name(moment: Instant): String {
        val lit = illumination(moment)
        val waxing = isWaxing(moment)
        return when {
            lit <= NEW_EDGE -> NEW
            lit >= FULL_EDGE -> FULL
            abs(lit - 0.5) <= QUARTER_EDGE ->
                if (waxing) FIRST_QUARTER else LAST_QUARTER
            lit < 0.5 -> if (waxing) WAXING_CRESCENT else WANING_CRESCENT
            else -> if (waxing) WAXING_GIBBOUS else WANING_GIBBOUS
        }
    }

    data class Summary(val name: String, val lit: Double, val waxing: Boolean)

    fun summary(moment: Instant): Summary =
        Summary(name(moment), illumination(moment), isWaxing(moment))

    /**
     * Points tracing the lit part of the disc, for a Canvas path.
     *
     * The lit region is bounded by a semicircular limb on one side and the
     * terminator on the other. The terminator is half an ellipse whose width
     * shrinks to nothing at the quarters - which is what turns a crescent
     * into a gibbous - and crosses to the far side once more than half the
     * disc is lit.
     *
     * Returns null when there is effectively nothing lit to draw.
     */
    fun outline(
        cx: Float,
        cy: Float,
        radius: Float,
        lit: Double,
        waxing: Boolean,
        steps: Int = 24,
    ): List<Pair<Float, Float>>? {
        val amount = lit.coerceIn(0.0, 1.0)
        if (amount < 0.02) return null

        val side = if (waxing) 1.0 else -1.0
        val waist = radius * abs(1.0 - 2.0 * amount)
        val direction = if (amount < 0.5) 1.0 else -1.0

        val points = ArrayList<Pair<Float, Float>>((steps + 1) * 2)
        for (step in 0..steps) {                       // outer limb
            val angle = PI * step / steps
            points.add(
                Pair(
                    (cx + side * radius * sin(angle)).toFloat(),
                    (cy - radius * cos(angle)).toFloat(),
                )
            )
        }
        for (step in steps downTo 0) {                 // terminator
            val angle = PI * step / steps
            points.add(
                Pair(
                    (cx + side * direction * waist * sin(angle)).toFloat(),
                    (cy - radius * cos(angle)).toFloat(),
                )
            )
        }
        return points
    }

    /** Convenience for the common "treat this wall-clock time as UTC" case. */
    fun atUtc(local: LocalDateTime): Instant = local.toInstant(ZoneOffset.UTC)
}

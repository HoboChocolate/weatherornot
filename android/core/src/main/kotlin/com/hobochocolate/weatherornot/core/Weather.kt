package com.hobochocolate.weatherornot.core

import java.time.LocalDateTime
import java.util.Locale

/**
 * Weather models and unit handling - ported from `desktop/core/weather.py`.
 *
 * The transport is deliberately *not* ported. Every Android project already
 * has an opinion about HTTP and JSON (OkHttp, Retrofit, kotlinx-
 * serialization), and a hand-rolled client here would only be in the way.
 * What is worth porting is everything after the bytes arrive: the unit
 * normalisation, the code tables, and the shape the rules expect.
 *
 * So: decode the response however the app likes, fill in [HourlyPayload],
 * and hand it to [OpenMeteo.toSamples].
 */

/** What it's doing outside right now. */
data class Conditions(
    val temperatureC: Double? = null,
    val feelsLikeC: Double? = null,
    val windKph: Double? = null,
    val precipitationMm: Double? = null,
    val snowfallCm: Double? = null,
    val weatherCode: Int? = null,
    val isDay: Boolean = true,
    val observedAt: LocalDateTime? = null,
    val error: String? = null,
) {
    val ok: Boolean get() = error == null && temperatureC != null

    /** Which picture to draw: clear, partly, cloudy, fog, rain, snow, ice... */
    val art: String
        get() = weatherCode?.let { WmoCodes.ART_BY_CODE[it] ?: "cloudy" }
            ?: "unknown"

    val description: String
        get() = when {
            error != null -> "Weather unavailable"
            weatherCode == null -> "Unknown"
            else -> WmoCodes.TEXT[weatherCode] ?: "Unsettled"
        }

    fun temperatureText(units: String = "imperial"): String {
        val value = temperatureC ?: return "--"
        return if (units == "metric") {
            String.format(Locale.US, "%.0f°", value)
        } else {
            String.format(Locale.US, "%.0f°", value * 9.0 / 5.0 + 32.0)
        }
    }

    fun feelsLikeText(units: String = "imperial"): String {
        val value = feelsLikeC ?: return ""
        return if (units == "metric") {
            String.format(Locale.US, "feels %.0f°C", value)
        } else {
            String.format(Locale.US, "feels %.0f°F", value * 9.0 / 5.0 + 32.0)
        }
    }

    fun windText(units: String = "imperial"): String {
        val value = windKph ?: return ""
        return if (units == "metric") {
            String.format(Locale.US, "%.0f km/h", value)
        } else {
            String.format(Locale.US, "%.0f mph", value * 0.621371)
        }
    }
}

object WmoCodes {
    val TEXT: Map<Int, String> = mapOf(
        0 to "Clear", 1 to "Mainly clear", 2 to "Partly cloudy", 3 to "Overcast",
        45 to "Fog", 48 to "Freezing fog",
        51 to "Light drizzle", 53 to "Drizzle", 55 to "Heavy drizzle",
        56 to "Freezing drizzle", 57 to "Freezing drizzle",
        61 to "Light rain", 63 to "Rain", 65 to "Heavy rain",
        66 to "Freezing rain", 67 to "Freezing rain",
        71 to "Light snow", 73 to "Snow", 75 to "Heavy snow",
        77 to "Snow grains",
        80 to "Light showers", 81 to "Showers", 82 to "Heavy showers",
        85 to "Snow showers", 86 to "Heavy snow showers",
        95 to "Thunderstorm", 96 to "Thunderstorm with hail",
        99 to "Thunderstorm with hail",
    )

    /** Which picture to draw. The art is procedural, so these are shapes. */
    val ART: Map<String, List<Int>> = mapOf(
        "clear" to listOf(0, 1),
        "partly" to listOf(2),
        "cloudy" to listOf(3),
        "fog" to listOf(45, 48),
        "drizzle" to listOf(51, 53, 55),
        "rain" to listOf(61, 63, 65, 80, 81, 82),
        "ice" to listOf(56, 57, 66, 67),
        "snow" to listOf(71, 73, 75, 77, 85, 86),
        "thunder" to listOf(95, 96, 99),
    )

    val ART_BY_CODE: Map<Int, String> =
        ART.flatMap { (art, codes) -> codes.map { it to art } }.toMap()
}

/**
 * Unit normalisation.
 *
 * Open-Meteo defaults to cm for snowfall, mm for precipitation, metres for
 * snow depth and Celsius - but it also reports the units it used, so we
 * read them rather than trusting the defaults. A provider that quietly
 * switches units should never silently change the decision.
 */
object Units {

    fun toCm(value: Double?, unit: String?): Double? {
        if (value == null) return null
        return when (unit?.trim()?.lowercase(Locale.US)) {
            "cm", "centimetre", "centimeter" -> value
            "m", "metre", "meter" -> value * 100.0
            "mm", "millimetre", "millimeter" -> value / 10.0
            "inch", "in", "inches", "″" -> value * Decide.CM_PER_INCH
            "ft", "foot", "feet" -> value * 12 * Decide.CM_PER_INCH
            else -> value
        }
    }

    fun toMm(value: Double?, unit: String?): Double? {
        if (value == null) return null
        return when (unit?.trim()?.lowercase(Locale.US)) {
            "mm", "millimetre", "millimeter" -> value
            "cm", "centimetre", "centimeter" -> value * 10.0
            "inch", "in", "inches", "″" -> value * Decide.CM_PER_INCH * 10.0
            else -> value
        }
    }

    fun toCelsius(value: Double?, unit: String?): Double? {
        if (value == null) return null
        val cleaned = unit?.trim()?.lowercase(Locale.US).orEmpty()
        return if (cleaned.contains("f") && !cleaned.contains("c")) {
            (value - 32.0) * 5.0 / 9.0
        } else {
            value
        }
    }

    fun toKph(value: Double?, unit: String?): Double? {
        if (value == null) return null
        return when (unit?.trim()?.lowercase(Locale.US)) {
            "km/h", "kmh", "kph" -> value
            "m/s", "ms" -> value * 3.6
            "mph" -> value / 0.621371
            "kn", "kt", "knots" -> value * 1.852
            else -> value
        }
    }
}

/**
 * A decoded Open-Meteo hourly block. Fill this in from whatever JSON
 * library the app uses; short columns are padded rather than throwing, so a
 * truncated response can never shift the series out of step.
 */
data class HourlyPayload(
    val times: List<String>,
    val temperatureC: List<Double?> = emptyList(),
    val precipitation: List<Double?> = emptyList(),
    val snowfall: List<Double?> = emptyList(),
    val snowDepth: List<Double?> = emptyList(),
    val weatherCode: List<Int?> = emptyList(),
    val units: Map<String, String> = emptyMap(),
)

object OpenMeteo {

    const val BASE = "https://api.open-meteo.com/v1/forecast"

    val HOURLY_FIELDS = listOf(
        "temperature_2m", "precipitation", "snowfall", "snow_depth",
        "weather_code",
    )

    val CURRENT_FIELDS = listOf(
        "temperature_2m", "apparent_temperature", "weather_code",
        "wind_speed_10m", "precipitation", "snowfall", "is_day",
    )

    /** The URL the desktop build calls, for reference. */
    fun hourlyUrl(
        latitude: Double,
        longitude: Double,
        pastHours: Int = 18,
        forecastHours: Int = 18,
        timezone: String = "auto",
    ): String = BASE + "?" + listOf(
        "latitude=" + String.format(Locale.US, "%.4f", latitude),
        "longitude=" + String.format(Locale.US, "%.4f", longitude),
        "hourly=" + HOURLY_FIELDS.joinToString(","),
        "past_hours=$pastHours",
        "forecast_hours=$forecastHours",
        "timezone=$timezone",
    ).joinToString("&")

    /** Turn a decoded payload into the samples the rules expect. */
    fun toSamples(payload: HourlyPayload): List<Decide.HourSample> {
        fun <T> column(values: List<T?>, index: Int): T? =
            values.getOrNull(index)

        val samples = ArrayList<Decide.HourSample>(payload.times.size)
        payload.times.forEachIndexed { index, stamp ->
            val moment = parseTimestamp(stamp) ?: return@forEachIndexed
            samples.add(
                Decide.HourSample(
                    time = moment,
                    temperatureC = Units.toCelsius(
                        column(payload.temperatureC, index),
                        payload.units["temperature_2m"]),
                    precipitationMm = Units.toMm(
                        column(payload.precipitation, index),
                        payload.units["precipitation"]),
                    snowfallCm = Units.toCm(
                        column(payload.snowfall, index),
                        payload.units["snowfall"]),
                    snowDepthCm = Units.toCm(
                        column(payload.snowDepth, index),
                        payload.units["snow_depth"]),
                    weatherCode = column(payload.weatherCode, index),
                )
            )
        }
        return samples
    }

    /** Parse the local-time stamps providers hand back ('2026-12-10T03:00'). */
    fun parseTimestamp(stamp: String?): LocalDateTime? {
        if (stamp.isNullOrBlank()) return null
        val text = stamp.trim().removeSuffix("Z").replace(' ', 'T')
        return try {
            LocalDateTime.parse(text)
        } catch (error: Exception) {
            try {
                LocalDateTime.parse(text.substring(0, 16))
            } catch (second: Exception) {
                null
            }
        }
    }
}

/** What the app implements to go and get weather. */
interface WeatherSource {
    fun hourly(
        latitude: Double,
        longitude: Double,
        pastHours: Int = 18,
        forecastHours: Int = 18,
    ): List<Decide.HourSample>

    fun current(latitude: Double, longitude: Double): Conditions
}

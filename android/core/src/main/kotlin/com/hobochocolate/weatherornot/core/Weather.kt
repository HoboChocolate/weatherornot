package com.hobochocolate.weatherornot.core

import java.time.LocalDateTime
import java.util.Locale

/**
 * Weather models and unit handling - ported from `desktop/core/weather.py`.
 *
 * HTTP is deliberately *not* ported - the app module owns the connection,
 * because that is the part Android has opinions about. Everything after
 * the bytes arrive *is* ported, decoding included: the unit normalisation,
 * the code tables, the shape the rules expect, and now [OpenMeteo.decodeHourly].
 *
 * Decoding moved in here after the browser port was written. It is exactly
 * the kind of code that goes wrong quietly in a port - a unit read from
 * the wrong place, a short column shifting the series by an hour, a
 * timestamp parsed as UTC - and down here it is covered by the conformance
 * suite, which runs the same raw responses through all three builds.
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

    /**
     * Read a raw Open-Meteo response into a payload.
     *
     * Short columns are left short; [toSamples] pads them. A response with
     * no `hourly.time` comes back with no times, which the caller should
     * treat as a failed fetch rather than as a clear night.
     */
    fun decodeHourly(text: String?): HourlyPayload {
        val root = Json.asObject(Json.parseOrNull(text))
        val hourly = Json.asObject(root["hourly"])
        val units = Json.asObject(root["hourly_units"])

        fun doubles(key: String): List<Double?> =
            Json.asList(hourly[key]).map { Json.asDouble(it) }

        return HourlyPayload(
            times = Json.asList(hourly["time"]).mapNotNull { Json.asString(it) },
            temperatureC = doubles("temperature_2m"),
            precipitation = doubles("precipitation"),
            snowfall = doubles("snowfall"),
            snowDepth = doubles("snow_depth"),
            weatherCode = Json.asList(hourly["weather_code"]).map { Json.asInt(it) },
            units = units.entries
                .mapNotNull { (key, value) ->
                    Json.asString(value)?.let { key to it }
                }.toMap(),
        )
    }

    /** Read the `current` block of a response into [Conditions]. */
    fun decodeCurrent(text: String?): Conditions {
        val root = Json.asObject(Json.parseOrNull(text))
        val current = Json.asObject(root["current"])
        if (current.isEmpty()) {
            return Conditions(error = "No current conditions in the response")
        }
        val units = Json.asObject(root["current_units"])
        fun unit(key: String) = Json.asString(units[key])

        return Conditions(
            temperatureC = Units.toCelsius(
                Json.asDouble(current["temperature_2m"]), unit("temperature_2m")),
            feelsLikeC = Units.toCelsius(
                Json.asDouble(current["apparent_temperature"]),
                unit("apparent_temperature")),
            windKph = Units.toKph(
                Json.asDouble(current["wind_speed_10m"]), unit("wind_speed_10m")),
            precipitationMm = Units.toMm(
                Json.asDouble(current["precipitation"]), unit("precipitation")),
            snowfallCm = Units.toCm(
                Json.asDouble(current["snowfall"]), unit("snowfall")),
            weatherCode = Json.asInt(current["weather_code"]),
            // Open-Meteo sends is_day as 1 or 0. Absent means assume day,
            // which only affects which picture gets drawn.
            isDay = Json.asInt(current["is_day"])?.let { it != 0 } ?: true,
            observedAt = parseTimestamp(Json.asString(current["time"])),
        )
    }

    /** Decode and turn into samples in one go. */
    fun samplesFrom(text: String?): List<Decide.HourSample> =
        toSamples(decodeHourly(text))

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

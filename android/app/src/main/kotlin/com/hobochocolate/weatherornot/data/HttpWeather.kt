package com.hobochocolate.weatherornot.data

import com.hobochocolate.weatherornot.core.Conditions
import com.hobochocolate.weatherornot.core.Decide
import com.hobochocolate.weatherornot.core.Json
import com.hobochocolate.weatherornot.core.OpenMeteo
import java.io.BufferedReader
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.Locale

/**
 * Talking to Open-Meteo.
 *
 * HttpURLConnection rather than a library, because this makes two kinds of
 * request and the response is handed straight to [OpenMeteo], which does
 * the decoding down in `:core` where it is conformance-tested. Adding
 * OkHttp and a JSON library to carry one GET would be more moving parts
 * than the job has.
 *
 * Every call here blocks. Callers are a coroutine on Dispatchers.IO or a
 * BroadcastReceiver's goAsync() worker - never the main thread.
 */
class HttpWeather(
    private val connectTimeoutMs: Int = 12_000,
    private val readTimeoutMs: Int = 15_000,
) {

    class Failed(message: String, cause: Throwable? = null) :
        Exception(message, cause)

    /**
     * The overnight hours either side of now.
     *
     * [pastHours] and [forecastHours] come from `Engine.fetchSpan`, not
     * from a fixed pair: a fixed "18 back, 18 forward" is comfortable at
     * 4am and wrong at 9am, when tomorrow's window ends past the end of
     * the data.
     */
    fun hourly(
        latitude: Double,
        longitude: Double,
        pastHours: Int,
        forecastHours: Int,
    ): List<Decide.HourSample> {
        val url = OpenMeteo.BASE + "?" + query(
            "latitude" to fixed(latitude),
            "longitude" to fixed(longitude),
            "hourly" to OpenMeteo.HOURLY_FIELDS.joinToString(","),
            "past_hours" to pastHours.toString(),
            "forecast_hours" to forecastHours.toString(),
            "timezone" to "auto",
        )
        val samples = OpenMeteo.samplesFrom(get(url))
        if (samples.isEmpty()) {
            // An empty list must never reach the rules as "a clear night".
            throw Failed("The forecast came back with no hourly data")
        }
        return samples
    }

    /** What it is doing outside right now, for the picture. */
    fun current(latitude: Double, longitude: Double): Conditions = try {
        val url = OpenMeteo.BASE + "?" + query(
            "latitude" to fixed(latitude),
            "longitude" to fixed(longitude),
            "current" to OpenMeteo.CURRENT_FIELDS.joinToString(","),
            "timezone" to "auto",
        )
        OpenMeteo.decodeCurrent(get(url))
    } catch (error: Exception) {
        Conditions(error = error.message ?: "Weather unavailable")
    }

    /** Town name to coordinates, for the place picker in Settings. */
    fun search(text: String, limit: Int = 8): List<Found> {
        if (text.isBlank()) return emptyList()
        val url = GEOCODING + "?" + query(
            "name" to text.trim(),
            "count" to limit.toString(),
            "language" to "en",
            "format" to "json",
        )
        val root = Json.asObject(Json.parseOrNull(get(url)))
        return Json.asList(root["results"]).mapNotNull { entry ->
            val row = Json.asObject(entry)
            val name = Json.asString(row["name"]) ?: return@mapNotNull null
            val latitude = Json.asDouble(row["latitude"]) ?: return@mapNotNull null
            val longitude = Json.asDouble(row["longitude"]) ?: return@mapNotNull null
            Found(
                name = name,
                full = listOfNotNull(
                    name,
                    Json.asString(row["admin1"]),
                    Json.asString(row["country"]),
                ).joinToString(", "),
                latitude = latitude,
                longitude = longitude,
                timezone = Json.asString(row["timezone"]) ?: "auto",
            )
        }
    }

    data class Found(
        val name: String,
        val full: String,
        val latitude: Double,
        val longitude: Double,
        val timezone: String,
    )

    // -- the plumbing -------------------------------------------------------

    private fun fixed(value: Double) = String.format(Locale.US, "%.4f", value)

    private fun query(vararg pairs: Pair<String, String>): String =
        pairs.joinToString("&") { (key, value) ->
            key + "=" + URLEncoder.encode(value, "UTF-8")
        }

    private fun get(url: String): String {
        var connection: HttpURLConnection? = null
        try {
            connection = (URL(url).openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = connectTimeoutMs
                readTimeout = readTimeoutMs
                instanceFollowRedirects = true
                setRequestProperty("Accept", "application/json")
                // Open-Meteo asks nothing of callers, but a service that
                // costs nothing deserves to know who is calling it.
                setRequestProperty("User-Agent", USER_AGENT)
            }
            val code = connection.responseCode
            if (code !in 200..299) {
                throw Failed("The weather service answered $code")
            }
            return connection.inputStream.bufferedReader()
                .use(BufferedReader::readText)
        } catch (failed: Failed) {
            throw failed
        } catch (error: Exception) {
            throw Failed("Could not reach the weather service", error)
        } finally {
            connection?.disconnect()
        }
    }

    companion object {
        const val GEOCODING = "https://geocoding-api.open-meteo.com/v1/search"
        const val USER_AGENT =
            "WeatherOrNot/1.0 (+https://github.com/HoboChocolate/weatherornot)"
    }
}

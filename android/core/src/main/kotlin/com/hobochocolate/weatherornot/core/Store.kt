package com.hobochocolate.weatherornot.core

/**
 * Everything the app remembers, and how it is written down.
 *
 * This lives in `:core` rather than in the Android module on purpose. A
 * settings file is the one thing in an app that absolutely must survive an
 * upgrade, and the usual way to find out that it doesn't is from someone
 * whose alarms are gone. Down here it is plain Kotlin, so the conformance
 * suite round-trips it on every push without an emulator.
 *
 * Reading is deliberately forgiving: anything missing, of the wrong type,
 * or out of range falls back to the default rather than throwing. A
 * settings file that half-survives a bad write should cost you a
 * preference, not your alarms.
 */

/** Where the forecast is for. */
data class Place(
    val name: String = "Billings, Montana",
    val latitude: Double = 45.7833,
    val longitude: Double = -108.5007,
    val timezone: String = "America/Denver",
)

/** A row on the world clock. */
data class City(val name: String, val timezone: String)

/** The settings the screens read, with the engine's own nested inside. */
data class AppSettings(
    val engine: EngineSettings = EngineSettings(),
    val place: Place = Place(),
    val cities: List<City> = DEFAULT_CITIES,
    val theme: String = "dark",              // dark | light | auto
    val units: String = "imperial",          // imperial | metric
    val twentyFourHour: Boolean = false,
    val animate: Boolean = true,
    val volume: Int = 70,                    // percent
    val fadeSeconds: Int = 15,
    val vibrate: Boolean = true,
) {
    val metric: Boolean get() = units == "metric"

    companion object {
        val DEFAULT_CITIES = listOf(
            City("London", "Europe/London"),
            City("Tokyo", "Asia/Tokyo"),
        )
        val THEMES = listOf("dark", "light", "auto")
        val UNITS = listOf("imperial", "metric")
    }
}

/** Settings and alarms together - one file, one version number. */
data class AppState(
    val settings: AppSettings = AppSettings(),
    val alarms: List<Alarm> = listOf(
        Alarm(label = "Work", hour = 6, minute = 30, days = WEEKDAYS,
              earlyOffsetMinutes = 30)
    ),
)

object Store {

    /**
     * Bumped only when an old file can no longer be read as it stands.
     * [decode] ignores it otherwise: a forgiving reader beats a migration
     * that has to be right first time.
     */
    const val VERSION = 1

    // -- writing ----------------------------------------------------------

    fun encode(state: AppState): String {
        val s = state.settings
        val e = s.engine

        val engine = JsonText.obj()
            .put("snowThresholdInches", e.snowThresholdInches)
            .put("iceTriggersAlone", e.iceTriggersAlone)
            .put("scaleWithSeverity", e.scaleWithSeverity)
            .put("wakeEarlyOnDataFailure", e.wakeEarlyOnDataFailure)
            .put("windowStartHour", e.windowStartHour)
            .put("checkLeadMinutes", e.checkLeadMinutes)
            .put("recheckEveryMinutes", e.recheckEveryMinutes)
            .put("missedAlarmGraceMinutes", e.missedAlarmGraceMinutes)

        val place = JsonText.obj()
            .put("name", s.place.name)
            .put("latitude", s.place.latitude)
            .put("longitude", s.place.longitude)
            .put("timezone", s.place.timezone)

        val cities = s.cities.map {
            JsonText.obj().put("name", it.name).put("timezone", it.timezone)
        }

        val alarms = state.alarms.map { alarm ->
            JsonText.obj()
                .put("id", alarm.id)
                .put("label", alarm.label)
                .put("hour", alarm.hour)
                .put("minute", alarm.minute)
                .ints("days", alarm.days)
                .strings("dates", alarm.dates)
                .put("enabled", alarm.enabled)
                .put("snowAware", alarm.snowAware)
                .put("earlyOffsetMinutes", alarm.earlyOffsetMinutes)
                .put("snoozeMinutes", alarm.snoozeMinutes)
                .put("sound", alarm.sound)
        }

        return JsonText.obj()
            .put("version", VERSION)
            .raw("engine", engine.render())
            .raw("place", place.render())
            .objects("cities", cities)
            .put("theme", s.theme)
            .put("units", s.units)
            .put("twentyFourHour", s.twentyFourHour)
            .put("animate", s.animate)
            .put("volume", s.volume)
            .put("fadeSeconds", s.fadeSeconds)
            .put("vibrate", s.vibrate)
            .objects("alarms", alarms)
            .render()
    }

    // -- reading ----------------------------------------------------------

    fun decode(text: String?): AppState {
        val root = Json.asObject(Json.parseOrNull(text))
        if (root.isEmpty()) return AppState()
        return AppState(
            settings = settingsFrom(root),
            alarms = alarmsFrom(root),
        )
    }

    private fun settingsFrom(root: Map<String, Any?>): AppSettings {
        val fallback = AppSettings()
        val engineRaw = Json.asObject(root["engine"])
        val defaults = fallback.engine

        val engine = EngineSettings(
            snowThresholdInches = double(engineRaw["snowThresholdInches"],
                defaults.snowThresholdInches, 0.05, 12.0),
            iceTriggersAlone = bool(engineRaw["iceTriggersAlone"],
                defaults.iceTriggersAlone),
            scaleWithSeverity = bool(engineRaw["scaleWithSeverity"],
                defaults.scaleWithSeverity),
            wakeEarlyOnDataFailure = bool(engineRaw["wakeEarlyOnDataFailure"],
                defaults.wakeEarlyOnDataFailure),
            windowStartHour = int(engineRaw["windowStartHour"],
                defaults.windowStartHour, 12, 23),
            checkLeadMinutes = int(engineRaw["checkLeadMinutes"],
                defaults.checkLeadMinutes, 15, 720),
            recheckEveryMinutes = int(engineRaw["recheckEveryMinutes"],
                defaults.recheckEveryMinutes, 5, 240),
            missedAlarmGraceMinutes = int(engineRaw["missedAlarmGraceMinutes"],
                defaults.missedAlarmGraceMinutes, 1, 240),
        )

        val placeRaw = Json.asObject(root["place"])
        val place = if (placeRaw.isEmpty()) fallback.place else Place(
            name = string(placeRaw["name"], fallback.place.name),
            latitude = double(placeRaw["latitude"], fallback.place.latitude,
                -90.0, 90.0),
            longitude = double(placeRaw["longitude"], fallback.place.longitude,
                -180.0, 180.0),
            timezone = string(placeRaw["timezone"], fallback.place.timezone),
        )

        val cityList = Json.asList(root["cities"]).mapNotNull { entry ->
            val row = Json.asObject(entry)
            val name = Json.asString(row["name"])?.takeIf { it.isNotBlank() }
            val zone = Json.asString(row["timezone"])?.takeIf { it.isNotBlank() }
            if (name == null || zone == null) null else City(name, zone)
        }

        return AppSettings(
            engine = engine,
            place = place,
            // An empty list is a real choice - they removed every city.
            // Only a missing key falls back to the defaults.
            cities = if (root.containsKey("cities")) cityList else fallback.cities,
            theme = oneOf(root["theme"], AppSettings.THEMES, fallback.theme),
            units = oneOf(root["units"], AppSettings.UNITS, fallback.units),
            twentyFourHour = bool(root["twentyFourHour"], fallback.twentyFourHour),
            animate = bool(root["animate"], fallback.animate),
            volume = int(root["volume"], fallback.volume, 0, 100),
            fadeSeconds = nearestFade(root["fadeSeconds"], fallback.fadeSeconds),
            vibrate = bool(root["vibrate"], fallback.vibrate),
        )
    }

    private fun alarmsFrom(root: Map<String, Any?>): List<Alarm> {
        if (!root.containsKey("alarms")) return AppState().alarms
        val rows = Json.asList(root["alarms"])
        val seen = HashSet<String>()
        val out = ArrayList<Alarm>(rows.size)
        for (entry in rows) {
            val row = Json.asObject(entry)
            if (row.isEmpty()) continue
            // Two alarms sharing an id would collide in the pending-intent
            // table and in the engine's fired map, so the later one is
            // given a fresh one rather than dropped.
            var id = Json.asString(row["id"])?.takeIf { it.isNotBlank() }
                ?: newAlarmId()
            if (!seen.add(id)) {
                id = newAlarmId()
                seen.add(id)
            }
            out.add(
                Alarm(
                    id = id,
                    label = string(row["label"], "Alarm"),
                    hour = int(row["hour"], 6, 0, 23),
                    minute = int(row["minute"], 30, 0, 59),
                    days = Json.asList(row["days"]).mapNotNull { Json.asInt(it) }
                        .filter { it in 0..6 }.distinct().sorted(),
                    dates = Json.asList(row["dates"])
                        .mapNotNull { Json.asString(it) }
                        .filter { parseDate(it) != null }.distinct().sorted(),
                    enabled = bool(row["enabled"], true),
                    snowAware = bool(row["snowAware"], true),
                    earlyOffsetMinutes = int(row["earlyOffsetMinutes"], 30, 0, 180),
                    snoozeMinutes = nearestSnooze(Json.asInt(row["snoozeMinutes"])
                        ?: DEFAULT_SNOOZE),
                    sound = oneOf(row["sound"], Tones.ORDER.map { it.key },
                        Tones.DEFAULT_KEY),
                )
            )
        }
        return out
    }

    // -- coercions ---------------------------------------------------------

    private fun bool(value: Any?, fallback: Boolean): Boolean = when (value) {
        is Boolean -> value
        is Double -> value != 0.0
        is String -> value.equals("true", true) || value == "1"
        else -> fallback
    }

    private fun int(value: Any?, fallback: Int, low: Int, high: Int): Int =
        (Json.asInt(value) ?: fallback).coerceIn(low, high)

    private fun double(value: Any?, fallback: Double, low: Double,
                       high: Double): Double {
        val raw = Json.asDouble(value) ?: return fallback
        if (raw.isNaN() || raw.isInfinite()) return fallback
        return raw.coerceIn(low, high)
    }

    private fun string(value: Any?, fallback: String): String =
        Json.asString(value)?.takeIf { it.isNotBlank() } ?: fallback

    private fun oneOf(value: Any?, allowed: List<String>, fallback: String): String {
        val text = Json.asString(value) ?: return fallback
        return if (text in allowed) text else fallback
    }

    private fun nearestFade(value: Any?, fallback: Int): Int {
        val wanted = Json.asInt(value) ?: return fallback
        return Tones.FADE_CHOICES.minByOrNull { Math.abs(it - wanted) } ?: fallback
    }
}

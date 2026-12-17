package com.hobochocolate.weatherornot.core

import java.time.LocalDateTime
import java.time.format.DateTimeFormatter

/**
 * The engine's working state, written down.
 *
 * On a desktop the engine lives for as long as the window does. On a phone
 * it does not: the forecast is checked at twenty to four, the alarm rings
 * at six, and in between the process is almost certainly gone. Whatever
 * the check worked out has to be on disk by the time the alarm goes off,
 * or the phone wakes someone at the normal time on a snow morning and
 * never tells them why.
 *
 * What has to survive:
 *
 *  - the decision and the window it was made for, so the alarm that rings
 *    early can say what it saw
 *  - which alarms have already gone off, so a dismissed alarm stays
 *    dismissed through a restart
 *  - any snooze that is still counting
 *
 * It is in `:core` rather than in the app because a round trip through
 * text is exactly the kind of thing that works until a null shows up, and
 * down here the conformance suite exercises it on every push.
 */
object EngineState {

    private val STAMP: DateTimeFormatter =
        DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss")

    fun save(engine: Engine): String {
        val out = JsonText.obj()

        engine.lastCheckAt?.let { out.put("lastCheckAt", STAMP.format(it)) }

        val decision = engine.decision
        val window = engine.decisionWindow
        if (decision != null && window != null) {
            out.raw("decision", JsonText.obj()
                .put("trigger", decision.trigger)
                .put("severity", decision.severity)
                .put("extraMinutes", decision.extraMinutes)
                .put("dataOk", decision.dataOk)
                .put("headline", decision.headline)
                .put("totalSnowCm", decision.totalSnowCm)
                .put("depthChangeCm", decision.depthChangeCm)
                .put("iceSeen", decision.iceSeen)
                .put("hoursConsidered", decision.hoursConsidered)
                .strings("reasons", decision.reasons)
                .render())
            out.put("windowStart", STAMP.format(window.first))
            out.put("windowEnd", STAMP.format(window.second))
        }

        out.raw("fired", mapToJson(engine.firedSnapshot()))
        out.raw("snoozes", mapToJson(engine.snoozeSnapshot()))
        return out.render()
    }

    /** Put [text] back into [engine]. Anything unreadable is simply dropped. */
    fun restore(engine: Engine, text: String?) {
        val root = Json.asObject(Json.parseOrNull(text))
        if (root.isEmpty()) return

        val raw = Json.asObject(root["decision"])
        val start = moment(root["windowStart"])
        val end = moment(root["windowEnd"])
        if (raw.isNotEmpty() && start != null && end != null) {
            engine.noteDecision(
                Decide.Decision(
                    trigger = Json.asDouble(raw["trigger"]) != null ||
                        raw["trigger"] == true,
                    severity = Json.asString(raw["severity"]) ?: "none",
                    extraMinutes = Json.asInt(raw["extraMinutes"]) ?: 0,
                    reasons = Json.asList(raw["reasons"])
                        .mapNotNull { Json.asString(it) },
                    dataOk = raw["dataOk"] != false,
                    headline = Json.asString(raw["headline"]).orEmpty(),
                    totalSnowCm = Json.asDouble(raw["totalSnowCm"]) ?: 0.0,
                    depthChangeCm = Json.asDouble(raw["depthChangeCm"]) ?: 0.0,
                    iceSeen = raw["iceSeen"] == true,
                    hoursConsidered = Json.asInt(raw["hoursConsidered"]) ?: 0,
                ),
                Pair(start, end),
            )
        }

        moment(root["lastCheckAt"])?.let { engine.restoreLastCheckAt(it) }
        engine.restoreFired(mapFrom(root["fired"]))
        engine.restoreSnoozes(mapFrom(root["snoozes"]))
    }

    private fun mapToJson(values: Map<String, LocalDateTime>): String {
        val out = JsonText.obj()
        // Sorted, so the saved file only changes when the state does.
        values.keys.sorted().forEach { key ->
            out.put(key, STAMP.format(values.getValue(key)))
        }
        return out.render()
    }

    private fun mapFrom(value: Any?): Map<String, LocalDateTime> {
        val out = LinkedHashMap<String, LocalDateTime>()
        Json.asObject(value).forEach { (key, raw) ->
            moment(raw)?.let { out[key] = it }
        }
        return out
    }

    private fun moment(value: Any?): LocalDateTime? {
        val text = Json.asString(value) ?: return null
        return try {
            LocalDateTime.parse(text, STAMP)
        } catch (error: Exception) {
            null
        }
    }
}

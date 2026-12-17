// GENERATED FILE - do not edit by hand.
//
// Written by tools/make_parity_vectors.py from the Python desktop app, which
// is the reference implementation. Every case below was run through the
// Python and its answer recorded here; ParityTest.kt runs the same cases
// through the Kotlin port and insists on the same answers.
//
// If a rule in RULES.md changes: change the Python, regenerate this file,
// then make the Kotlin pass again.
//
// Regenerate with:  python3 tools/make_parity_vectors.py
// Deliberately no timestamp in here: CI checks that re-running the
// generator produces no diff, and a date would break that every midnight.
//
// The same cases are written to web/parity-vectors.json for the browser
// build, from the same data, so all three are asked the same questions.

package com.hobochocolate.weatherornot.core

object ParityVectors {

    /** A moon phase at a moment in UTC. */
    data class M(val instant: String, val lit: Double, val name: String,
                 val waxing: Boolean)

    /** One hour of weather. */
    data class H(val time: String, val tempC: Double?, val precipMm: Double?,
                 val snowCm: Double?, val depthCm: Double?, val code: Int?)

    /** Thresholds the case was judged with. */
    data class T(val snowCm: Double, val iceAlone: Boolean,
                 val wakeOnFailure: Boolean, val moderateBonus: Int,
                 val heavyBonus: Int)

    /** A decision case and the answer Python gave. */
    data class D(val label: String, val hours: List<H>, val windowStart: String,
                 val windowEnd: String, val thresholds: T, val dataOk: Boolean,
                 val trigger: Boolean, val severity: String,
                 val extraMinutes: Int, val totalSnowCm: Double,
                 val depthChangeCm: Double, val iceSeen: Boolean,
                 val hoursConsidered: Int)

    /** An alarm case and the answer Python gave. */
    data class A(val label: String, val hour: Int, val minute: Int,
                 val days: List<Int>, val dates: List<String>,
                 val enabled: Boolean, val snowAware: Boolean,
                 val earlyOffset: Int, val snooze: Int, val now: String,
                 val next: String?, val earliest: String?,
                 val scheduleText: String, val timeText: String)

    /** An alarm as an engine case sets it up. */
    data class A2(val id: String, val hour: Int, val minute: Int,
                  val days: List<Int>, val snowAware: Boolean,
                  val earlyOffset: Int, val label: String)

    /** One alarm's expected ringing time. */
    data class G(val id: String, val normalAt: String, val targetAt: String,
                 val early: Boolean)

    /** An engine case and the answer Python gave. */
    data class E(val label: String, val alarms: List<A2>,
                 val snowThresholdInches: Double, val scaleWithSeverity: Boolean,
                 val windowStartHour: Int, val checkLeadMinutes: Int,
                 val graceMinutes: Int,
                 val decisionSeverity: String?, val decisionTrigger: Boolean,
                 val decisionExtra: Int,
                 val now: String, val windowStart: String?,
                 val windowEnd: String?, val targets: List<G>,
                 val statusLine: String)

    /** A duration and how Python formatted it. */
    data class F(val seconds: Double, val tenths: Boolean, val text: String)

    /** One step of a countdown script. */
    data class C(val action: String, val amount: Double, val remaining: Double,
                 val state: String, val fired: Boolean, val progress: Double)

    /** One stopwatch lap. */
    data class L(val advance: Double, val a: Double?, val b: Double?)

    /** An alarm as a ringing case sets it up. */
    data class A3(val id: String, val hour: Int, val minute: Int,
                  val days: List<Int>, val dates: List<String>,
                  val enabled: Boolean, val snowAware: Boolean,
                  val earlyOffset: Int, val label: String)

    /** A moment, and which alarms Python said were ringing at it. */
    data class S(val now: String, val dueIds: List<String>)

    /** Does it actually go off? */
    data class R(val label: String, val alarms: List<A3>,
                 val graceMinutes: Int, val windowStartHour: Int,
                 val checkLeadMinutes: Int, val snowThresholdInches: Double,
                 val scaleWithSeverity: Boolean,
                 val decisionSeverity: String?, val decisionTrigger: Boolean,
                 val decisionExtra: Int, val decisionNotedAt: String?,
                 val steps: List<S>)

    /** One step of an alarm tone: hertz (0 is silence) and seconds. */
    data class P(val hz: Double, val seconds: Double)

    /** An alarm tone, as the Python defines it. */
    data class N(val key: String, val label: String, val note: String,
                 val pattern: List<P>, val steps: Int, val cycleSeconds: Double)

    /** A raw Open-Meteo response and the samples Python read out of it. */
    data class W(val label: String, val json: String, val samples: List<H>)

    val moon: List<M> = listOf(
        M("2026-12-01T06:08:00", 0.50163, "Last quarter", false),
        M("2026-12-09T00:51:00", 2e-06, "New moon", false),
        M("2026-12-17T05:42:00", 0.501513, "First quarter", true),
        M("2026-12-24T01:28:00", 0.999995, "Full moon", false),
        M("2026-12-30T18:59:00", 0.50057, "Last quarter", false),
        M("2026-01-03T12:00:00", 0.999916, "Full moon", true),
        M("2026-01-12T19:00:00", 0.302708, "Waning crescent", false),
        M("2026-01-22T02:00:00", 0.108504, "Waxing crescent", true),
        M("2026-01-31T09:00:00", 0.968279, "Waxing gibbous", true),
        M("2026-02-09T16:00:00", 0.48789, "Last quarter", false),
        M("2026-02-18T23:00:00", 0.024755, "Waxing crescent", true),
        M("2026-02-28T06:00:00", 0.877622, "Waxing gibbous", true),
        M("2026-03-09T13:00:00", 0.674112, "Waning gibbous", false),
        M("2026-03-18T20:00:00", 0.000573, "New moon", true),
        M("2026-03-28T03:00:00", 0.748553, "Waxing gibbous", true),
        M("2026-04-06T10:00:00", 0.831747, "Waning gibbous", false),
        M("2026-04-15T17:00:00", 0.04274, "Waning crescent", false),
        M("2026-04-25T00:00:00", 0.597843, "Waxing gibbous", true),
        M("2026-05-04T07:00:00", 0.940998, "Waning gibbous", false),
        M("2026-05-13T14:00:00", 0.144644, "Waning crescent", false),
        M("2026-05-22T21:00:00", 0.436881, "Waxing crescent", true),
        M("2026-06-01T04:00:00", 0.994378, "Full moon", false),
        M("2026-06-10T11:00:00", 0.286238, "Waning crescent", false),
        M("2026-06-19T18:00:00", 0.277818, "Waxing crescent", true),
        M("2026-06-29T01:00:00", 0.991588, "Full moon", true),
        M("2026-07-08T08:00:00", 0.443697, "Waning crescent", false),
        M("2026-07-17T15:00:00", 0.138686, "Waxing crescent", true),
        M("2026-07-26T22:00:00", 0.933838, "Waxing gibbous", true),
        M("2026-08-05T05:00:00", 0.599687, "Waning gibbous", false),
        M("2026-08-14T12:00:00", 0.040923, "Waxing crescent", true),
        M("2026-08-23T19:00:00", 0.823477, "Waxing gibbous", true),
        M("2026-09-02T02:00:00", 0.744856, "Waning gibbous", false),
        M("2026-09-11T09:00:00", 0.000649, "New moon", false),
        M("2026-09-20T16:00:00", 0.668706, "Waxing gibbous", true),
        M("2026-09-29T23:00:00", 0.870896, "Waning gibbous", false),
        M("2026-10-09T06:00:00", 0.022361, "Waning crescent", false),
        M("2026-10-18T13:00:00", 0.487806, "First quarter", true),
        M("2026-10-27T20:00:00", 0.962908, "Waning gibbous", false),
        M("2026-11-06T03:00:00", 0.100797, "Waning crescent", false),
        M("2026-11-15T10:00:00", 0.307149, "Waxing crescent", true),
        M("2026-11-24T17:00:00", 0.999931, "Full moon", false),
        M("2026-12-04T00:00:00", 0.226793, "Waning crescent", false),
        M("2026-12-13T07:00:00", 0.153537, "Waxing crescent", true),
        M("2026-12-22T14:00:00", 0.966629, "Waxing gibbous", true),
        M("2026-12-31T21:00:00", 0.389301, "Waning crescent", false)
    )

    val decisions: List<D> = listOf(
        D(
            "clear night",
            listOf(H("2026-12-09T20:00:00", -5.0, 0.0, 0.0, null, 0), H("2026-12-09T21:00:00", -5.0, 0.0, 0.0, null, 0), H("2026-12-09T22:00:00", -5.0, 0.0, 0.0, null, 0), H("2026-12-09T23:00:00", -5.0, 0.0, 0.0, null, 0), H("2026-12-10T00:00:00", -5.0, 0.0, 0.0, null, 0), H("2026-12-10T01:00:00", -5.0, 0.0, 0.0, null, 0), H("2026-12-10T02:00:00", -5.0, 0.0, 0.0, null, 0), H("2026-12-10T03:00:00", -5.0, 0.0, 0.0, null, 0), H("2026-12-10T04:00:00", -5.0, 0.0, 0.0, null, 0), H("2026-12-10T05:00:00", -5.0, 0.0, 0.0, null, 0)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            false, "none", 0, 0.0, 0.0, false, 10
        ),
        D(
            "cold but dry",
            listOf(H("2026-12-09T20:00:00", -20.0, 0.0, 0.0, null, 1), H("2026-12-09T21:00:00", -20.0, 0.0, 0.0, null, 1), H("2026-12-09T22:00:00", -20.0, 0.0, 0.0, null, 1), H("2026-12-09T23:00:00", -20.0, 0.0, 0.0, null, 1), H("2026-12-10T00:00:00", -20.0, 0.0, 0.0, null, 1), H("2026-12-10T01:00:00", -20.0, 0.0, 0.0, null, 1), H("2026-12-10T02:00:00", -20.0, 0.0, 0.0, null, 1), H("2026-12-10T03:00:00", -20.0, 0.0, 0.0, null, 1), H("2026-12-10T04:00:00", -20.0, 0.0, 0.0, null, 1), H("2026-12-10T05:00:00", -20.0, 0.0, 0.0, null, 1)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            false, "none", 0, 0.0, 0.0, false, 10
        ),
        D(
            "rain above freezing",
            listOf(H("2026-12-09T20:00:00", 6.0, 2.0, 0.0, null, 61), H("2026-12-09T21:00:00", 6.0, 2.0, 0.0, null, 61), H("2026-12-09T22:00:00", 6.0, 2.0, 0.0, null, 61), H("2026-12-09T23:00:00", 6.0, 2.0, 0.0, null, 61), H("2026-12-10T00:00:00", 6.0, 2.0, 0.0, null, 61), H("2026-12-10T01:00:00", 6.0, 2.0, 0.0, null, 61), H("2026-12-10T02:00:00", 6.0, 2.0, 0.0, null, 61), H("2026-12-10T03:00:00", 6.0, 2.0, 0.0, null, 61), H("2026-12-10T04:00:00", 6.0, 2.0, 0.0, null, 61), H("2026-12-10T05:00:00", 6.0, 2.0, 0.0, null, 61)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            false, "none", 0, 0.0, 0.0, false, 10
        ),
        D(
            "light snow over the threshold",
            listOf(H("2026-12-09T20:00:00", -3.0, 0.3, 0.0, null, 71), H("2026-12-09T21:00:00", -3.0, 0.3, 0.0, null, 71), H("2026-12-09T22:00:00", -3.0, 0.3, 0.0, null, 71), H("2026-12-09T23:00:00", -3.0, 0.3, 1.2, null, 71), H("2026-12-10T00:00:00", -3.0, 0.3, 0.0, null, 71), H("2026-12-10T01:00:00", -3.0, 0.3, 0.0, null, 71), H("2026-12-10T02:00:00", -3.0, 0.3, 0.0, null, 71), H("2026-12-10T03:00:00", -3.0, 0.3, 0.0, null, 71), H("2026-12-10T04:00:00", -3.0, 0.3, 0.0, null, 71), H("2026-12-10T05:00:00", -3.0, 0.3, 0.0, null, 71)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            true, "light", 0, 1.2, 0.0, false, 10
        ),
        D(
            "heavy snow",
            listOf(H("2026-12-09T20:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-09T21:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-09T22:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-09T23:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T00:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T01:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T02:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T03:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T04:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T05:00:00", -4.0, 1.0, 1.0, null, 75)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            true, "heavy", 20, 10.0, 0.0, false, 10
        ),
        D(
            "moderate snow",
            listOf(H("2026-12-09T20:00:00", -4.0, 0.4, 0.25, null, 73), H("2026-12-09T21:00:00", -4.0, 0.4, 0.25, null, 73), H("2026-12-09T22:00:00", -4.0, 0.4, 0.25, null, 73), H("2026-12-09T23:00:00", -4.0, 0.4, 0.25, null, 73), H("2026-12-10T00:00:00", -4.0, 0.4, 0.25, null, 73), H("2026-12-10T01:00:00", -4.0, 0.4, 0.25, null, 73), H("2026-12-10T02:00:00", -4.0, 0.4, 0.25, null, 73), H("2026-12-10T03:00:00", -4.0, 0.4, 0.25, null, 73), H("2026-12-10T04:00:00", -4.0, 0.4, 0.25, null, 73), H("2026-12-10T05:00:00", -4.0, 0.4, 0.25, null, 73)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            true, "moderate", 10, 2.5, 0.0, false, 10
        ),
        D(
            "freezing rain alone",
            listOf(H("2026-12-09T20:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-09T21:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-09T22:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-09T23:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-10T00:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-10T01:00:00", -1.0, 0.5, 0.0, null, 67), H("2026-12-10T02:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-10T03:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-10T04:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-10T05:00:00", -1.0, 0.5, 0.0, null, 0)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            true, "moderate", 10, 0.0, 0.0, true, 10
        ),
        D(
            "freezing rain with ice rule off",
            listOf(H("2026-12-09T20:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-09T21:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-09T22:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-09T23:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-10T00:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-10T01:00:00", -1.0, 0.5, 0.0, null, 67), H("2026-12-10T02:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-10T03:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-10T04:00:00", -1.0, 0.5, 0.0, null, 0), H("2026-12-10T05:00:00", -1.0, 0.5, 0.0, null, 0)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, false, false, 10, 20),
            true,
            false, "none", 0, 0.0, 0.0, true, 10
        ),
        D(
            "ice plus snow",
            listOf(H("2026-12-09T20:00:00", -2.0, 0.6, 0.3, null, 71), H("2026-12-09T21:00:00", -2.0, 0.6, 0.3, null, 71), H("2026-12-09T22:00:00", -2.0, 0.6, 0.3, null, 71), H("2026-12-09T23:00:00", -2.0, 0.6, 0.3, null, 71), H("2026-12-10T00:00:00", -2.0, 0.6, 0.3, null, 66), H("2026-12-10T01:00:00", -2.0, 0.6, 0.3, null, 71), H("2026-12-10T02:00:00", -2.0, 0.6, 0.3, null, 71), H("2026-12-10T03:00:00", -2.0, 0.6, 0.3, null, 71), H("2026-12-10T04:00:00", -2.0, 0.6, 0.3, null, 71), H("2026-12-10T05:00:00", -2.0, 0.6, 0.3, null, 71)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            true, "heavy", 20, 3.0, 0.0, true, 10
        ),
        D(
            "glaze with no snow code",
            listOf(H("2026-12-09T20:00:00", -0.5, 0.0, 0.0, null, 51), H("2026-12-09T21:00:00", -0.5, 0.0, 0.0, null, 51), H("2026-12-09T22:00:00", -0.5, 0.0, 0.0, null, 51), H("2026-12-09T23:00:00", -0.5, 0.0, 0.0, null, 51), H("2026-12-10T00:00:00", -0.5, 0.6, 0.0, null, 51), H("2026-12-10T01:00:00", -0.5, 0.0, 0.0, null, 51), H("2026-12-10T02:00:00", -0.5, 0.0, 0.0, null, 51), H("2026-12-10T03:00:00", -0.5, 0.0, 0.0, null, 51), H("2026-12-10T04:00:00", -0.5, 0.0, 0.0, null, 51), H("2026-12-10T05:00:00", -0.5, 0.0, 0.0, null, 51)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            true, "light", 0, 0.0, 0.0, false, 10
        ),
        D(
            "deepening snowpack",
            listOf(H("2026-12-09T20:00:00", -6.0, 0.0, 0.0, 5.0, 0), H("2026-12-09T21:00:00", -6.0, 0.0, 0.0, 5.3, 0), H("2026-12-09T22:00:00", -6.0, 0.0, 0.0, 5.6, 0), H("2026-12-09T23:00:00", -6.0, 0.0, 0.0, 5.9, 0), H("2026-12-10T00:00:00", -6.0, 0.0, 0.0, 6.2, 0), H("2026-12-10T01:00:00", -6.0, 0.0, 0.0, 6.5, 0), H("2026-12-10T02:00:00", -6.0, 0.0, 0.0, 6.8, 0), H("2026-12-10T03:00:00", -6.0, 0.0, 0.0, 7.1, 0), H("2026-12-10T04:00:00", -6.0, 0.0, 0.0, 7.4, 0), H("2026-12-10T05:00:00", -6.0, 0.0, 0.0, 7.7, 0)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            true, "light", 0, 0.0, 2.7, false, 10
        ),
        D(
            "a dusting under the threshold",
            listOf(H("2026-12-09T20:00:00", -3.0, null, 0.0, null, 71), H("2026-12-09T21:00:00", -3.0, null, 0.0, null, 71), H("2026-12-09T22:00:00", -3.0, null, 0.7, null, 71), H("2026-12-09T23:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T00:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T01:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T02:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T03:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T04:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T05:00:00", -3.0, null, 0.0, null, 71)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            true, "light", 0, 0.7, 0.0, false, 10
        ),
        D(
            "snow outside the window",
            listOf(H("2026-12-09T10:00:00", -3.0, null, 4.0, null, 75), H("2026-12-09T11:00:00", -3.0, null, 4.0, null, 75), H("2026-12-09T12:00:00", -3.0, null, 4.0, null, 75), H("2026-12-09T13:00:00", -3.0, null, 4.0, null, 75), H("2026-12-09T14:00:00", -3.0, null, 4.0, null, 75)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            false, "none", 0, 0.0, 0.0, false, 0
        ),
        D(
            "all fields missing",
            listOf(H("2026-12-09T20:00:00", null, null, null, null, null), H("2026-12-09T21:00:00", null, null, null, null, null), H("2026-12-09T22:00:00", null, null, null, null, null), H("2026-12-09T23:00:00", null, null, null, null, null), H("2026-12-10T00:00:00", null, null, null, null, null), H("2026-12-10T01:00:00", null, null, null, null, null)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            true,
            false, "none", 0, 0.0, 0.0, false, 6
        ),
        D(
            "quarter inch threshold",
            listOf(H("2026-12-09T20:00:00", -3.0, null, 0.0, null, 71), H("2026-12-09T21:00:00", -3.0, null, 0.0, null, 71), H("2026-12-09T22:00:00", -3.0, null, 0.7, null, 71), H("2026-12-09T23:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T00:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T01:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T02:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T03:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T04:00:00", -3.0, null, 0.0, null, 71), H("2026-12-10T05:00:00", -3.0, null, 0.0, null, 71)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(0.635, true, false, 10, 20),
            true,
            true, "light", 0, 0.7, 0.0, false, 10
        ),
        D(
            "heavy snow without scaling",
            listOf(H("2026-12-09T20:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-09T21:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-09T22:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-09T23:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T00:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T01:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T02:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T03:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T04:00:00", -4.0, 1.0, 1.0, null, 75), H("2026-12-10T05:00:00", -4.0, 1.0, 1.0, null, 75)),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 0, 0),
            true,
            true, "heavy", 0, 10.0, 0.0, false, 10
        ),
        D(
            "fetch failed",
            listOf(),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, false, 10, 20),
            false,
            false, "none", 0, 0.0, 0.0, false, 0
        ),
        D(
            "fetch failed, wake anyway",
            listOf(),
            "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            T(1.0, true, true, 10, 20),
            false,
            true, "light", 0, 0.0, 0.0, false, 0
        )
    )

    val alarms: List<A> = listOf(
        A("weekday repeat, later today", 6, 30, listOf(0, 1, 2, 3, 4), listOf(), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-10T06:30:00", "2026-12-10T06:00:00", "Mon-Fri", "6:30 AM"),
        A("weekday repeat, already gone", 2, 0, listOf(0, 1, 2, 3, 4), listOf(), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-11T02:00:00", "2026-12-11T01:30:00", "Mon-Fri", "2:00 AM"),
        A("weekend only", 9, 0, listOf(5, 6), listOf(), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-12T09:00:00", "2026-12-12T08:30:00", "Weekends", "9:00 AM"),
        A("every day", 7, 15, listOf(0, 1, 2, 3, 4, 5, 6), listOf(), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-10T07:15:00", "2026-12-10T06:45:00", "Every day", "7:15 AM"),
        A("single date", 4, 15, listOf(), listOf("2026-12-24"), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-24T04:15:00", "2026-12-24T03:45:00", "Dec 24", "4:15 AM"),
        A("date sooner than repeat", 5, 0, listOf(0), listOf("2026-12-11"), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-11T05:00:00", "2026-12-11T04:30:00", "Mon  -  Dec 11", "5:00 AM"),
        A("repeat sooner than date", 5, 0, listOf(4), listOf("2026-12-25"), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-11T05:00:00", "2026-12-11T04:30:00", "Fri  -  Dec 25", "5:00 AM"),
        A("one shot later today", 7, 0, listOf(), listOf(), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-10T07:00:00", "2026-12-10T06:30:00", "Once", "7:00 AM"),
        A("one shot already gone", 1, 0, listOf(), listOf(), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-11T01:00:00", "2026-12-11T00:30:00", "Once", "1:00 AM"),
        A("disabled", 6, 0, listOf(0, 1, 2, 3, 4), listOf(), false, true, 30, 5, "2026-12-10T03:00:00", null, null, "Mon-Fri", "6:00 AM"),
        A("all dates in the past", 6, 0, listOf(), listOf("2026-12-01"), true, true, 30, 5, "2026-12-10T03:00:00", null, null, "Dec 1", "6:00 AM"),
        A("mixed past and future dates", 6, 0, listOf(), listOf("2026-12-01", "2026-12-25"), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-25T06:00:00", "2026-12-25T05:30:00", "Dec 1, Dec 25", "6:00 AM"),
        A("snooze snaps from nine", 6, 0, listOf(0), listOf(), true, true, 30, 10, "2026-12-10T03:00:00", "2026-12-14T06:00:00", "2026-12-14T05:30:00", "Mon", "6:00 AM"),
        A("snooze snaps from seven", 6, 0, listOf(0), listOf(), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-14T06:00:00", "2026-12-14T05:30:00", "Mon", "6:00 AM"),
        A("snooze snaps from forty five", 6, 0, listOf(0), listOf(), true, true, 30, 30, "2026-12-10T03:00:00", "2026-12-14T06:00:00", "2026-12-14T05:30:00", "Mon", "6:00 AM"),
        A("midnight", 0, 0, listOf(0, 1, 2, 3, 4, 5, 6), listOf(), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-11T00:00:00", "2026-12-10T23:30:00", "Every day", "12:00 AM"),
        A("noon", 12, 0, listOf(0, 1, 2, 3, 4, 5, 6), listOf(), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-10T12:00:00", "2026-12-10T11:30:00", "Every day", "12:00 PM"),
        A("out of range values", 23, 59, listOf(0, 3), listOf(), true, true, 30, 5, "2026-12-10T03:00:00", "2026-12-10T23:59:00", "2026-12-10T23:29:00", "Mon Thu", "11:59 PM"),
        A("early offset applied", 6, 30, listOf(0, 1, 2, 3, 4), listOf(), true, true, 45, 5, "2026-12-10T03:00:00", "2026-12-10T06:30:00", "2026-12-10T05:45:00", "Mon-Fri", "6:30 AM"),
        A("early offset ignored when fixed", 6, 30, listOf(0, 1, 2, 3, 4), listOf(), true, false, 45, 5, "2026-12-10T03:00:00", "2026-12-10T06:30:00", "2026-12-10T06:30:00", "Mon-Fri", "6:30 AM")
    )

    val engines: List<E> = listOf(
        E(
            "one snow-aware alarm, no forecast yet",
            listOf(A2("work", 6, 30, listOf(0, 1, 2, 3, 4), true, 30, "Work")),
            0.4, true, 20, 120, 45,
            null, false, 0,
            "2026-12-10T02:00:00", "2026-12-09T20:00:00", "2026-12-10T05:40:00",
            listOf(G("work", "2026-12-10T06:30:00", "2026-12-10T06:30:00", false)),
            "Forecast check at 3:40 am"
        ),
        E(
            "snow day, heavy",
            listOf(A2("work", 6, 30, listOf(0, 1, 2, 3, 4), true, 30, "Work")),
            0.4, true, 20, 120, 45,
            "heavy", true, 20,
            "2026-12-10T02:00:00", "2026-12-09T20:00:00", "2026-12-10T05:40:00",
            listOf(G("work", "2026-12-10T06:30:00", "2026-12-10T05:40:00", true)),
            "Snow day - Work rings 50 min early"
        ),
        E(
            "clear night",
            listOf(A2("work", 6, 30, listOf(0, 1, 2, 3, 4), true, 30, "Work")),
            0.4, true, 20, 120, 45,
            "none", false, 0,
            "2026-12-10T02:00:00", "2026-12-09T20:00:00", "2026-12-10T05:40:00",
            listOf(G("work", "2026-12-10T06:30:00", "2026-12-10T06:30:00", false)),
            "Clear overnight - normal alarm"
        ),
        E(
            "a fixed alarm is never moved",
            listOf(A2("work", 6, 30, listOf(0, 1, 2, 3, 4), true, 30, "Work"), A2("gym", 5, 0, listOf(0, 1, 2, 3, 4), false, 30, "Gym")),
            0.4, true, 20, 120, 45,
            "heavy", true, 20,
            "2026-12-10T02:00:00", "2026-12-09T20:00:00", "2026-12-10T05:40:00",
            listOf(G("gym", "2026-12-10T05:00:00", "2026-12-10T05:00:00", false), G("work", "2026-12-10T06:30:00", "2026-12-10T05:40:00", true)),
            "Snow day - Work rings 50 min early"
        ),
        E(
            "earliest snow-aware alarm sets the window",
            listOf(A2("a", 7, 0, listOf(0, 1, 2, 3, 4), true, 30, "Late"), A2("b", 6, 0, listOf(0, 1, 2, 3, 4), true, 30, "Early")),
            0.4, true, 20, 120, 45,
            null, false, 0,
            "2026-12-10T02:00:00", "2026-12-09T20:00:00", "2026-12-10T05:10:00",
            listOf(G("b", "2026-12-10T06:00:00", "2026-12-10T06:00:00", false), G("a", "2026-12-10T07:00:00", "2026-12-10T07:00:00", false)),
            "Forecast check at 3:10 am"
        ),
        E(
            "scaling off",
            listOf(A2("work", 6, 30, listOf(0, 1, 2, 3, 4), true, 30, "Work")),
            0.4, false, 20, 120, 45,
            "heavy", true, 0,
            "2026-12-10T02:00:00", "2026-12-09T20:00:00", "2026-12-10T06:00:00",
            listOf(G("work", "2026-12-10T06:30:00", "2026-12-10T06:00:00", true)),
            "Snow day - Work rings 30 min early"
        ),
        E(
            "no snow-aware alarm at all",
            listOf(A2("gym", 5, 0, listOf(0, 1, 2, 3, 4), false, 30, "Gym")),
            0.4, true, 20, 120, 45,
            null, false, 0,
            "2026-12-10T02:00:00", null, null,
            listOf(G("gym", "2026-12-10T05:00:00", "2026-12-10T05:00:00", false)),
            "Snow checks off for every alarm"
        ),
        E(
            "longer check lead",
            listOf(A2("work", 6, 30, listOf(0, 1, 2, 3, 4), true, 30, "Work")),
            0.4, true, 20, 240, 45,
            null, false, 0,
            "2026-12-10T02:00:00", "2026-12-09T20:00:00", "2026-12-10T05:40:00",
            listOf(G("work", "2026-12-10T06:30:00", "2026-12-10T06:30:00", false)),
            "Checking the forecast"
        )
    )

    val durations: List<F> = listOf(
        F(0.0, false, "0:00"),
        F(5.0, false, "0:05"),
        F(59.0, false, "0:59"),
        F(60.0, false, "1:00"),
        F(300.0, false, "5:00"),
        F(3599.0, false, "59:59"),
        F(3600.0, false, "1:00:00"),
        F(3725.0, false, "1:02:05"),
        F(86399.0, false, "23:59:59"),
        F(-10.0, false, "0:00"),
        F(65.37, true, "1:05.3"),
        F(0.0, true, "0:00.0"),
        F(5.04, true, "0:05.0"),
        F(3600.0, true, "1:00:00.0"),
        F(119.95, true, "1:59.9")
    )

    val countdown: List<C> = listOf(
        C("start", 0.0, 60.0, "running", false, 0.0),
        C("advance", 25.0, 35.0, "running", false, 0.416667),
        C("pause", 0.0, 35.0, "paused", false, 0.416667),
        C("advance", 100.0, 35.0, "paused", false, 0.416667),
        C("resume", 0.0, 35.0, "running", false, 0.416667),
        C("advance", 10.0, 25.0, "running", false, 0.583333),
        C("add", 60.0, 85.0, "running", false, 0.0),
        C("advance", 30.0, 55.0, "running", false, 0.083333),
        C("advance", 100.0, 0.0, "finished", true, 1.0)
    )

    val stopwatch: List<L> = listOf(
        L(5.0, 5.0, 5.0),
        L(9.0, 9.0, 14.0),
        L(6.0, 6.0, 20.0),
        L(4.0, 4.0, 24.0),
        L(0.0, 4.0, 2.0)
    )

    val ringing: List<R> = listOf(
        R(
            "a plain alarm",
            listOf(A3("plain", 6, 30, listOf(0, 1, 2, 3, 4), listOf(), true, false, 30, "Plain")),
            45, 20, 120, 0.4, true,
            null, false, 0, null,
            listOf(S("2026-12-10T06:29:00", listOf()), S("2026-12-10T06:29:59", listOf()), S("2026-12-10T06:30:00", listOf("plain")), S("2026-12-10T06:30:01", listOf("plain")), S("2026-12-10T06:31:00", listOf("plain")), S("2026-12-10T06:40:00", listOf("plain")), S("2026-12-10T07:14:59", listOf("plain")), S("2026-12-10T07:15:00", listOf("plain")), S("2026-12-10T07:15:01", listOf()))
        ),
        R(
            "a snow-aware alarm on a clear night",
            listOf(A3("work", 6, 30, listOf(0, 1, 2, 3, 4), listOf(), true, true, 30, "Work")),
            45, 20, 120, 0.4, true,
            null, false, 0, null,
            listOf(S("2026-12-10T06:29:59", listOf()), S("2026-12-10T06:30:00", listOf("work")), S("2026-12-10T06:35:00", listOf("work")), S("2026-12-10T07:15:01", listOf()))
        ),
        R(
            "a snow-aware alarm on a snow morning",
            listOf(A3("work", 6, 30, listOf(0, 1, 2, 3, 4), listOf(), true, true, 30, "Work")),
            45, 20, 120, 0.4, true,
            "heavy", true, 0, "2026-12-10T02:00:00",
            listOf(S("2026-12-10T05:59:00", listOf()), S("2026-12-10T06:00:00", listOf("work")), S("2026-12-10T06:20:00", listOf("work")), S("2026-12-10T06:45:00", listOf("work")), S("2026-12-10T06:46:00", listOf()), S("2026-12-10T06:50:00", listOf()))
        ),
        R(
            "a disabled alarm never rings",
            listOf(A3("plain", 6, 30, listOf(0, 1, 2, 3, 4), listOf(), false, false, 30, "Plain")),
            45, 20, 120, 0.4, true,
            null, false, 0, null,
            listOf(S("2026-12-10T06:30:00", listOf()), S("2026-12-10T06:35:00", listOf()))
        ),
        R(
            "a shorter grace period",
            listOf(A3("plain", 6, 30, listOf(0, 1, 2, 3, 4), listOf(), true, false, 30, "Plain")),
            5, 20, 120, 0.4, true,
            null, false, 0, null,
            listOf(S("2026-12-10T06:30:00", listOf("plain")), S("2026-12-10T06:34:59", listOf("plain")), S("2026-12-10T06:35:00", listOf("plain")), S("2026-12-10T06:35:01", listOf()))
        ),
        R(
            "late at night, tomorrow's alarm stays put",
            listOf(A3("plain", 6, 30, listOf(0, 1, 2, 3, 4), listOf(), true, false, 30, "Plain")),
            45, 20, 120, 0.4, true,
            null, false, 0, null,
            listOf(S("2026-12-10T23:50:00", listOf()), S("2026-12-11T00:10:00", listOf()))
        ),
        R(
            "a one-off date",
            listOf(A3("trip", 4, 0, listOf(), listOf("2026-12-24"), true, false, 30, "Airport")),
            45, 20, 120, 0.4, true,
            null, false, 0, null,
            listOf(S("2026-12-24T03:59:00", listOf()), S("2026-12-24T04:00:00", listOf("trip")), S("2026-12-24T04:30:00", listOf("trip")), S("2026-12-24T05:00:00", listOf()))
        )
    )

    val tones: List<N> = listOf(
        N("chime", "Chime", "Two tones, insistent", listOf(P(880.0, 0.18), P(0.0, 0.07), P(1174.7, 0.18), P(0.0, 0.07), P(880.0, 0.18), P(0.0, 0.07), P(1174.7, 0.18), P(0.0, 0.85)), 8, 1.78),
        N("beep", "Beep", "Classic digital clock", listOf(P(1046.5, 0.1), P(0.0, 0.1), P(1046.5, 0.1), P(0.0, 0.1), P(1046.5, 0.1), P(0.0, 0.1), P(1046.5, 0.1), P(0.0, 0.1), P(0.0, 0.7)), 9, 1.5),
        N("bells", "Bells", "Falling three-note phrase", listOf(P(1318.5, 0.3), P(0.0, 0.05), P(1046.5, 0.3), P(0.0, 0.05), P(880.0, 0.45), P(0.0, 0.9)), 6, 2.05),
        N("pulse", "Pulse", "Low and urgent", listOf(P(440.0, 0.14), P(466.2, 0.14), P(440.0, 0.14), P(466.2, 0.14), P(440.0, 0.14), P(466.2, 0.14), P(0.0, 0.6)), 7, 1.44),
        N("sunrise", "Sunrise", "Gentle, climbing - best with a fade", listOf(P(523.3, 0.26), P(659.3, 0.26), P(784.0, 0.26), P(1046.5, 0.4), P(0.0, 1.3)), 5, 2.48)
    )

    val payloads: List<W> = listOf(
        W(
            "metric defaults",
            "{\"hourly\":{\"precipitation\":[0.0,0.3,0.5,0.2],\"snow_depth\":[0.04,0.0435,0.0491,0.0512],\"snowfall\":[0.0,0.35,0.56,0.21],\"temperature_2m\":[-3.4,-4.1,-4.8,-5.2],\"time\":[\"2026-12-16T22:00\",\"2026-12-16T23:00\",\"2026-12-17T00:00\",\"2026-12-17T01:00\"],\"weather_code\":[3,71,73,71]},\"hourly_units\":{\"precipitation\":\"mm\",\"snow_depth\":\"m\",\"snowfall\":\"cm\",\"temperature_2m\":\"\\u00b0C\"}}",
            listOf(H("2026-12-16T22:00:00", -3.4, 0.0, 0.0, 4.0, 3), H("2026-12-16T23:00:00", -4.1, 0.3, 0.35, 4.35, 71), H("2026-12-17T00:00:00", -4.8, 0.5, 0.56, 4.91, 73), H("2026-12-17T01:00:00", -5.2, 0.2, 0.21, 5.12, 71))
        ),
        W(
            "imperial units",
            "{\"hourly\":{\"precipitation\":[0.0,0.012],\"snow_depth\":[1.6,1.74],\"snowfall\":[0.0,0.14],\"temperature_2m\":[25.9,24.4],\"time\":[\"2026-12-16T22:00\",\"2026-12-16T23:00\"],\"weather_code\":[3,73]},\"hourly_units\":{\"precipitation\":\"inch\",\"snow_depth\":\"inch\",\"snowfall\":\"inch\",\"temperature_2m\":\"\\u00b0F\"}}",
            listOf(H("2026-12-16T22:00:00", -3.388889, 0.0, 0.0, 4.064, 3), H("2026-12-16T23:00:00", -4.222222, 0.3048, 0.3556, 4.4196, 73))
        ),
        W(
            "short columns are padded, not shifted",
            "{\"hourly\":{\"snowfall\":[0.5],\"temperature_2m\":[-3.4,-4.1],\"time\":[\"2026-12-16T22:00\",\"2026-12-16T23:00\",\"2026-12-17T00:00\"],\"weather_code\":[71]},\"hourly_units\":{\"snowfall\":\"cm\",\"temperature_2m\":\"\\u00b0C\"}}",
            listOf(H("2026-12-16T22:00:00", -3.4, null, 0.5, null, 71), H("2026-12-16T23:00:00", -4.1, null, null, null, null), H("2026-12-17T00:00:00", null, null, null, null, null))
        ),
        W(
            "nulls scattered through",
            "{\"hourly\":{\"precipitation\":[0.1,null,0.3],\"snow_depth\":[null,0.05,null],\"snowfall\":[null,null,null],\"temperature_2m\":[null,-4.1,null],\"time\":[\"2026-12-16T22:00\",\"2026-12-16T23:00\",\"2026-12-17T00:00\"],\"weather_code\":[null,73,3]},\"hourly_units\":{\"precipitation\":\"mm\",\"snow_depth\":\"m\",\"snowfall\":\"cm\",\"temperature_2m\":\"\\u00b0C\"}}",
            listOf(H("2026-12-16T22:00:00", null, 0.1, null, null, null), H("2026-12-16T23:00:00", -4.1, null, null, 5.0, 73), H("2026-12-17T00:00:00", null, 0.3, null, null, 3))
        ),
        W(
            "a timestamp with seconds on it",
            "{\"hourly\":{\"snowfall\":[0.0,1.2],\"temperature_2m\":[-3.0,-3.5],\"time\":[\"2026-12-16T22:00:00\",\"2026-12-16T23:00:00\"],\"weather_code\":[3,75]},\"hourly_units\":{\"snowfall\":\"cm\",\"temperature_2m\":\"\\u00b0C\"}}",
            listOf(H("2026-12-16T22:00:00", -3.0, null, 0.0, null, 3), H("2026-12-16T23:00:00", -3.5, null, 1.2, null, 75))
        ),
        W(
            "no units block at all",
            "{\"hourly\":{\"precipitation\":[0.4],\"snow_depth\":[0.07],\"snowfall\":[0.8],\"temperature_2m\":[-6.0],\"time\":[\"2026-12-16T22:00\"],\"weather_code\":[73]}}",
            listOf(H("2026-12-16T22:00:00", -6.0, 0.4, 0.8, 0.07, 73))
        )
    )
}

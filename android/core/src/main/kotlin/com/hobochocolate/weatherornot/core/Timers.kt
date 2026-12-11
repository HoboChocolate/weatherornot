package com.hobochocolate.weatherornot.core

import java.util.Locale

/**
 * Countdown timer and stopwatch - a port of `desktop/core/timers.py`.
 *
 * Both run off a monotonic clock, so changing the system time or coming
 * back from sleep can't make a running stopwatch jump backwards. The clock
 * is injectable, which is what makes these testable without waiting.
 */

const val IDLE = "idle"
const val RUNNING = "running"
const val PAUSED = "paused"
const val FINISHED = "finished"

val TIMER_PRESETS: List<Pair<String, Int>> = listOf(
    "1 min" to 60,
    "3 min" to 180,
    "5 min" to 300,
    "10 min" to 600,
    "20 min" to 1200,
    "1 hour" to 3600,
)

/** Seconds on a monotonic clock. */
typealias Clock = () -> Double

val systemClock: Clock = { System.nanoTime() / 1_000_000_000.0 }

/** '5:00', '1:05:00', '0:05.3' - the way a phone shows it. */
fun formatDuration(seconds: Double, showTenths: Boolean = false): String {
    val value = maxOf(0.0, seconds)
    val whole = value.toInt()
    val hours = whole / 3600
    val minutes = (whole % 3600) / 60
    val secs = whole % 60
    if (showTenths) {
        val tenths = ((value - whole) * 10).toInt()
        return if (hours > 0) {
            String.format(Locale.US, "%d:%02d:%02d.%d", hours, minutes, secs, tenths)
        } else {
            String.format(Locale.US, "%d:%02d.%d", minutes, secs, tenths)
        }
    }
    return if (hours > 0) {
        String.format(Locale.US, "%d:%02d:%02d", hours, minutes, secs)
    } else {
        String.format(Locale.US, "%d:%02d", minutes, secs)
    }
}

/** A timer that counts down and then says so once. */
class Countdown(
    duration: Double = 300.0,
    private val clock: Clock = systemClock,
) {
    var duration: Double = maxOf(0.0, duration)
        private set
    var state: String = IDLE
        private set

    private var startedAt: Double? = null
    private var remainingWhenPaused: Double = this.duration
    private var alerted: Boolean = false

    /** Only meaningful while idle - changing a running timer is a reset. */
    fun setDuration(seconds: Double) {
        duration = maxOf(0.0, seconds)
        if (state == IDLE || state == FINISHED) {
            state = IDLE
            remainingWhenPaused = duration
            alerted = false
        }
    }

    fun start() {
        if (duration <= 0.0) return
        if (state == RUNNING) return
        if (state == IDLE || state == FINISHED) {
            remainingWhenPaused = duration
            alerted = false
        }
        startedAt = clock()
        state = RUNNING
    }

    fun pause() {
        if (state != RUNNING) return
        remainingWhenPaused = remaining()
        startedAt = null
        state = PAUSED
    }

    fun resume() {
        if (state == PAUSED) {
            startedAt = clock()
            state = RUNNING
        }
    }

    fun toggle() {
        when (state) {
            RUNNING -> pause()
            PAUSED -> resume()
            else -> start()
        }
    }

    fun reset() {
        state = IDLE
        startedAt = null
        remainingWhenPaused = duration
        alerted = false
    }

    /**
     * The '+1 min' button.
     *
     * While running, it extends the time left. On a timer that has already
     * gone off it starts a fresh one of that length - which is what you
     * want when the eggs need another minute. While idle or paused it just
     * makes the set duration longer.
     */
    fun add(seconds: Double) {
        when (state) {
            RUNNING -> {
                remainingWhenPaused = remaining() + seconds
                startedAt = clock()
                alerted = false
            }
            FINISHED -> {
                duration = maxOf(0.0, seconds)
                remainingWhenPaused = duration
                startedAt = clock()
                alerted = false
                state = RUNNING
            }
            else -> setDuration(duration + seconds)
        }
    }

    fun remaining(): Double {
        val began = startedAt
        if (state == RUNNING && began != null) {
            return maxOf(0.0, remainingWhenPaused - (clock() - began))
        }
        if (state == FINISHED) return 0.0
        return maxOf(0.0, remainingWhenPaused)
    }

    /** 0.0 at the start, 1.0 when done - for the ring around the dial. */
    fun progress(): Double {
        if (duration <= 0.0) return 0.0
        return (1.0 - remaining() / duration).coerceIn(0.0, 1.0)
    }

    val running: Boolean get() = state == RUNNING

    /** Call once a frame. True exactly once, when the timer runs out. */
    fun tick(): Boolean {
        if (state == RUNNING && remaining() <= 0.0) {
            state = FINISHED
            remainingWhenPaused = 0.0
            if (!alerted) {
                alerted = true
                return true
            }
        }
        return false
    }

    fun text(): String = formatDuration(remaining())
}

/** Counts up, with laps. */
class Stopwatch(private val clock: Clock = systemClock) {

    companion object {
        const val MAX_LAPS = 200
    }

    var state: String = IDLE
        private set

    private var startedAt: Double? = null
    private var accumulated: Double = 0.0

    val laps: MutableList<Double> = ArrayList()

    fun start() {
        if (state == RUNNING) return
        startedAt = clock()
        state = RUNNING
    }

    fun stop() {
        if (state != RUNNING) return
        accumulated = elapsed()
        startedAt = null
        state = PAUSED
    }

    fun toggle() {
        if (state == RUNNING) stop() else start()
    }

    fun reset() {
        state = IDLE
        startedAt = null
        accumulated = 0.0
        laps.clear()
    }

    /** Record a split. Returns the lap's own length. */
    fun lap(): Double? {
        if (state != RUNNING) return null
        if (laps.size >= MAX_LAPS) return null
        val total = elapsed()
        val previous = laps.sum()
        val thisLap = maxOf(0.0, total - previous)
        laps.add(thisLap)
        return thisLap
    }

    fun elapsed(): Double {
        val began = startedAt
        return if (state == RUNNING && began != null) {
            accumulated + (clock() - began)
        } else {
            accumulated
        }
    }

    val running: Boolean get() = state == RUNNING

    fun text(): String = formatDuration(elapsed(), showTenths = true)

    data class LapRow(val number: Int, val length: Double, val cumulative: Double)

    /** Newest first, the way a phone lists them. */
    fun lapRows(): List<LapRow> {
        val rows = ArrayList<LapRow>(laps.size)
        var cumulative = 0.0
        laps.forEachIndexed { index, length ->
            cumulative += length
            rows.add(LapRow(index + 1, length, cumulative))
        }
        return rows.reversed()
    }

    /** (fastest, slowest) lap numbers once there are at least two. */
    fun bestAndWorst(): Pair<Int?, Int?> {
        if (laps.size < 2) return Pair(null, null)
        var fastest = 0
        var slowest = 0
        laps.forEachIndexed { index, value ->
            if (value < laps[fastest]) fastest = index
            if (value > laps[slowest]) slowest = index
        }
        return Pair(fastest + 1, slowest + 1)
    }
}

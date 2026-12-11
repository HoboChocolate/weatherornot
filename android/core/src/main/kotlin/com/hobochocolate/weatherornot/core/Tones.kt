package com.hobochocolate.weatherornot.core

/**
 * The alarm tones, as data - ported from `desktop/core/alarmsound.py`.
 *
 * Only the patterns and the fade shape live here. The desktop build
 * generates WAV files because it has to; Android has its own way to play a
 * tone and to ramp an alarm, so the app module owns the playing and this
 * owns what the tones *are*, which is the part both platforms must agree
 * on.
 *
 * Each pattern is a list of (frequency in Hz, seconds); a frequency of 0 is
 * silence. They are meant to be told apart from the next room, so they
 * differ in rhythm as much as in pitch.
 */
object Tones {

    data class Tone(
        val key: String,
        val label: String,
        val note: String,
        val pattern: List<Pair<Double, Double>>,
    ) {
        /** One pass of the pattern, in seconds. */
        val cycleSeconds: Double get() = pattern.sumOf { it.second }
    }

    private fun beeps(frequency: Double, on: Double, off: Double, times: Int):
        List<Pair<Double, Double>> =
        (0 until times).flatMap { listOf(frequency to on, 0.0 to off) }

    val CHIME = Tone(
        "chime", "Chime", "Two tones, insistent",
        listOf(
            880.0 to 0.18, 0.0 to 0.07, 1174.7 to 0.18, 0.0 to 0.07,
            880.0 to 0.18, 0.0 to 0.07, 1174.7 to 0.18, 0.0 to 0.85,
        )
    )

    val BEEP = Tone(
        "beep", "Beep", "Classic digital clock",
        beeps(1046.5, 0.10, 0.10, 4) + listOf(0.0 to 0.70)
    )

    val BELLS = Tone(
        "bells", "Bells", "Falling three-note phrase",
        listOf(
            1318.5 to 0.30, 0.0 to 0.05, 1046.5 to 0.30, 0.0 to 0.05,
            880.0 to 0.45, 0.0 to 0.90,
        )
    )

    val PULSE = Tone(
        "pulse", "Pulse", "Low and urgent",
        listOf(
            440.0 to 0.14, 466.2 to 0.14, 440.0 to 0.14, 466.2 to 0.14,
            440.0 to 0.14, 466.2 to 0.14, 0.0 to 0.60,
        )
    )

    val SUNRISE = Tone(
        "sunrise", "Sunrise", "Gentle, climbing - best with a fade",
        listOf(
            523.3 to 0.26, 659.3 to 0.26, 784.0 to 0.26, 1046.5 to 0.40,
            0.0 to 1.30,
        )
    )

    val ORDER = listOf(CHIME, BEEP, BELLS, PULSE, SUNRISE)
    val BY_KEY = ORDER.associateBy { it.key }

    const val DEFAULT_KEY = "chime"

    /** Seconds the alarm may take to climb to full volume. */
    val FADE_CHOICES = listOf(0, 15, 30, 60)

    /**
     * Where a fade starts, as a fraction of full volume. Quiet enough to
     * surface from rather than be jolted by, loud enough to hear in a cold
     * room.
     */
    const val FADE_FLOOR = 0.05

    fun get(key: String?): Tone = BY_KEY[key] ?: CHIME

    fun label(key: String?): String = get(key).label

    fun note(key: String?): String = get(key).note

    fun fadeLabel(seconds: Int): String = if (seconds == 0) "Off" else "${seconds}s"

    /**
     * Volume for one repeat part-way through a fade.
     *
     * The climb is exponential rather than linear - equal steps in
     * decibels, which is what the ear hears as an even rise. A linear ramp
     * sounds like nothing at all and then a jump.
     *
     * @param progress 0.0 at the first repeat, 1.0 at the last.
     */
    fun fadeVolume(volume: Double, progress: Double,
                   floor: Double = FADE_FLOOR): Double {
        val clamped = progress.coerceIn(0.0, 1.0)
        val base = floor.coerceIn(0.005, 0.9)
        return volume * Math.pow(base, 1.0 - clamped)
    }

    /** How many repeats of a tone fit in a fade of this length. */
    fun fadeRepeats(tone: Tone, seconds: Double): Int {
        val cycle = maxOf(0.05, tone.cycleSeconds)
        return maxOf(1, Math.round(seconds / cycle).toInt())
    }
}

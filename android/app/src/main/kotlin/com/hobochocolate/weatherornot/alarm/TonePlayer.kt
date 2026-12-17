package com.hobochocolate.weatherornot.alarm

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioTrack
import com.hobochocolate.weatherornot.core.Tones
import kotlin.math.PI
import kotlin.math.min
import kotlin.math.sin

/**
 * Playing the alarm.
 *
 * The patterns come from [Tones] in `:core`, which is the port of
 * `desktop/core/alarmsound.py` and is held to it by the conformance
 * suite. This only turns them into samples and pushes them at an
 * [AudioTrack]. The browser build drifted into inventing its own patterns
 * once; keeping the notes somewhere shared and tested is how that stops
 * happening.
 *
 * On the alarm stream, so it is loud even when the phone is silenced.
 * That is the whole point of an alarm clock.
 */
class TonePlayer {

    private var track: AudioTrack? = null
    private var thread: Thread? = null

    @Volatile private var playing = false

    /**
     * Start ringing and keep going until [stop].
     *
     * @param volume 0..1, the user's setting
     * @param fadeSeconds 0 for none, otherwise how long to climb
     */
    fun start(toneKey: String?, volume: Double, fadeSeconds: Int) {
        stop()
        val tone = Tones.get(toneKey)
        playing = true

        thread = Thread({
            val audio = build() ?: return@Thread
            track = audio
            try {
                audio.play()
                val cycle = maxOf(0.05, tone.cycleSeconds)
                val repeats = if (fadeSeconds > 0) {
                    Tones.fadeRepeats(tone, fadeSeconds.toDouble())
                } else {
                    0
                }
                var pass = 0
                while (playing) {
                    val level = if (repeats > 0 && pass < repeats) {
                        Tones.fadeVolume(volume, pass.toDouble() / repeats)
                    } else {
                        volume
                    }
                    writeOnce(audio, tone, level)
                    pass++
                }
            } catch (stopped: IllegalStateException) {
                // The track was released from under us by stop(); fine.
            } finally {
                release(audio)
                if (track === audio) track = null
            }
        }, "weatherornot-tone").apply {
            // Below the UI thread but above background work: a late first
            // note is better than a stuttering one.
            priority = Thread.NORM_PRIORITY + 1
            isDaemon = true
            start()
        }
    }

    fun stop() {
        playing = false
        val running = thread
        thread = null
        // Stop the track first so a blocking write returns, then wait for
        // the thread. Joining first would wait out the whole pattern.
        track?.let { runCatching { it.pause() } }
        running?.join(1_200)
        track?.let { release(it) }
        track = null
    }

    val isPlaying: Boolean get() = playing

    // -- making the noise ---------------------------------------------------

    private fun build(): AudioTrack? = try {
        val minimum = AudioTrack.getMinBufferSize(
            SAMPLE_RATE,
            AudioFormat.CHANNEL_OUT_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
        )
        val size = if (minimum > 0) maxOf(minimum, SAMPLE_RATE / 2)
                   else SAMPLE_RATE / 2
        AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ALARM)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(SAMPLE_RATE)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build()
            )
            .setBufferSizeInBytes(size * 2)
            .setTransferMode(AudioTrack.MODE_STREAM)
            .setPerformanceMode(AudioTrack.PERFORMANCE_MODE_NONE)
            .build()
    } catch (error: Exception) {
        null
    }

    private fun release(audio: AudioTrack) {
        runCatching { if (audio.state == AudioTrack.STATE_INITIALIZED) audio.stop() }
        runCatching { audio.release() }
    }

    /** One pass of the pattern, written straight into the track. */
    private fun writeOnce(audio: AudioTrack, tone: Tones.Tone, level: Double) {
        val amplitude = (Short.MAX_VALUE * level.coerceIn(0.0, 1.0)).toInt()
        for ((hertz, seconds) in tone.pattern) {
            if (!playing) return
            val frames = (seconds * SAMPLE_RATE).toInt()
            if (frames <= 0) continue
            val buffer = ShortArray(frames)
            if (hertz > 0.0 && amplitude > 0) {
                // A hard edge on a sine clicks, so a couple of
                // milliseconds either side turns it into a note.
                val edge = min(frames / 2, (SAMPLE_RATE * 0.004).toInt())
                val step = 2.0 * PI * hertz / SAMPLE_RATE
                for (i in 0 until frames) {
                    val shape = when {
                        edge <= 0 -> 1.0
                        i < edge -> i.toDouble() / edge
                        i >= frames - edge -> (frames - i).toDouble() / edge
                        else -> 1.0
                    }
                    buffer[i] = (sin(step * i) * amplitude * shape).toInt().toShort()
                }
            }
            var written = 0
            while (written < frames && playing) {
                val count = audio.write(buffer, written, frames - written)
                if (count <= 0) return
                written += count
            }
        }
    }

    companion object {
        /** Plenty for tones that top out around 1.3 kHz. */
        const val SAMPLE_RATE = 22_050
    }
}

/** How loud the alarm stream is set, so the app can warn if it is zero. */
fun AudioManager.alarmIsAudible(): Boolean =
    getStreamVolume(AudioManager.STREAM_ALARM) > 0

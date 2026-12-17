package com.hobochocolate.weatherornot.alarm

import android.app.KeyguardManager
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.media.AudioManager
import android.os.Build
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.app.NotificationCompat
import com.hobochocolate.weatherornot.MainActivity
import com.hobochocolate.weatherornot.R
import com.hobochocolate.weatherornot.core.Alarm
import com.hobochocolate.weatherornot.core.Engine
import com.hobochocolate.weatherornot.ui.Ink
import com.hobochocolate.weatherornot.ui.Type
import com.hobochocolate.weatherornot.ui.WeatherOrNotTheme
import com.hobochocolate.weatherornot.ui.WideButton
import com.hobochocolate.weatherornot.ui.clockText
import java.time.LocalDateTime
import kotlinx.coroutines.delay

/**
 * The screen you see at six in the morning.
 *
 * Deliberately almost empty: the time, which alarm it is, why it woke you
 * early if it did, and two large targets. Nothing to read and nothing to
 * get wrong half-awake in the dark.
 *
 * It shows over the lock screen and turns the display on, which is what
 * the manifest flags are for. The tone plays on the alarm stream so it is
 * heard through silent mode.
 */
class RingingActivity : ComponentActivity() {

    private val player = TonePlayer()
    private var vibrator: Vibrator? = null
    private var engine: Engine? = null
    private var alarm: Alarm? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        showOverLockScreen()

        // Back must not silence the alarm: somebody half asleep will
        // press it by reflex, and an alarm you can dismiss by accident is
        // not an alarm. Overriding onBackPressed() would not do it - the
        // manifest opts into the predictive back callback, which routes
        // around that method entirely.
        onBackPressedDispatcher.addCallback(this,
            object : OnBackPressedCallback(true) {
                override fun handleOnBackPressed() = Unit
            })

        val alarmId = intent.getStringExtra(Scheduling.EXTRA_ALARM_ID)
        val snoozed = intent.getBooleanExtra(Scheduling.EXTRA_SNOOZE, false)
        val early = intent.getBooleanExtra(Scheduling.EXTRA_EARLY, false)

        val (loadedEngine, state) = Scheduling.engineFrom(this)
        engine = loadedEngine
        alarm = alarmId?.let { loadedEngine.alarms.get(it) }

        val settings = state.settings
        val decision = loadedEngine.decision
        val reason = when {
            !early -> null
            decision == null -> null
            decision.reasons.isEmpty() -> decision.headline
            else -> decision.reasons.joinToString(" ") {
                if (it.endsWith(".")) it else "$it."
            }
        }
        val minutesEarly = loadedEngine.targets(LocalDateTime.now())
            .firstOrNull { it.alarm.id == alarmId }?.minutesEarlier ?: 0

        postNotification(early)
        startRinging(settings.volume / 100.0, settings.fadeSeconds,
            settings.vibrate)

        setContent {
            WeatherOrNotTheme(settings.theme) {
                RingingScreen(
                    title = if (early) "Snow day" else "Good morning",
                    badge = if (early) "\u2744" else "\u23F0",
                    label = alarm?.label ?: "Alarm",
                    reason = reason,
                    minutesEarly = if (early) minutesEarly else 0,
                    snoozeMinutes = alarm?.snoozeMinutes ?: 5,
                    twentyFourHour = settings.twentyFourHour,
                    onSnooze = { snooze() },
                    onDismiss = { dismiss() },
                )
            }
        }

        // A snooze that comes back is still the same alarm; mark the
        // first firing either way so it cannot ring twice for one moment.
        if (!snoozed) markFired(alarmId)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        // Already ringing; a second alarm in the same minute should not
        // stack two screens. Keep the one that is up.
        setIntent(intent)
    }


    override fun onDestroy() {
        super.onDestroy()
        stopRinging()
    }

    // -- the two things it can do -------------------------------------------

    private fun snooze() {
        val id = alarm?.id
        val minutes = alarm?.snoozeMinutes ?: 5
        engine?.let { e ->
            if (id != null) e.snooze(id, minutes, LocalDateTime.now())
            Scheduling.saveRuntime(this, e)
            Scheduling.apply(this, e)
        }
        finishUp()
    }

    private fun dismiss() {
        engine?.let { e ->
            alarm?.id?.let { e.clearSnooze(it) }
            Scheduling.saveRuntime(this, e)
            Scheduling.apply(this, e)
        }
        finishUp()
    }

    private fun markFired(alarmId: String?) {
        val e = engine ?: return
        val target = e.due(LocalDateTime.now())
            .firstOrNull { alarmId == null || it.alarm.id == alarmId }
            ?: return
        e.markFired(target)
        Scheduling.saveRuntime(this, e)
    }

    private fun finishUp() {
        stopRinging()
        getSystemService(NotificationManager::class.java)
            ?.cancel(Notifications.RINGING_ID)
        finishAndRemoveTask()
    }

    // -- noise and light ----------------------------------------------------

    private fun startRinging(volume: Double, fadeSeconds: Int, buzz: Boolean) {
        player.start(alarm?.sound, volume, fadeSeconds)
        if (!buzz) return
        vibrator = currentVibrator()
        val pattern = longArrayOf(0, 500, 700, 500, 1800)
        runCatching {
            vibrator?.vibrate(
                VibrationEffect.createWaveform(pattern, 0))
        }
    }

    private fun stopRinging() {
        player.stop()
        runCatching { vibrator?.cancel() }
        vibrator = null
    }

    private fun currentVibrator(): Vibrator? =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            getSystemService(VibratorManager::class.java)?.defaultVibrator
        } else {
            @Suppress("DEPRECATION")
            getSystemService(Vibrator::class.java)
        }

    private fun showOverLockScreen() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) {
            setShowWhenLocked(true)
            setTurnScreenOn(true)
            getSystemService(KeyguardManager::class.java)
                ?.requestDismissKeyguard(this, null)
        }
    }

    /**
     * A full-screen-intent notification as well as the activity.
     *
     * Belt and braces: if the system decides not to launch the activity -
     * which it may, depending on what else is going on - the
     * notification still fires with the same intent behind it, and the
     * user gets something they can tap.
     */
    private fun postNotification(early: Boolean) {
        val manager = getSystemService(NotificationManager::class.java) ?: return
        val full = PendingIntent.getActivity(
            this, 0, intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val note = NotificationCompat.Builder(this, Notifications.ALARMS)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(alarm?.label ?: "Alarm")
            .setContentText(if (early) "Snow day - up early" else "Time to get up")
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setOngoing(true)
            .setAutoCancel(false)
            .setFullScreenIntent(full, true)
            .setContentIntent(full)
            .build()
        runCatching { manager.notify(Notifications.RINGING_ID, note) }
    }

    companion object {
        fun show(context: Context, alarmId: String?, snoozed: Boolean,
                 early: Boolean) {
            val intent = Intent(context, RingingActivity::class.java).apply {
                addFlags(
                    Intent.FLAG_ACTIVITY_NEW_TASK or
                        Intent.FLAG_ACTIVITY_CLEAR_TOP or
                        Intent.FLAG_ACTIVITY_NO_USER_ACTION
                )
                putExtra(Scheduling.EXTRA_ALARM_ID, alarmId)
                putExtra(Scheduling.EXTRA_SNOOZE, snoozed)
                putExtra(Scheduling.EXTRA_EARLY, early)
            }
            context.startActivity(intent)
        }

        fun openApp(context: Context): PendingIntent =
            PendingIntent.getActivity(
                context, 0, Intent(context, MainActivity::class.java),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
    }
}

@Composable
private fun RingingScreen(
    title: String,
    badge: String,
    label: String,
    reason: String?,
    minutesEarly: Int,
    snoozeMinutes: Int,
    twentyFourHour: Boolean,
    onSnooze: () -> Unit,
    onDismiss: () -> Unit,
) {
    val ink = Ink.palette
    var now by remember { mutableStateOf(LocalDateTime.now()) }
    LaunchedEffect(Unit) {
        while (true) {
            now = LocalDateTime.now()
            delay(1_000)
        }
    }

    Box(
        Modifier.fillMaxSize().background(ink.bg).padding(26.dp),
        contentAlignment = Alignment.Center,
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(badge, style = Type.hero, color = ink.text)
            Spacer(Modifier.height(10.dp))
            Text(title, style = Type.title, color = ink.text)
            Text(label, style = Type.body, color = ink.textDim)
            Spacer(Modifier.height(18.dp))
            Text(
                clockText(now, twentyFourHour, withSuffix = true),
                style = Type.hero, color = ink.text,
            )
            Spacer(Modifier.height(18.dp))

            if (reason != null) {
                Column(
                    Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(14.dp))
                        .background(ink.surface)
                        .padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    if (minutesEarly > 0) {
                        Text("Up $minutesEarly minutes early",
                            style = Type.label, color = ink.accent)
                    }
                    Text(reason, style = Type.label, color = ink.textDim)
                }
                Spacer(Modifier.height(14.dp))
            }

            WideButton("Snooze $snoozeMinutes min", onClick = onSnooze)
            Spacer(Modifier.height(10.dp))
            WideButton("I'm up", primary = true, onClick = onDismiss)
            Spacer(Modifier.height(8.dp))
            Text(
                "The back button is off while it's ringing.",
                style = Type.small, color = ink.textFaint,
                textAlign = TextAlign.Center,
            )
        }
    }
}

/** Only used to warn in Settings when the alarm stream is muted. */
fun Context.alarmStreamMuted(): Boolean {
    val audio = getSystemService(AudioManager::class.java) ?: return false
    return !audio.alarmIsAudible()
}

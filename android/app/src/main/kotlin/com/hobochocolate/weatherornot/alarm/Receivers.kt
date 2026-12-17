package com.hobochocolate.weatherornot.alarm

import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log
import androidx.core.app.NotificationCompat
import com.hobochocolate.weatherornot.R
import com.hobochocolate.weatherornot.core.Decide
import com.hobochocolate.weatherornot.core.Engine
import com.hobochocolate.weatherornot.core.fetchSpan
import com.hobochocolate.weatherornot.core.thresholdsFrom
import com.hobochocolate.weatherornot.data.HttpWeather
import java.time.LocalDateTime
import java.util.concurrent.Executors

private const val TAG = "WeatherOrNot"

/** Work off the main thread while a receiver is still allowed to live. */
private val workers = Executors.newSingleThreadExecutor { runnable ->
    Thread(runnable, "weatherornot-receiver").apply { isDaemon = true }
}

/**
 * The alarm's moment has come.
 *
 * Nothing is decided here; the decision was made at the forecast check
 * hours ago and written down. This opens the ringing screen, which is the
 * one thing that has to happen on time.
 */
class AlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val alarmId = intent.getStringExtra(Scheduling.EXTRA_ALARM_ID)
        val snoozed = intent.getBooleanExtra(Scheduling.EXTRA_SNOOZE, false)
        val early = intent.getBooleanExtra(Scheduling.EXTRA_EARLY, false)
        Log.i(TAG, "Alarm fired: $alarmId (snooze=$snoozed, early=$early)")

        if (alarmId == null) {
            // Should not happen, but an alarm clock that goes off for no
            // reason is better than one that stays silent for one.
            RingingActivity.show(context, null, snoozed = false, early = false)
            return
        }
        RingingActivity.show(context, alarmId, snoozed, early)
    }
}

/**
 * Time to go and look at the forecast.
 *
 * This runs in the small hours with nobody watching, so it is written to
 * fail quietly and leave the alarm alone: if the forecast cannot be
 * reached, the normal alarm stands unless the user has asked otherwise.
 */
class CheckReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val pending = goAsync()
        val app = context.applicationContext
        workers.execute {
            try {
                runCheck(app)
            } catch (error: Exception) {
                Log.w(TAG, "Forecast check failed", error)
            } finally {
                pending.finish()
            }
        }
    }

    private fun runCheck(context: Context) {
        val (engine, state) = Scheduling.engineFrom(context)
        val now = LocalDateTime.now()
        val window = engine.forecastWindow(now)
        if (window == null) {
            Log.i(TAG, "Nothing snow-aware to check for")
            Scheduling.apply(context, engine, now)
            return
        }

        val span = fetchSpan(window, now)
        val place = state.settings.place
        val decision = try {
            val samples = HttpWeather().hourly(
                place.latitude, place.longitude, span.first, span.second)
            Decide.decide(samples, window.first, window.second,
                thresholdsFrom(state.settings.engine), dataOk = true)
        } catch (error: Exception) {
            Log.w(TAG, "Forecast unavailable", error)
            Decide.decide(emptyList(), window.first, window.second,
                thresholdsFrom(state.settings.engine), dataOk = false)
        }

        engine.noteDecision(decision, window)
        Scheduling.saveRuntime(context, engine)
        val plan = Scheduling.apply(context, engine, LocalDateTime.now())

        if (decision.trigger) {
            tellThem(context, engine, decision)
        }
        Log.i(TAG, "Checked: ${decision.headline} / ${plan.reason}")
    }

    /**
     * A quiet note that tonight is a snow night.
     *
     * Worth sending: somebody who sees it at eleven at night knows to put
     * the kettle on earlier, and somebody who did not want to be woken
     * early has a chance to turn it off before it happens.
     */
    private fun tellThem(context: Context, engine: Engine,
                         decision: Decide.Decision) {
        val manager = context.getSystemService(NotificationManager::class.java)
            ?: return
        val target = engine.targets(LocalDateTime.now())
            .firstOrNull { it.early } ?: return

        val note = NotificationCompat.Builder(context, Notifications.STATUS)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle("Snow overnight")
            .setContentText("${target.alarm.label} will ring " +
                "${target.minutesEarlier} minutes early.")
            .setStyle(NotificationCompat.BigTextStyle().bigText(
                decision.reasons.joinToString(" ").ifBlank { decision.headline }))
            .setCategory(NotificationCompat.CATEGORY_STATUS)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .setAutoCancel(true)
            .setContentIntent(RingingActivity.openApp(context))
            .build()

        runCatching { manager.notify(Notifications.STATUS_ID, note) }
    }
}

/**
 * Anything that invalidates what was scheduled.
 *
 * A reboot clears every alarm the system was holding, so without this the
 * app would simply never go off again. The clock and time-zone actions
 * matter because alarms are wall-clock times: 6:30 means 6:30 wherever
 * you wake up.
 */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        Log.i(TAG, "Re-planning after ${intent.action}")
        val pending = goAsync()
        val app = context.applicationContext
        workers.execute {
            try {
                Notifications.createChannels(app)
                val (engine, _) = Scheduling.engineFrom(app)
                val now = LocalDateTime.now()
                // Alarms whose dates have gone by should not come back
                // from the dead across a reboot.
                if (engine.alarms.tidy(now)) {
                    val storage = com.hobochocolate.weatherornot.data.Storage(app)
                    storage.save(storage.load().copy(
                        alarms = engine.alarms.alarms.toList()))
                }
                val plan = Scheduling.apply(app, engine, now)

                // A reboot can land inside an alarm's grace period - the
                // phone was off at 6:30 and came back at 6:34. That is
                // exactly the case the grace period exists for.
                plan.dueNowAlarmId?.let { id ->
                    RingingActivity.show(app, id, plan.ringIsSnooze,
                        plan.ringIsEarly)
                }
            } catch (error: Exception) {
                Log.w(TAG, "Could not re-plan after boot", error)
            } finally {
                pending.finish()
            }
        }
    }
}

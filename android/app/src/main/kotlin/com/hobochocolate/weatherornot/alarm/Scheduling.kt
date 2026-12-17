package com.hobochocolate.weatherornot.alarm

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.content.edit
import android.os.Build
import android.util.Log
import com.hobochocolate.weatherornot.MainActivity
import com.hobochocolate.weatherornot.core.AlarmList
import com.hobochocolate.weatherornot.core.AppState
import com.hobochocolate.weatherornot.core.Engine
import com.hobochocolate.weatherornot.core.EngineState
import com.hobochocolate.weatherornot.core.Planner
import com.hobochocolate.weatherornot.core.SchedulePlan
import com.hobochocolate.weatherornot.data.Storage
import java.time.LocalDateTime
import java.time.ZoneId

/**
 * Telling Android when to wake up.
 *
 * None of the arithmetic is here: [Planner] in `:core` works out what
 * should be scheduled and this sets exactly what it is told, so the part
 * with the edge cases in it is the part with the tests on it.
 *
 * Two slots, and only ever two: one for the next ring, one for the next
 * forecast check. AlarmManager holds one pending intent per request code,
 * so re-planning replaces rather than accumulates.
 */
object Scheduling {

    private const val TAG = "WeatherOrNot"
    private const val RING_REQUEST = 1
    private const val CHECK_REQUEST = 2

    const val EXTRA_ALARM_ID = "alarmId"
    const val EXTRA_SNOOZE = "snooze"
    const val EXTRA_EARLY = "early"

    /** The engine, rebuilt from disk. Receivers start from nothing. */
    fun engineFrom(context: Context): Pair<Engine, AppState> {
        val storage = Storage(context)
        val state = storage.load()
        val engine = Engine(state.settings.engine, AlarmList(state.alarms))
        EngineState.restore(engine, RuntimeStore(context).load())
        return Pair(engine, state)
    }

    fun saveRuntime(context: Context, engine: Engine) {
        RuntimeStore(context).save(EngineState.save(engine))
    }

    /**
     * Work out the plan and set it. Call after anything that could change
     * it: an edit, a dismissal, a forecast, a reboot.
     */
    fun apply(context: Context, engine: Engine,
              now: LocalDateTime = LocalDateTime.now()): SchedulePlan {
        engine.forgetOldFirings(now)
        val plan = Planner.plan(engine, now)
        val manager = context.getSystemService(AlarmManager::class.java)

        if (manager == null) {
            Log.w(TAG, "No AlarmManager; nothing scheduled")
            return plan
        }

        cancel(context, manager, RING_REQUEST, AlarmReceiver::class.java)
        cancel(context, manager, CHECK_REQUEST, CheckReceiver::class.java)

        plan.ringAt?.let { at ->
            // Only schedule a future ring here. Something already due is
            // the caller's business - it should ring now, not be put in
            // the diary for a moment that has gone.
            if (at.isAfter(now) && plan.dueNowAlarmId == null) {
                val intent = Intent(context, AlarmReceiver::class.java).apply {
                    putExtra(EXTRA_ALARM_ID, plan.ringAlarmId)
                    putExtra(EXTRA_SNOOZE, plan.ringIsSnooze)
                    putExtra(EXTRA_EARLY, plan.ringIsEarly)
                }
                setAlarmClock(context, manager, RING_REQUEST, at, intent)
            }
        }

        plan.checkAt?.let { at ->
            // A check is not worth waking a sleeping phone for its own
            // sake, but it is worth being exact about, because the whole
            // point is to have an answer before the alarm. setExactAnd-
            // AllowWhileIdle is the strongest thing available that is not
            // an alarm clock, and it is allowed during doze.
            val whenMillis = millis(maxOf(at, now.plusSeconds(1)))
            val intent = Intent(context, CheckReceiver::class.java)
            val pending = pendingBroadcast(context, CHECK_REQUEST, intent)
            try {
                manager.setExactAndAllowWhileIdle(
                    AlarmManager.RTC_WAKEUP, whenMillis, pending)
            } catch (denied: SecurityException) {
                // Exact alarms can be revoked; an inexact check that runs
                // late is far better than no check at all.
                Log.w(TAG, "Exact check refused, falling back to inexact", denied)
                manager.set(AlarmManager.RTC_WAKEUP, whenMillis, pending)
            }
        }

        Log.i(TAG, "Scheduled: ${plan.reason}; ring ${plan.ringAt}, " +
            "check ${plan.checkAt}")
        return plan
    }

    private fun setAlarmClock(
        context: Context,
        manager: AlarmManager,
        request: Int,
        at: LocalDateTime,
        intent: Intent,
    ) {
        val pending = pendingBroadcast(context, request, intent)
        val whenMillis = millis(at)

        // setAlarmClock is the one that survives doze and battery saver,
        // and the one that puts the icon in the status bar - which is
        // also how the user can tell the thing is armed.
        val show = PendingIntent.getActivity(
            context, 0, Intent(context, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        try {
            manager.setAlarmClock(
                AlarmManager.AlarmClockInfo(whenMillis, show), pending)
        } catch (denied: SecurityException) {
            // Android 12 and 12L could revoke SCHEDULE_EXACT_ALARM. An
            // alarm that may run a few minutes late is still worth more
            // than silence, and the Settings screen says so.
            Log.w(TAG, "Exact alarm refused, falling back to inexact", denied)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                manager.setAndAllowWhileIdle(
                    AlarmManager.RTC_WAKEUP, whenMillis, pending)
            } else {
                manager.set(AlarmManager.RTC_WAKEUP, whenMillis, pending)
            }
        }
    }

    private fun cancel(context: Context, manager: AlarmManager, request: Int,
                       target: Class<*>) {
        val existing = PendingIntent.getBroadcast(
            context, request, Intent(context, target),
            PendingIntent.FLAG_NO_CREATE or PendingIntent.FLAG_IMMUTABLE,
        )
        if (existing != null) {
            manager.cancel(existing)
            existing.cancel()
        }
    }

    private fun pendingBroadcast(context: Context, request: Int,
                                 intent: Intent): PendingIntent =
        PendingIntent.getBroadcast(
            context, request, intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )

    /**
     * Local wall-clock time to epoch millis.
     *
     * Wall clock on purpose. An alarm set for 6:30 means 6:30 on the
     * clock in the room, so if the phone crosses a time zone overnight
     * the alarm moves with the clock. TIMEZONE_CHANGED re-plans, which is
     * what makes that work.
     */
    private fun millis(at: LocalDateTime): Long =
        at.atZone(ZoneId.systemDefault()).toInstant().toEpochMilli()
}

/**
 * Where the engine's working state is kept between processes.
 *
 * Separate from the settings file so that a corrupt bit of runtime state
 * can never take someone's alarms with it.
 */
class RuntimeStore(context: Context) {

    private val prefs = context.applicationContext
        .getSharedPreferences("weatherornot-runtime", Context.MODE_PRIVATE)

    fun load(): String? = prefs.getString("engine", null)

    fun save(text: String) {
        prefs.edit { putString("engine", text) }
    }
}

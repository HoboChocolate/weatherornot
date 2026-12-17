package com.hobochocolate.weatherornot

import android.app.Application
import com.hobochocolate.weatherornot.alarm.Notifications
import com.hobochocolate.weatherornot.alarm.Scheduling
import java.time.LocalDateTime

/**
 * Start-up.
 *
 * Deliberately almost nothing: channels, and a re-plan in case the app
 * was launched by something other than the user and the schedule is
 * stale. Anything slower than this delays the first frame, and the first
 * frame is sometimes somebody checking whether the alarm is set.
 */
class App : Application() {
    override fun onCreate() {
        super.onCreate()
        Notifications.createChannels(this)
        runCatching {
            val (engine, _) = Scheduling.engineFrom(this)
            Scheduling.apply(this, engine, LocalDateTime.now())
        }
    }
}

package com.hobochocolate.weatherornot.alarm

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import com.hobochocolate.weatherornot.R

/**
 * The two channels.
 *
 * Separate on purpose: somebody who does not want to be told what tonight
 * looks like should be able to turn that off in system settings without
 * also silencing the alarm, and the system only lets them do that per
 * channel.
 */
object Notifications {

    const val ALARMS = "alarms"
    const val STATUS = "status"

    const val RINGING_ID = 1001
    const val STATUS_ID = 1002

    fun createChannels(context: Context) {
        val manager = context.getSystemService(NotificationManager::class.java)
            ?: return

        val alarms = NotificationChannel(
            ALARMS,
            context.getString(R.string.channel_alarms),
            NotificationManager.IMPORTANCE_HIGH,
        ).apply {
            description = context.getString(R.string.channel_alarms_note)
            // The app plays the tone itself, through the alarm stream, so
            // the notification must stay silent or there are two sounds.
            setSound(null, null)
            enableVibration(false)
            setBypassDnd(true)
            lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
        }

        val status = NotificationChannel(
            STATUS,
            context.getString(R.string.channel_status),
            NotificationManager.IMPORTANCE_LOW,
        ).apply {
            description = context.getString(R.string.channel_status_note)
            setShowBadge(false)
        }

        manager.createNotificationChannels(listOf(alarms, status))
    }
}

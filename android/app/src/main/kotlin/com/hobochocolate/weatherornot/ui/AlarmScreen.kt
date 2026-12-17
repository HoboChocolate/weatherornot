package com.hobochocolate.weatherornot.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.hobochocolate.weatherornot.AppViewModel
import com.hobochocolate.weatherornot.core.Alarm
import java.time.Duration

/**
 * The main screen: what is next, the alarms, and the weather.
 *
 * Same three blocks in the same order as the desktop window, because
 * somebody who uses both should not have to look for anything twice.
 */
@Composable
fun AlarmScreen(model: AppViewModel, onEdit: (String) -> Unit) {
    val ink = Ink.palette
    val settings = model.settings
    val now = model.now
    val soonest = model.engine.soonest(now)
    val decision = model.engine.decision

    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 14.dp),
    ) {
        Card {
            if (soonest == null) {
                Text("--:--", style = Type.hero, color = ink.text)
                Text(
                    if (model.state.alarms.isEmpty()) "No alarms set"
                    else "Every alarm is switched off",
                    style = Type.body, color = ink.textDim,
                )
            } else {
                Row(verticalAlignment = Alignment.Bottom) {
                    Text(
                        clockText(soonest.targetAt, settings.twentyFourHour),
                        style = Type.hero, color = ink.text,
                    )
                    val suffix = meridiem(soonest.targetAt.hour,
                        settings.twentyFourHour)
                    if (suffix.isNotEmpty()) {
                        Text(" $suffix", style = Type.body, color = ink.text,
                            modifier = Modifier.padding(bottom = 7.dp))
                    }
                }
                Text(
                    "${soonest.alarm.label} \u00b7 ${awayText(now, soonest.targetAt)}",
                    style = Type.label, color = ink.textDim,
                )
            }

            Spacer(Modifier.height(11.dp))
            Divider()
            Spacer(Modifier.height(11.dp))

            Text(model.engine.statusLine(now), style = Type.label,
                color = ink.textDim)

            if (decision != null) {
                val colour = when {
                    decision.trigger -> ink.accent
                    !decision.dataOk -> ink.warning
                    else -> ink.success
                }
                Spacer(Modifier.height(5.dp))
                Text(
                    reasonText(model),
                    style = Type.label.copy(fontWeight = FontWeight.SemiBold),
                    color = colour,
                )
            }
        }

        Row(
            Modifier.fillMaxWidth().padding(start = 4.dp, top = 10.dp,
                bottom = 7.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text("ALARMS", style = Type.caps, color = ink.textFaint)
            Chip("+ New", tonal = true) { onEdit(model.addAlarm().id) }
        }

        if (model.state.alarms.isEmpty()) {
            EmptyNote("No alarms yet. Tap + New to add one.")
        }

        model.state.alarms.sortedWith(
            compareBy({ it.hour }, { it.minute }, { it.label })
        ).forEach { alarm ->
            AlarmRow(
                alarm = alarm,
                twentyFourHour = settings.twentyFourHour,
                onOpen = { onEdit(alarm.id) },
                onToggle = { model.toggleAlarm(alarm.id) },
            )
        }

        WeatherArt(
            conditions = model.conditions,
            now = now,
            metric = settings.metric,
            animationStep = model.animationStep,
            modifier = Modifier.padding(top = 4.dp),
        )

        Text(
            "Forecast for ${settings.place.name}. Change it in Settings.",
            style = Type.small, color = ink.textFaint,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(bottom = 16.dp),
        )
    }
}

@Composable
private fun AlarmRow(
    alarm: Alarm,
    twentyFourHour: Boolean,
    onOpen: () -> Unit,
    onToggle: () -> Unit,
) {
    val ink = Ink.palette
    val dim = !alarm.enabled
    Row(
        Modifier
            .fillMaxWidth()
            .padding(bottom = 9.dp)
            .clip(RoundedCornerShape(16.dp))
            .background(ink.surface)
            .clickable(role = Role.Button, onClick = onOpen)
            .padding(horizontal = 14.dp, vertical = 13.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Row(verticalAlignment = Alignment.Bottom) {
                Text(
                    alarmClockText(alarm.hour, alarm.minute, twentyFourHour),
                    style = Type.clock,
                    color = if (dim) ink.textFaint else ink.text,
                )
                val suffix = meridiem(alarm.hour, twentyFourHour)
                if (suffix.isNotEmpty()) {
                    Text(
                        " $suffix", style = Type.label,
                        color = if (dim) ink.textFaint else ink.text,
                        modifier = Modifier.padding(bottom = 4.dp),
                    )
                }
            }
            Text(
                "${alarm.label} \u00b7 ${alarm.scheduleText()}",
                style = Type.small,
                color = if (dim) ink.textFaint else ink.textDim,
            )
            if (alarm.snowAware) {
                Text(
                    "Up to ${alarm.earlyOffsetMinutes} min early for snow",
                    style = Type.small,
                    color = if (dim) ink.textFaint else ink.accent,
                )
            }
        }
        Spacer(Modifier.width(12.dp))
        Toggle(alarm.enabled, { onToggle() })
    }
}

private fun awayText(now: java.time.LocalDateTime,
                     then: java.time.LocalDateTime): String {
    val minutes = Duration.between(now, then).toMinutes()
    return when {
        minutes < 1 -> "now"
        minutes < 60 -> "in $minutes min"
        minutes < 1440 -> "in ${Math.round(minutes / 60.0)} h"
        else -> "in ${Math.round(minutes / 1440.0)} days"
    }
}

/**
 * On a clear night the rules give no reasons and the headline only
 * repeats the status line above it, so say what was actually checked.
 * Same wording as the browser build.
 */
private fun reasonText(model: AppViewModel): String {
    val decision = model.engine.decision ?: return ""
    if (decision.trigger || !decision.dataOk) return decision.headline
    val window = model.engine.decisionWindow
    val until = if (window == null) "" else
        " to " + clockText(window.second, model.settings.twentyFourHour,
            withSuffix = true).lowercase()
    if (decision.totalSnowCm > 0) {
        val amount = if (model.settings.metric) {
            String.format(java.util.Locale.US, "%.1f cm", decision.totalSnowCm)
        } else {
            String.format(java.util.Locale.US, "%.1f\"", decision.totalSnowCm / 2.54)
        }
        return "$amount of snow in the ${decision.hoursConsidered} hours" +
            "$until - under your threshold."
    }
    return "Nothing falling in the ${decision.hoursConsidered} hours$until."
}

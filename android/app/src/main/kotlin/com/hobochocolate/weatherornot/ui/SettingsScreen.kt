package com.hobochocolate.weatherornot.ui

import android.Manifest
import android.app.AlarmManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.hobochocolate.weatherornot.AppViewModel
import com.hobochocolate.weatherornot.alarm.TonePlayer
import com.hobochocolate.weatherornot.alarm.alarmStreamMuted
import com.hobochocolate.weatherornot.core.Place
import com.hobochocolate.weatherornot.core.Tones
import com.hobochocolate.weatherornot.data.HttpWeather

@Composable
fun SettingsScreen(model: AppViewModel) {
    val ink = Ink.palette
    val context = LocalContext.current
    val settings = model.settings
    val player = remember { TonePlayer() }
    DisposableEffect(Unit) { onDispose { player.stop() } }

    var search by remember { mutableStateOf("") }
    var found by remember { mutableStateOf<List<HttpWeather.Found>>(emptyList()) }
    var looking by remember { mutableStateOf(false) }

    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 14.dp),
    ) {
        Permissions(context)

        SectionLabel("Appearance")
        Card {
            Row(
                Modifier.fillMaxWidth().padding(vertical = 7.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text("Theme", style = Type.body, color = ink.text)
                Segmented(
                    listOf("Dark" to "dark", "Light" to "light", "Auto" to "auto"),
                    settings.theme,
                ) { value -> model.update { it.copy(theme = value) } }
            }
            Divider()
            ToggleRow("24-hour clock", settings.twentyFourHour) { on ->
                model.update { it.copy(twentyFourHour = on) }
            }
            Divider()
            Row(
                Modifier.fillMaxWidth().padding(vertical = 7.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text("Units", style = Type.body, color = ink.text)
                Segmented(
                    listOf("Inches" to "imperial", "cm" to "metric"),
                    settings.units,
                ) { value -> model.update { it.copy(units = value) } }
            }
            Divider()
            ToggleRow("Animate the weather", settings.animate) { on ->
                model.update { it.copy(animate = on) }
            }
        }

        SectionLabel("Location")
        Card {
            Text(settings.place.name, style = Type.body,
                fontWeight = FontWeight.SemiBold, color = ink.text)
            Hint(String.format(java.util.Locale.US, "%.3f, %.3f \u00b7 %s",
                settings.place.latitude, settings.place.longitude,
                settings.place.timezone))
            TextBox(search, { text ->
                search = text
                if (text.trim().length >= 2) {
                    looking = true
                    model.search(text) { results ->
                        found = results
                        looking = false
                    }
                } else found = emptyList()
            }, placeholder = "Your town")
            if (looking) { Spacer(Modifier.height(8.dp)); Hint("Looking\u2026") }
            if (found.isNotEmpty()) {
                Spacer(Modifier.height(8.dp))
                Column(verticalArrangement = Arrangement.spacedBy(7.dp)) {
                    found.take(5).forEach { place ->
                        Chip(place.full) {
                            model.setPlace(Place(place.full, place.latitude,
                                place.longitude, place.timezone))
                            search = ""
                            found = emptyList()
                        }
                    }
                }
            }
        }

        SectionLabel("Snow rules")
        Card {
            val inches = settings.engine.snowThresholdInches
            // The + binds tighter than the if/else arms, so without the
            // parentheses "of new snow" lands on the imperial branch only.
            val amount = if (settings.metric) {
                String.format(java.util.Locale.US, "%.1f cm", inches * 2.54)
            } else {
                String.format(java.util.Locale.US, "%.1f inches", inches)
            }
            Text(
                "Wake early from $amount of new snow",
                style = Type.label, color = ink.textDim,
            )
            AccentSlider(
                value = inches.toFloat(),
                onChange = { value ->
                    model.update { s ->
                        s.copy(engine = s.engine.copy(
                            snowThresholdInches =
                                (Math.round(value * 10) / 10.0)))
                    }
                },
                range = 0.1f..4f,
                steps = 38,
            )
            Divider()
            ToggleRow("Ice alone is enough", settings.engine.iceTriggersAlone,
                note = "Freezing rain in any amount") { on ->
                model.update { s ->
                    s.copy(engine = s.engine.copy(iceTriggersAlone = on))
                }
            }
            Divider()
            ToggleRow("More time when it's heavier",
                settings.engine.scaleWithSeverity,
                note = "Up to 20 minutes more on a heavy night") { on ->
                model.update { s ->
                    s.copy(engine = s.engine.copy(scaleWithSeverity = on))
                }
            }
            Divider()
            ToggleRow("No forecast? Wake early anyway",
                settings.engine.wakeEarlyOnDataFailure) { on ->
                model.update { s ->
                    s.copy(engine = s.engine.copy(wakeEarlyOnDataFailure = on))
                }
            }
        }

        SectionLabel("Sound")
        Card {
            if (context.alarmStreamMuted()) {
                Text(
                    "The alarm volume on this phone is at zero. The alarm " +
                        "will vibrate but you will not hear it.",
                    style = Type.label, color = ink.warning,
                    modifier = Modifier.padding(bottom = 9.dp),
                )
            }
            Text("Volume ${settings.volume}%", style = Type.label,
                color = ink.textDim)
            AccentSlider(
                value = settings.volume.toFloat(),
                onChange = { value ->
                    model.update { it.copy(volume = Math.round(value / 5) * 5) }
                },
                range = 10f..100f,
                steps = 17,
            )
            Text("Fade in", style = Type.label, color = ink.textDim,
                modifier = Modifier.padding(top = 10.dp, bottom = 4.dp))
            Hint("Start quiet and climb to full volume over this long.")
            Segmented(
                Tones.FADE_CHOICES.map { seconds ->
                    (when (seconds) {
                        0 -> "Off"
                        60 -> "1 min"
                        else -> "$seconds s"
                    }) to seconds
                },
                settings.fadeSeconds,
            ) { value -> model.update { it.copy(fadeSeconds = value) } }

            Spacer(Modifier.height(7.dp))
            ToggleRow("Vibrate too", settings.vibrate) { on ->
                model.update { it.copy(vibrate = on) }
            }
            WideButton("Test the alarm sound") {
                player.start(Tones.DEFAULT_KEY, settings.volume / 100.0, 0)
            }
            WideButton("Stop") { player.stop() }
        }

        SectionLabel("Forecast")
        Card {
            Hint(
                model.engine.lastCheckAt?.let { at ->
                    "Last checked at " +
                        clockText(at, settings.twentyFourHour, withSuffix = true) +
                        ". " + (model.engine.decision?.headline ?: "")
                } ?: "Not checked yet."
            )
            Text(moonText(model.now), style = Type.small, color = ink.textFaint,
                modifier = Modifier.padding(bottom = 4.dp))
            WideButton("Check the forecast now", primary = true,
                enabled = !model.checking) {
                model.engine.invalidate()
                model.refresh(loud = true)
            }
        }

        SectionLabel("About")
        Card {
            Text("Weather Or Not", style = Type.body,
                fontWeight = FontWeight.SemiBold, color = ink.text)
            Hint("An alarm clock that wakes you earlier only when it snowed.")
            Hint("Idea: Ryan L Johnson. Direction: Randolph J Johnson. Code: Claude.")
            Hint("The rules are the same ones the desktop and browser " +
                "builds use, checked against the same conformance suite.")
            WideButton("Forget everything and start over") {
                model.forgetEverything()
            }
        }

        Spacer(Modifier.height(16.dp))
    }
}

/**
 * The two permissions that decide whether this is an alarm clock or a
 * decoration, stated plainly rather than asked for with a bare dialog.
 */
@Composable
private fun Permissions(context: Context) {
    val ink = Ink.palette
    var notificationsOk by remember {
        mutableStateOf(
            Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
                ContextCompat.checkSelfPermission(
                    context, Manifest.permission.POST_NOTIFICATIONS
                ) == PackageManager.PERMISSION_GRANTED
        )
    }
    val ask = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted -> notificationsOk = granted }

    val exactOk = remember {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S) true else
            context.getSystemService(AlarmManager::class.java)
                ?.canScheduleExactAlarms() ?: false
    }

    if (notificationsOk && exactOk) return

    SectionLabel("Needs your say-so")
    Card {
        if (!exactOk) {
            Text("Exact alarms are off", style = Type.body,
                fontWeight = FontWeight.SemiBold, color = ink.warning)
            Hint("Without this, Android may run the alarm minutes late or " +
                "hold it until the phone next wakes up. For an alarm clock " +
                "that is the difference between working and not.")
            WideButton("Open alarm settings") {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                    runCatching {
                        context.startActivity(
                            Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM,
                                Uri.parse("package:${context.packageName}"))
                        )
                    }
                }
            }
            if (!notificationsOk) Spacer(Modifier.height(10.dp))
        }
        if (!notificationsOk) {
            Text("Notifications are off", style = Type.body,
                fontWeight = FontWeight.SemiBold, color = ink.warning)
            Hint("The alarm screen comes up through a notification. Without " +
                "it the alarm can still sound, but nothing appears on a " +
                "locked phone.")
            WideButton("Allow notifications") {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                    ask.launch(Manifest.permission.POST_NOTIFICATIONS)
                }
            }
        }
    }
}

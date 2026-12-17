package com.hobochocolate.weatherornot.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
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
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.hobochocolate.weatherornot.AppViewModel
import com.hobochocolate.weatherornot.alarm.TonePlayer
import com.hobochocolate.weatherornot.core.Alarm
import com.hobochocolate.weatherornot.core.SNOOZE_CHOICES
import com.hobochocolate.weatherornot.core.Tones
import com.hobochocolate.weatherornot.core.WEEKDAYS
import com.hobochocolate.weatherornot.core.WEEKEND
import java.time.LocalDate
import java.time.YearMonth
import java.time.format.TextStyle
import java.util.Locale

/**
 * Editing one alarm, as a sheet over the list.
 *
 * Everything the desktop editor has: the time, a label, weekday circles,
 * a month calendar for one-off dates, the snow switch and its slider, the
 * tone chips and the snooze segments. Changes are written as they are
 * made rather than on a Save button, which is how the rest of the app
 * behaves and means nothing is lost if it is swiped away.
 */
@Composable
fun AlarmEditor(model: AppViewModel, alarm: Alarm, onClose: () -> Unit) {
    val ink = Ink.palette
    val settings = model.settings
    var month by remember { mutableStateOf(YearMonth.now()) }
    val player = remember { TonePlayer() }

    DisposableEffect(Unit) { onDispose { player.stop() } }

    fun change(update: (Alarm) -> Alarm) {
        model.replaceAlarm(update(alarm))
    }

    Column(Modifier.fillMaxSize().background(ink.bg)) {
        Row(
            Modifier
                .fillMaxWidth()
                .padding(horizontal = 12.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text("Back", style = Type.body.copy(fontWeight = FontWeight.SemiBold),
                color = ink.accent,
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .clickable(role = Role.Button) { player.stop(); onClose() }
                    .padding(horizontal = 6.dp, vertical = 4.dp))
            Text(alarm.label.ifBlank { "Alarm" }, style = Type.body,
                color = ink.text, fontWeight = FontWeight.SemiBold)
            Text("Delete", style = Type.body.copy(fontWeight = FontWeight.SemiBold),
                color = ink.danger,
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .clickable(role = Role.Button) {
                        player.stop()
                        model.deleteAlarm(alarm.id)
                        model.message = "Alarm deleted."
                        onClose()
                    }
                    .padding(horizontal = 6.dp, vertical = 4.dp))
        }
        Divider()

        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 14.dp),
        ) {
            // -- the time ---------------------------------------------------
            Row(
                Modifier.fillMaxWidth().padding(vertical = 12.dp),
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                val twelve = !settings.twentyFourHour
                val shownHour = if (!twelve) alarm.hour else
                    (alarm.hour % 12).let { if (it == 0) 12 else it }
                StepperColumn(
                    value = if (twelve) shownHour.toString()
                            else shownHour.toString().padStart(2, '0'),
                    unit = "HOUR",
                    onStep = { step ->
                        change { it.copy(hour = (it.hour + step + 24) % 24) }
                    },
                )
                Text(":", style = Type.hero, color = ink.textFaint,
                    modifier = Modifier.padding(horizontal = 2.dp))
                StepperColumn(
                    value = alarm.minute.toString().padStart(2, '0'),
                    unit = "MIN",
                    onStep = { step ->
                        change { it.copy(minute = (it.minute + step + 60) % 60) }
                    },
                )
                if (twelve) {
                    StepperColumn(
                        value = if (alarm.hour < 12) "AM" else "PM",
                        unit = null,
                        big = false,
                        onStep = { change { it.copy(hour = (it.hour + 12) % 24) } },
                    )
                }
            }

            // -- label ------------------------------------------------------
            Card {
                Text("Label", style = Type.label, color = ink.textDim,
                    modifier = Modifier.padding(bottom = 7.dp))
                TextBox(alarm.label, { text ->
                    change { it.copy(label = text.take(24)) }
                })
            }

            // -- repeat -----------------------------------------------------
            Card {
                Text("Repeat", style = Type.label, color = ink.textDim,
                    modifier = Modifier.padding(bottom = 7.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                    listOf("M", "T", "W", "T", "F", "S", "S")
                        .forEachIndexed { index, letter ->
                            val on = index in alarm.days
                            Box(
                                Modifier
                                    .weight(1f)
                                    .aspectRatio(1f)
                                    .clip(CircleShape)
                                    .background(if (on) ink.accent else ink.surfaceAlt)
                                    .clickable(role = Role.Checkbox) {
                                        change {
                                            it.copy(days = if (on)
                                                it.days - index
                                            else (it.days + index).sorted())
                                        }
                                    },
                                contentAlignment = Alignment.Center,
                            ) {
                                Text(letter, style = Type.small.copy(
                                    fontWeight = FontWeight.Bold),
                                    color = if (on) ink.accentText else ink.textDim)
                            }
                        }
                }
                Spacer(Modifier.height(9.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                    Chip("Weekdays") { change { it.copy(days = WEEKDAYS) } }
                    Chip("Weekend") { change { it.copy(days = WEEKEND) } }
                    Chip("Every day") {
                        change { it.copy(days = listOf(0, 1, 2, 3, 4, 5, 6)) }
                    }
                    Chip("Once") { change { it.copy(days = emptyList()) } }
                }
            }

            // -- one-off dates ----------------------------------------------
            Card {
                Text("Specific dates", style = Type.label, color = ink.textDim,
                    modifier = Modifier.padding(bottom = 4.dp))
                Hint("Tap a day for a one-off, on top of the repeat above.")
                MonthGrid(
                    month = month,
                    chosen = alarm.dates,
                    onMonth = { month = it },
                    onToggle = { date ->
                        val iso = date.toString()
                        change {
                            it.copy(dates = if (iso in it.dates) it.dates - iso
                                            else (it.dates + iso).sorted())
                        }
                    },
                )
            }

            // -- snow -------------------------------------------------------
            Card {
                ToggleRow("Wake early when it snows", alarm.snowAware) { on ->
                    change { it.copy(snowAware = on) }
                }
                Text(
                    "Wake up to ${alarm.earlyOffsetMinutes} minutes early",
                    style = Type.label,
                    color = if (alarm.snowAware) ink.textDim else ink.textFaint,
                    modifier = Modifier.padding(top = 10.dp),
                )
                AccentSlider(
                    value = alarm.earlyOffsetMinutes.toFloat(),
                    onChange = { value ->
                        change { it.copy(earlyOffsetMinutes =
                            (Math.round(value / 5f) * 5)) }
                    },
                    range = 5f..120f,
                    steps = 22,
                    enabled = alarm.snowAware,
                )
            }

            // -- sound ------------------------------------------------------
            Card {
                Text("Sound", style = Type.label, color = ink.textDim,
                    modifier = Modifier.padding(bottom = 4.dp))
                Hint("Tap to hear it.")
                Row(horizontalArrangement = Arrangement.spacedBy(7.dp),
                    modifier = Modifier.fillMaxWidth()) {
                    Tones.ORDER.take(3).forEach { tone ->
                        Chip(tone.label, selected = alarm.sound == tone.key) {
                            change { it.copy(sound = tone.key) }
                            player.start(tone.key,
                                model.settings.volume / 100.0, 0)
                        }
                    }
                }
                Spacer(Modifier.height(7.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                    Tones.ORDER.drop(3).forEach { tone ->
                        Chip(tone.label, selected = alarm.sound == tone.key) {
                            change { it.copy(sound = tone.key) }
                            player.start(tone.key,
                                model.settings.volume / 100.0, 0)
                        }
                    }
                }

                Text("Snooze", style = Type.label, color = ink.textDim,
                    modifier = Modifier.padding(top = 15.dp, bottom = 7.dp))
                Segmented(
                    options = SNOOZE_CHOICES.map { "$it min" to it },
                    selected = alarm.snoozeMinutes,
                    onSelect = { value ->
                        change { it.copy(snoozeMinutes = value) }
                    },
                )
            }

            Text(
                nextText(alarm, model),
                style = Type.small, color = ink.textFaint,
                textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth().padding(vertical = 14.dp),
            )
        }
    }
}

@Composable
private fun MonthGrid(
    month: YearMonth,
    chosen: List<String>,
    onMonth: (YearMonth) -> Unit,
    onToggle: (LocalDate) -> Unit,
) {
    val ink = Ink.palette
    val today = LocalDate.now()

    Row(
        Modifier.fillMaxWidth().padding(bottom = 7.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text("\u2039", style = Type.title, color = ink.accent,
            modifier = Modifier
                .clip(RoundedCornerShape(8.dp))
                .clickable { onMonth(month.minusMonths(1)) }
                .padding(horizontal = 10.dp))
        Text(
            month.month.getDisplayName(TextStyle.FULL, Locale.getDefault()) +
                " " + month.year,
            style = Type.body.copy(fontWeight = FontWeight.SemiBold),
            color = ink.text,
        )
        Text("\u203A", style = Type.title, color = ink.accent,
            modifier = Modifier
                .clip(RoundedCornerShape(8.dp))
                .clickable { onMonth(month.plusMonths(1)) }
                .padding(horizontal = 10.dp))
    }

    Row(Modifier.fillMaxWidth()) {
        listOf("M", "T", "W", "T", "F", "S", "S").forEach { letter ->
            Text(letter, style = Type.small.copy(fontWeight = FontWeight.Bold),
                color = ink.textFaint, textAlign = TextAlign.Center,
                modifier = Modifier.weight(1f))
        }
    }

    // The grid is a fixed number of cells, so a plain Column of Rows
    // avoids nesting a lazy grid inside a scrolling column.
    val first = month.atDay(1)
    val lead = (first.dayOfWeek.value - 1)          // Monday is 1 in java.time
    val days = month.lengthOfMonth()
    val cells = lead + days
    val rows = (cells + 6) / 7

    Column {
        repeat(rows) { row ->
            Row(Modifier.fillMaxWidth()) {
                repeat(7) { column ->
                    val index = row * 7 + column
                    val day = index - lead + 1
                    if (day < 1 || day > days) {
                        Box(Modifier.weight(1f).aspectRatio(1f))
                    } else {
                        val date = month.atDay(day)
                        val iso = date.toString()
                        val on = iso in chosen
                        val past = date.isBefore(today)
                        Box(
                            Modifier
                                .weight(1f)
                                .aspectRatio(1f)
                                .padding(1.5.dp)
                                .clip(RoundedCornerShape(9.dp))
                                .background(if (on) ink.accent else Color.Transparent)
                                .clickable(enabled = !past) { onToggle(date) },
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(
                                day.toString(),
                                style = Type.label,
                                color = when {
                                    on -> ink.accentText
                                    past -> ink.textFaint.copy(alpha = 0.45f)
                                    date == today -> ink.accent
                                    else -> ink.textDim
                                },
                            )
                        }
                    }
                }
            }
        }
    }
}

private fun nextText(alarm: Alarm, model: AppViewModel): String {
    if (!alarm.enabled) return "This alarm is switched off."
    val next = alarm.nextOccurrence(model.now) ?: return "This will never ring."
    val day = next.dayOfWeek.getDisplayName(TextStyle.FULL, Locale.getDefault())
    return "Next: $day at " +
        clockText(next, model.settings.twentyFourHour, withSuffix = true)
}

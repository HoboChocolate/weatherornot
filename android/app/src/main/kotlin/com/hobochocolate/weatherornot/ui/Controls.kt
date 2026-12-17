package com.hobochocolate.weatherornot.ui

import androidx.compose.animation.core.animateDpAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import java.time.LocalDateTime

/**
 * The phone-shaped controls.
 *
 * The desktop build drew these by hand on a Tk canvas - toggle switches,
 * segmented pills, chips, a bottom tab bar - precisely so the Android
 * build would be a translation rather than a redesign. These are the same
 * controls, in Compose, using the same palette.
 *
 * Material 3's own components are mostly not used: they would look right
 * for Android and wrong next to the desktop and the browser, and the
 * whole point of the exercise was three builds that look like one app.
 */

@Composable
fun Card(
    modifier: Modifier = Modifier,
    content: @Composable androidx.compose.foundation.layout.ColumnScope.() -> Unit,
) {
    val ink = Ink.palette
    Column(
        modifier
            .fillMaxWidth()
            .padding(bottom = 10.dp)
            .clip(RoundedCornerShape(16.dp))
            .background(ink.surface)
            .padding(14.dp),
        content = content,
    )
}

@Composable
fun SectionLabel(text: String, modifier: Modifier = Modifier) {
    Text(
        text.uppercase(),
        modifier = modifier.padding(start = 4.dp, top = 14.dp, bottom = 7.dp),
        style = Type.caps,
        color = Ink.palette.textFaint,
    )
}

@Composable
fun Hint(text: String) {
    Text(text, style = Type.small, color = Ink.palette.textFaint,
        modifier = Modifier.padding(bottom = 8.dp))
}

@Composable
fun Toggle(checked: Boolean, onChange: (Boolean) -> Unit,
           enabled: Boolean = true) {
    val ink = Ink.palette
    val knob by animateDpAsState(if (checked) 22.dp else 3.dp, label = "knob")
    Box(
        Modifier
            .size(48.dp, 28.dp)
            .clip(CircleShape)
            .background(if (checked) ink.accent else ink.switchOff)
            .clickable(enabled = enabled, role = Role.Switch) { onChange(!checked) },
    ) {
        Box(
            Modifier
                .offset(x = knob, y = 3.dp)
                .size(22.dp)
                .clip(CircleShape)
                .background(Color.White)
        )
    }
}

/**
 * A labelled switch.
 *
 * [onChange] is last so the trailing-lambda form works: with it in the
 * middle, `ToggleRow("x", on) { ... }` silently hands the lambda to the
 * last parameter instead, which the compiler then reports as a type
 * error several lines away from the actual mistake.
 */
@Composable
fun ToggleRow(
    label: String,
    checked: Boolean,
    note: String? = null,
    enabled: Boolean = true,
    onChange: (Boolean) -> Unit,
) {
    val ink = Ink.palette
    Row(
        Modifier.fillMaxWidth().padding(vertical = 7.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(label, style = Type.body,
                color = if (enabled) ink.text else ink.textFaint)
            if (note != null) {
                Text(note, style = Type.small, color = ink.textFaint)
            }
        }
        Spacer(Modifier.width(12.dp))
        Toggle(checked, onChange, enabled)
    }
}

@Composable
fun Chip(
    text: String,
    selected: Boolean = false,
    tonal: Boolean = false,
    onClick: () -> Unit,
) {
    val ink = Ink.palette
    val background = when {
        selected || tonal -> ink.accent
        else -> ink.surfaceAlt
    }
    val foreground = when {
        selected || tonal -> ink.accentText
        else -> ink.textDim
    }
    Text(
        text,
        style = Type.label.copy(fontWeight = FontWeight.SemiBold),
        color = foreground,
        modifier = Modifier
            .clip(CircleShape)
            .background(background)
            .clickable(onClick = onClick, role = Role.Button)
            .padding(horizontal = 13.dp, vertical = 7.dp),
    )
}

@Composable
fun <T> Segmented(
    options: List<Pair<String, T>>,
    selected: T,
    onSelect: (T) -> Unit,
) {
    val ink = Ink.palette
    Row(
        Modifier
            .clip(CircleShape)
            .background(ink.surfaceAlt)
            .padding(3.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        options.forEach { (label, value) ->
            val on = value == selected
            Text(
                label,
                style = Type.label.copy(fontWeight = FontWeight.SemiBold),
                color = if (on) ink.accentText else ink.textDim,
                modifier = Modifier
                    .clip(CircleShape)
                    .background(if (on) ink.accent else Color.Transparent)
                    .clickable(role = Role.Tab) { onSelect(value) }
                    .padding(horizontal = 13.dp, vertical = 6.dp),
            )
        }
    }
}

@Composable
fun WideButton(
    text: String,
    primary: Boolean = false,
    enabled: Boolean = true,
    onClick: () -> Unit,
) {
    val ink = Ink.palette
    Text(
        text,
        style = Type.body.copy(fontWeight = FontWeight.SemiBold),
        color = when {
            !enabled -> ink.textFaint
            primary -> ink.accentText
            else -> ink.text
        },
        textAlign = TextAlign.Center,
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(if (primary) ink.accent else ink.surfaceAlt)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .padding(vertical = 13.dp),
    )
}

@Composable
fun RoundButton(
    glyph: String,
    big: Boolean = false,
    primary: Boolean = false,
    enabled: Boolean = true,
    onClick: () -> Unit,
) {
    val ink = Ink.palette
    val size = if (big) 68.dp else 54.dp
    Box(
        Modifier
            .size(size)
            .clip(CircleShape)
            .background(if (primary) ink.accent else ink.surfaceAlt)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            glyph,
            style = if (big) Type.title else Type.body,
            color = when {
                !enabled -> ink.textFaint
                primary -> ink.accentText
                else -> ink.text
            },
        )
    }
}

@Composable
fun TextBox(
    value: String,
    onChange: (String) -> Unit,
    placeholder: String = "",
    modifier: Modifier = Modifier,
) {
    val ink = Ink.palette
    TextField(
        value = value,
        onValueChange = onChange,
        singleLine = true,
        placeholder = { Text(placeholder, style = Type.body, color = ink.textFaint) },
        textStyle = Type.body.copy(color = ink.text),
        colors = TextFieldDefaults.colors(
            focusedContainerColor = ink.bg,
            unfocusedContainerColor = ink.bg,
            focusedIndicatorColor = ink.accent,
            unfocusedIndicatorColor = ink.divider,
            cursorColor = ink.accent,
        ),
        shape = RoundedCornerShape(11.dp),
        modifier = modifier.fillMaxWidth(),
    )
}

@Composable
fun AccentSlider(
    value: Float,
    onChange: (Float) -> Unit,
    range: ClosedFloatingPointRange<Float>,
    steps: Int = 0,
    enabled: Boolean = true,
    onDone: () -> Unit = {},
) {
    val ink = Ink.palette
    Slider(
        value = value,
        onValueChange = onChange,
        onValueChangeFinished = onDone,
        valueRange = range,
        steps = steps,
        enabled = enabled,
        colors = SliderDefaults.colors(
            thumbColor = ink.accent,
            activeTrackColor = ink.accent,
            inactiveTrackColor = ink.switchOff,
            disabledThumbColor = ink.switchOff,
            disabledActiveTrackColor = ink.switchOff,
        ),
    )
}

/** A column of up/down arrows with a big number between them. */
@Composable
fun StepperColumn(
    value: String,
    unit: String?,
    onStep: (Int) -> Unit,
    big: Boolean = true,
) {
    val ink = Ink.palette
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text("\u25B2", style = Type.body, color = ink.textFaint,
            modifier = Modifier
                .clip(RoundedCornerShape(8.dp))
                .clickable { onStep(1) }
                .padding(horizontal = 11.dp, vertical = 4.dp))
        Text(
            value,
            style = if (big) Type.hero else Type.clock,
            color = ink.text,
            modifier = Modifier.padding(horizontal = 2.dp),
        )
        if (unit != null) {
            Text(unit, style = Type.small, color = ink.textFaint)
        }
        Text("\u25BC", style = Type.body, color = ink.textFaint,
            modifier = Modifier
                .clip(RoundedCornerShape(8.dp))
                .clickable { onStep(-1) }
                .padding(horizontal = 11.dp, vertical = 4.dp))
    }
}

@Composable
fun Divider() {
    Box(
        Modifier
            .fillMaxWidth()
            .height(1.dp)
            .background(Ink.palette.divider)
    )
}

@Composable
fun EmptyNote(text: String) {
    val ink = Ink.palette
    Text(
        text,
        style = Type.label,
        color = ink.textFaint,
        textAlign = TextAlign.Center,
        modifier = Modifier
            .fillMaxWidth()
            .padding(bottom = 9.dp)
            .clip(RoundedCornerShape(16.dp))
            .background(ink.surface)
            .padding(22.dp),
    )
}

// -- formatting the same way all three builds do ---------------------------

fun clockText(moment: LocalDateTime, twentyFourHour: Boolean,
              withSuffix: Boolean = false): String {
    val minute = moment.minute.toString().padStart(2, '0')
    if (twentyFourHour) {
        return moment.hour.toString().padStart(2, '0') + ":" + minute
    }
    var hour = moment.hour % 12
    if (hour == 0) hour = 12
    val suffix = if (!withSuffix) "" else
        if (moment.hour < 12) " AM" else " PM"
    return "$hour:$minute$suffix"
}

fun alarmClockText(hour: Int, minute: Int, twentyFourHour: Boolean): String {
    val m = minute.toString().padStart(2, '0')
    if (twentyFourHour) return hour.toString().padStart(2, '0') + ":" + m
    var h = hour % 12
    if (h == 0) h = 12
    return "$h:$m"
}

fun meridiem(hour: Int, twentyFourHour: Boolean): String =
    if (twentyFourHour) "" else if (hour < 12) "AM" else "PM"

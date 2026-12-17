package com.hobochocolate.weatherornot.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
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
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hobochocolate.weatherornot.AppViewModel
import kotlinx.coroutines.delay

/**
 * The five tabs, and the bar across the bottom.
 *
 * Same five as the desktop window, in the same order, drawn with the same
 * stroke weight. The desktop drew its icons on a canvas; these are the
 * same paths through Compose's path parser, so nothing had to be exported
 * as an asset.
 */
enum class Tab(val label: String, val paths: List<String>) {
    Alarm("Alarm", listOf(
        "M12 21a8 8 0 1 0 0-16 8 8 0 0 0 0 16Z",
        "M12 7v5l3 2M5 4 2.5 6.5M19 4l2.5 2.5")),
    Timer("Timer", listOf(
        "M12 22a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z", "M12 13V8M10 2h4")),
    Stopwatch("Stopwatch", listOf(
        "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z", "M12 12l4-4")),
    World("World", listOf(
        "M12 21.5a9.5 9.5 0 1 0 0-19 9.5 9.5 0 0 0 0 19Z",
        "M2.5 12h19M12 2.5c2.6 2.6 3.9 6 3.9 9.5s-1.3 6.9-3.9 9.5c-2.6-2.6-3.9-6-3.9-9.5S9.4 5.1 12 2.5Z")),
    Settings("Settings", listOf(
        "M19.4 13.9a7.9 7.9 0 0 0 0-3.8l2-1.5-2-3.4-2.3 1a7.9 7.9 0 0 0-3.3-1.9L13.4 2h-4l-.4 2.3a7.9 7.9 0 0 0-3.3 1.9l-2.3-1-2 3.4 2 1.5a7.9 7.9 0 0 0 0 3.8l-2 1.5 2 3.4 2.3-1a7.9 7.9 0 0 0 3.3 1.9l.4 2.3h4l.4-2.3a7.9 7.9 0 0 0 3.3-1.9l2.3 1 2-3.4-2-1.5Z",
        "M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z")),
}

@Composable
fun Shell(model: AppViewModel) {
    val ink = Ink.palette
    var tab by remember { mutableStateOf(Tab.Alarm) }
    var editing by remember { mutableStateOf<String?>(null) }

    Column(
        Modifier
            .fillMaxSize()
            .background(ink.bg)
            .statusBarsPadding(),
    ) {
        Row(
            Modifier.fillMaxWidth().padding(start = 18.dp, end = 18.dp,
                top = 14.dp, bottom = 8.dp),
            verticalAlignment = Alignment.Bottom,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(tab.label, style = Type.title, color = ink.text)
            Text(
                clockText(model.now, model.settings.twentyFourHour,
                    withSuffix = true).lowercase(),
                style = Type.label, color = ink.textDim,
            )
        }

        Box(Modifier.weight(1f)) {
            when (tab) {
                Tab.Alarm -> AlarmScreen(model, onEdit = { editing = it })
                Tab.Timer -> TimerScreen(model)
                Tab.Stopwatch -> StopwatchScreen(model)
                Tab.World -> WorldScreen(model)
                Tab.Settings -> SettingsScreen(model)
            }

            val id = editing
            if (id != null) {
                val alarm = model.state.alarms.firstOrNull { it.id == id }
                if (alarm == null) {
                    editing = null
                } else {
                    AlarmEditor(
                        model = model,
                        alarm = alarm,
                        onClose = { editing = null },
                    )
                }
            }

            model.message?.let { text ->
                Toast(text) { model.message = null }
            }
        }

        TabBar(tab) { tab = it }
    }
}

@Composable
private fun TabBar(selected: Tab, onSelect: (Tab) -> Unit) {
    val ink = Ink.palette
    Row(
        Modifier
            .fillMaxWidth()
            .background(ink.navBg)
            .navigationBarsPadding()
            .padding(top = 6.dp, bottom = 6.dp),
    ) {
        Tab.entries.forEach { tab ->
            val on = tab == selected
            Column(
                Modifier
                    .weight(1f)
                    .clickable(role = Role.Tab) { onSelect(tab) }
                    .padding(vertical = 4.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                val tint = if (on) ink.accent else ink.navInactive
                Canvas(Modifier.size(22.dp)) {
                    // The paths are drawn on a 24x24 grid, the same one
                    // the desktop icons use, so scale from the corner.
                    scale(size.width / 24f, size.height / 24f, pivot = Offset.Zero) {
                        tab.paths.forEach { data ->
                            drawPath(
                                PathParser().parsePathString(data).toPath(),
                                tint,
                                style = Stroke(
                                    width = 1.9f,
                                    cap = StrokeCap.Round,
                                    join = StrokeJoin.Round,
                                ),
                            )
                        }
                    }
                }
                Text(tab.label, style = Type.small.copy(fontSize = 11.sp),
                    color = tint)
            }
        }
    }
}

/** A line that appears, says one thing and goes away. */
@Composable
private fun Toast(text: String, onDone: () -> Unit) {
    val ink = Ink.palette
    LaunchedEffect(text) {
        delay(3_200)
        onDone()
    }
    Box(Modifier.fillMaxSize().padding(14.dp), contentAlignment = Alignment.TopCenter) {
        Text(
            text,
            style = Type.label,
            color = ink.text,
            modifier = Modifier
                .clip(RoundedCornerShape(11.dp))
                .background(ink.surfaceAlt)
                .clickable { onDone() }
                .padding(horizontal = 13.dp, vertical = 10.dp),
        )
    }
}

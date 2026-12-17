package com.hobochocolate.weatherornot.ui

import androidx.compose.foundation.Canvas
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
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.hobochocolate.weatherornot.AppViewModel
import com.hobochocolate.weatherornot.core.FINISHED
import com.hobochocolate.weatherornot.core.IDLE
import com.hobochocolate.weatherornot.core.PAUSED
import com.hobochocolate.weatherornot.core.RUNNING
import com.hobochocolate.weatherornot.core.TIMER_PRESETS
import com.hobochocolate.weatherornot.core.formatDuration
import java.time.LocalDateTime

@Composable
fun TimerScreen(model: AppViewModel) {
    val ink = Ink.palette
    // Reading tick is what subscribes this screen to the view model's
    // clock: the timer itself is a plain object from :core with no idea
    // Compose exists, which is why it can be tested without it.
    @Suppress("UNUSED_VARIABLE") val beat = model.tick
    val timer = model.timer
    val running = timer.state != IDLE

    Column(
        Modifier.fillMaxSize().padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        if (running) {
            Box(
                Modifier.fillMaxWidth().widthIn(max = 260.dp).aspectRatio(1f),
                contentAlignment = Alignment.Center,
            ) {
                Canvas(Modifier.fillMaxSize()) {
                    val stroke = size.minDimension * 0.036f
                    val inset = stroke / 2
                    drawArc(
                        color = ink.surfaceAlt,
                        startAngle = -90f, sweepAngle = 360f, useCenter = false,
                        topLeft = androidx.compose.ui.geometry.Offset(inset, inset),
                        size = Size(size.width - stroke, size.height - stroke),
                        style = Stroke(width = stroke),
                    )
                    drawArc(
                        color = ink.accent,
                        startAngle = -90f,
                        sweepAngle = (360f * timer.progress()).toFloat(),
                        useCenter = false,
                        topLeft = androidx.compose.ui.geometry.Offset(inset, inset),
                        size = Size(size.width - stroke, size.height - stroke),
                        style = Stroke(width = stroke, cap = StrokeCap.Round),
                    )
                }
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(formatDuration(timer.remaining()), style = Type.hero,
                        color = ink.text)
                    Text(
                        when (timer.state) {
                            PAUSED -> "PAUSED"
                            FINISHED -> "DONE"
                            else -> "REMAINING"
                        },
                        style = Type.small, color = ink.textFaint,
                    )
                }
            }
            Spacer(Modifier.height(10.dp))
            Text(
                if (timer.state == RUNNING) {
                    val ends = LocalDateTime.now()
                        .plusSeconds(timer.remaining().toLong())
                    "Ends at " + clockText(ends, model.settings.twentyFourHour,
                        withSuffix = true)
                } else "",
                style = Type.small, color = ink.textDim,
                textAlign = TextAlign.Center,
            )
        } else {
            Row(
                Modifier.fillMaxWidth().padding(bottom = 10.dp),
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                val total = Math.round(timer.duration).toInt()
                listOf(
                    Triple("HOURS", total / 3600, 3600),
                    Triple("MIN", (total % 3600) / 60, 60),
                    Triple("SEC", total % 60, 1),
                ).forEachIndexed { index, (unit, value, size) ->
                    if (index > 0) {
                        Text(":", style = Type.clock, color = ink.textFaint,
                            modifier = Modifier.padding(horizontal = 2.dp))
                    }
                    StepperColumn(
                        value = value.toString().padStart(2, '0'),
                        unit = unit,
                        big = false,
                        onStep = { step ->
                            timer.setDuration(
                                (timer.duration + step * size)
                                    .coerceIn(0.0, 86_399.0))
                            model.bump()
                        },
                    )
                }
            }
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(7.dp,
                    Alignment.CenterHorizontally),
            ) {
                TIMER_PRESETS.take(3).forEach { (label, seconds) ->
                    Chip(label) {
                        timer.setDuration(seconds.toDouble())
                        timer.start()
                        model.bump()
                    }
                }
            }
            Spacer(Modifier.height(7.dp))
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(7.dp,
                    Alignment.CenterHorizontally),
            ) {
                TIMER_PRESETS.drop(3).forEach { (label, seconds) ->
                    Chip(label) {
                        timer.setDuration(seconds.toDouble())
                        timer.start()
                        model.bump()
                    }
                }
            }
        }

        Spacer(Modifier.height(20.dp))
        Row(
            horizontalArrangement = Arrangement.spacedBy(15.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            RoundButton("\u2715", enabled = running) {
                timer.reset(); model.bump()
            }
            RoundButton(
                if (timer.state == RUNNING) "\u23F8" else "\u25B6",
                big = true, primary = true,
                enabled = running || timer.duration > 0,
            ) {
                if (timer.state == FINISHED) timer.reset() else timer.toggle()
                model.bump()
            }
            RoundButton("+1", enabled = running) {
                timer.add(60.0); model.bump()
            }
        }
    }
}

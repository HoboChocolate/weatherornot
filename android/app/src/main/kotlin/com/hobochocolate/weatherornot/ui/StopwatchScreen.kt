package com.hobochocolate.weatherornot.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.hobochocolate.weatherornot.AppViewModel
import com.hobochocolate.weatherornot.core.RUNNING
import com.hobochocolate.weatherornot.core.formatDuration

@Composable
fun StopwatchScreen(model: AppViewModel) {
    val ink = Ink.palette
    // Reading tick is what subscribes this screen to the view model's
    // clock: the stopwatch itself is a plain object from :core with no idea
    // Compose exists, which is why it can be tested without it.
    @Suppress("UNUSED_VARIABLE") val beat = model.tick
    val watch = model.stopwatch
    val running = watch.state == RUNNING
    val (best, worst) = watch.bestAndWorst()

    Column(
        Modifier.fillMaxSize().padding(horizontal = 16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Spacer(Modifier.height(26.dp))
        Text(formatDuration(watch.elapsed(), true), style = Type.hero,
            color = ink.text)
        Text(
            when {
                running -> "Running"
                watch.elapsed() > 0 -> "Stopped"
                else -> "Ready"
            },
            style = Type.label, color = ink.textDim,
        )

        Spacer(Modifier.height(20.dp))
        Row(
            horizontalArrangement = Arrangement.spacedBy(15.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            RoundButton(
                if (running) "\u2691" else "\u21BA",
                enabled = running || watch.elapsed() > 0 || watch.laps.isNotEmpty(),
            ) {
                if (running) watch.lap() else watch.reset()
                model.bump()
            }
            RoundButton(
                if (running) "\u23F8" else "\u25B6",
                big = true, primary = true,
            ) {
                watch.toggle(); model.bump()
            }
        }

        Spacer(Modifier.height(18.dp))
        LazyColumn(Modifier.fillMaxWidth().heightIn(max = 240.dp)) {
            items(watch.lapRows()) { row ->
                Row(
                    Modifier.fillMaxWidth().padding(vertical = 8.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text("Lap ${row.number}", style = Type.label,
                        color = ink.textFaint)
                    Text(
                        formatDuration(row.length, true),
                        style = Type.label,
                        color = when (row.number) {
                            best -> ink.success
                            worst -> ink.warning
                            else -> ink.text
                        },
                    )
                    Text(formatDuration(row.cumulative, true), style = Type.label,
                        color = ink.textFaint)
                }
                Divider()
            }
        }
    }
}

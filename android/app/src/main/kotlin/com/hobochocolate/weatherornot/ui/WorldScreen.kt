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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.hobochocolate.weatherornot.AppViewModel
import com.hobochocolate.weatherornot.core.City
import com.hobochocolate.weatherornot.data.HttpWeather
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.temporal.ChronoUnit

/**
 * What time it is somewhere else.
 *
 * Offsets come from the system tz database rather than being stored, so
 * daylight saving looks after itself - the same choice the desktop made.
 */
@Composable
fun WorldScreen(model: AppViewModel) {
    val ink = Ink.palette
    var editing by remember { mutableStateOf(false) }
    var search by remember { mutableStateOf("") }
    var found by remember { mutableStateOf<List<HttpWeather.Found>>(emptyList()) }
    var searching by remember { mutableStateOf(false) }

    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 14.dp),
    ) {
        Row(
            Modifier.fillMaxWidth().padding(start = 4.dp, top = 10.dp,
                bottom = 7.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text("CITIES", style = Type.caps, color = ink.textFaint)
            Text(
                if (editing) "Done" else "Edit",
                style = Type.label.copy(fontWeight = FontWeight.SemiBold),
                color = ink.accent,
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .clickable(role = Role.Button) { editing = !editing }
                    .padding(horizontal = 6.dp, vertical = 4.dp),
            )
        }

        if (model.settings.cities.isEmpty()) {
            EmptyNote("No cities yet. Add one below.")
        }

        model.settings.cities.forEachIndexed { index, city ->
            Row(
                Modifier
                    .fillMaxWidth()
                    .padding(bottom = 9.dp)
                    .clip(RoundedCornerShape(16.dp))
                    .background(ink.surface)
                    .padding(horizontal = 14.dp, vertical = 13.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Column(Modifier.weight(1f)) {
                    Text(city.name, style = Type.body,
                        fontWeight = FontWeight.SemiBold, color = ink.text)
                    Text(offsetText(city.timezone), style = Type.small,
                        color = ink.textFaint)
                }
                if (editing) {
                    Text("\u2715", style = Type.body, color = ink.danger,
                        modifier = Modifier
                            .clip(RoundedCornerShape(8.dp))
                            .clickable(role = Role.Button) {
                                model.removeCity(index)
                            }
                            .padding(8.dp))
                } else {
                    Text(
                        cityTime(city.timezone, model.settings.twentyFourHour),
                        style = Type.clock, color = ink.text,
                    )
                }
            }
        }

        Card {
            Text("Add a city", style = Type.label, color = ink.textDim,
                modifier = Modifier.padding(bottom = 7.dp))
            TextBox(search, { text ->
                search = text
                if (text.trim().length >= 2) {
                    searching = true
                    model.search(text) { results ->
                        found = results
                        searching = false
                    }
                } else {
                    found = emptyList()
                }
            }, placeholder = "Paris")

            if (searching) {
                Spacer(Modifier.height(8.dp))
                Hint("Looking\u2026")
            }
            if (found.isNotEmpty()) {
                Spacer(Modifier.height(8.dp))
                Column(verticalArrangement = Arrangement.spacedBy(7.dp)) {
                    found.take(5).forEach { place ->
                        Chip(place.full) {
                            model.addCity(City(place.name, place.timezone))
                            search = ""
                            found = emptyList()
                        }
                    }
                }
            }
        }

        Spacer(Modifier.height(14.dp))
    }
}

private fun cityTime(zone: String, twentyFourHour: Boolean): String = try {
    val there = ZonedDateTime.now(ZoneId.of(zone))
    clockText(there.toLocalDateTime(), twentyFourHour, withSuffix = true)
} catch (error: Exception) {
    "--:--"
}

private fun offsetText(zone: String): String = try {
    val here = ZonedDateTime.now()
    val there = ZonedDateTime.now(ZoneId.of(zone))
    val hours = ChronoUnit.MINUTES.between(
        here.toLocalDateTime(), there.toLocalDateTime()) / 60.0
    val rounded = Math.round(hours).toInt()
    when {
        rounded == 0 -> "Same time as you"
        rounded > 0 -> "+$rounded hours from you"
        else -> "$rounded hours from you"
    }
} catch (error: Exception) {
    zone
}

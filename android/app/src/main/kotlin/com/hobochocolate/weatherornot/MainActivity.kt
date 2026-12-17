package com.hobochocolate.weatherornot

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.LaunchedEffect
import androidx.lifecycle.viewmodel.compose.viewModel
import com.hobochocolate.weatherornot.alarm.RingingActivity
import com.hobochocolate.weatherornot.ui.Shell
import com.hobochocolate.weatherornot.ui.WeatherOrNotTheme

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContent {
            val model: AppViewModel = viewModel()
            WeatherOrNotTheme(model.settings.theme) {
                Shell(model)

                // If the app happens to be open when an alarm comes due -
                // the user is looking at it at 6:29 - the receiver still
                // fires, but this catches the case where the process was
                // alive and the broadcast was missed.
                LaunchedEffect(model.tick) {
                    model.dueNow()?.let { id ->
                        RingingActivity.show(this@MainActivity, id,
                            snoozed = false,
                            early = model.engine.decision?.trigger == true)
                    }
                }
            }
        }
    }
}

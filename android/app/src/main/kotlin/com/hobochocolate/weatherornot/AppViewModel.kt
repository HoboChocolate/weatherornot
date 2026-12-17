package com.hobochocolate.weatherornot

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.hobochocolate.weatherornot.alarm.RuntimeStore
import com.hobochocolate.weatherornot.alarm.Scheduling
import com.hobochocolate.weatherornot.core.Alarm
import com.hobochocolate.weatherornot.core.AlarmList
import com.hobochocolate.weatherornot.core.AppSettings
import com.hobochocolate.weatherornot.core.AppState
import com.hobochocolate.weatherornot.core.City
import com.hobochocolate.weatherornot.core.Conditions
import com.hobochocolate.weatherornot.core.Countdown
import com.hobochocolate.weatherornot.core.Decide
import com.hobochocolate.weatherornot.core.Engine
import com.hobochocolate.weatherornot.core.EngineState
import com.hobochocolate.weatherornot.core.Place
import com.hobochocolate.weatherornot.core.RUNNING
import com.hobochocolate.weatherornot.core.Stopwatch
import com.hobochocolate.weatherornot.core.fetchSpan
import com.hobochocolate.weatherornot.core.thresholdsFrom
import com.hobochocolate.weatherornot.data.HttpWeather
import com.hobochocolate.weatherornot.data.Storage
import java.time.LocalDateTime
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * One place that holds the app's state while a screen is open.
 *
 * The screens are the only thing that needs this. Everything that has to
 * work with no screen open - the forecast check, the alarm itself, the
 * reboot - goes through [Scheduling] and the receivers instead, because a
 * view model is gone the moment the user leaves.
 */
class AppViewModel(app: Application) : AndroidViewModel(app) {

    private val storage = Storage(app)
    private val weather = HttpWeather()

    var state by mutableStateOf(storage.load())
        private set

    val settings: AppSettings get() = state.settings

    var engine = Engine(state.settings.engine, AlarmList(state.alarms))
        private set

    var now by mutableStateOf(LocalDateTime.now())
        private set
    var conditions by mutableStateOf<Conditions?>(null)
        private set
    var checking by mutableStateOf(false)
        private set
    var message by mutableStateOf<String?>(null)
    var animationStep by mutableStateOf(0)
        private set

    val timer = Countdown(300.0)
    val stopwatch = Stopwatch()
    /** Bumped so Compose redraws while a timer or the stopwatch runs. */
    var tick by mutableStateOf(0)
        private set

    /**
     * Nudge the screens to redraw.
     *
     * The timer and the stopwatch are plain objects from :core with no
     * notion of Compose, which is the point - they are tested without it.
     * Touching them from a button does not invalidate anything by itself,
     * so the button says so.
     */
    fun bump() { tick++ }

    private var ticker: Job? = null

    init {
        EngineState.restore(engine, RuntimeStore(app).load())
        startTicking()
        reschedule()
        refresh()
    }

    private fun startTicking() {
        ticker?.cancel()
        ticker = viewModelScope.launch {
            while (true) {
                now = LocalDateTime.now()
                tick++
                if (settings.animate) animationStep++
                if (timer.tick()) message = "Timer finished."
                // The stopwatch shows tenths, so it needs a faster beat
                // than a clock that only changes once a minute.
                delay(if (stopwatch.state == RUNNING) 100L else 500L)
            }
        }
    }

    // -- settings ----------------------------------------------------------

    fun update(change: (AppSettings) -> AppSettings) {
        state = state.copy(settings = change(state.settings))
        engine.settings = state.settings.engine
        engine.invalidate()
        storage.save(state)
        reschedule()
    }

    fun setPlace(place: Place) {
        update { it.copy(place = place) }
        refresh(loud = true)
    }

    fun addCity(city: City) =
        update { it.copy(cities = it.cities + city) }

    fun removeCity(index: Int) = update {
        it.copy(cities = it.cities.filterIndexed { at, _ -> at != index })
    }

    fun forgetEverything() {
        storage.clear()
        state = AppState()
        engine = Engine(state.settings.engine, AlarmList(state.alarms))
        storage.save(state)
        reschedule()
        message = "Back to the defaults."
    }

    // -- alarms ------------------------------------------------------------

    fun saveAlarms(alarms: List<Alarm>) {
        state = state.copy(alarms = alarms)
        engine.alarms = AlarmList(alarms)
        engine.invalidate()
        storage.save(state)
        reschedule()
        refresh()
    }

    fun addAlarm(): Alarm {
        val alarm = Alarm(label = "Alarm", hour = 7, minute = 0)
        saveAlarms(state.alarms + alarm)
        return alarm
    }

    fun replaceAlarm(alarm: Alarm) =
        saveAlarms(state.alarms.map { if (it.id == alarm.id) alarm else it })

    fun deleteAlarm(id: String) =
        saveAlarms(state.alarms.filterNot { it.id == id })

    fun toggleAlarm(id: String) = saveAlarms(state.alarms.map {
        if (it.id == id) it.copy(enabled = !it.enabled) else it
    })

    // -- the forecast -------------------------------------------------------

    fun refresh(loud: Boolean = false) {
        if (checking) return
        checking = true
        if (loud) message = "Checking the forecast\u2026"

        viewModelScope.launch {
            val place = settings.place
            val moment = LocalDateTime.now()
            val window = engine.forecastWindow(moment)

            val result = withContext(Dispatchers.IO) {
                val current = weather.current(place.latitude, place.longitude)
                val decision = if (window == null) null else try {
                    val span = fetchSpan(window, moment)
                    val samples = weather.hourly(place.latitude, place.longitude,
                        span.first, span.second)
                    Decide.decide(samples, window.first, window.second,
                        thresholdsFrom(settings.engine), dataOk = true)
                } catch (error: Exception) {
                    Decide.decide(emptyList(), window.first, window.second,
                        thresholdsFrom(settings.engine), dataOk = false)
                }
                Pair(current, decision)
            }

            conditions = result.first
            val decision = result.second
            if (decision != null && window != null) {
                engine.noteDecision(decision, window)
                Scheduling.saveRuntime(getApplication(), engine)
                reschedule()
                if (loud) message = decision.headline
            } else if (loud) {
                message = if (result.first.ok) "Nothing snow-aware to check for"
                          else "Could not reach the forecast."
            }
            checking = false
        }
    }

    /** Town search for the place picker. */
    fun search(text: String, onResult: (List<HttpWeather.Found>) -> Unit) {
        viewModelScope.launch {
            val found = withContext(Dispatchers.IO) {
                runCatching { weather.search(text) }.getOrDefault(emptyList())
            }
            onResult(found)
        }
    }

    // -- ringing while the app is open --------------------------------------

    fun dueNow(): String? {
        val due = engine.due(now).firstOrNull()
        if (due != null) return due.alarm.id
        return engine.snoozedDue(now).firstOrNull()
    }

    private fun reschedule() {
        Scheduling.saveRuntime(getApplication(), engine)
        Scheduling.apply(getApplication(), engine, LocalDateTime.now())
    }
}

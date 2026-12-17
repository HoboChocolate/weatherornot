package com.hobochocolate.weatherornot

import com.hobochocolate.weatherornot.core.AppState
import com.hobochocolate.weatherornot.core.Store
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/**
 * A second pair of eyes on the settings file, from the app's side.
 *
 * The thorough version lives in :core's conformance suite, where it runs
 * without an emulator. This is here so `gradle :app:test` fails too if
 * the format the app writes stops being the format it reads - the one bug
 * in an app that quietly loses somebody's alarms.
 */
class StorageFormatTest {

    @Test
    fun defaultsSurviveARoundTrip() {
        val original = AppState()
        val back = Store.decode(Store.encode(original))
        assertEquals(original.settings, back.settings)
        assertEquals(original.alarms.size, back.alarms.size)
        assertEquals(original.alarms[0].hour, back.alarms[0].hour)
        assertEquals(original.alarms[0].minute, back.alarms[0].minute)
    }

    @Test
    fun anEmptyFileDoesNotLoseTheAlarms() {
        assertTrue(Store.decode("").alarms.isNotEmpty())
        assertTrue(Store.decode(null).alarms.isNotEmpty())
    }

    @Test
    fun encodingIsStable() {
        val state = AppState()
        assertEquals(Store.encode(state), Store.encode(state))
    }
}

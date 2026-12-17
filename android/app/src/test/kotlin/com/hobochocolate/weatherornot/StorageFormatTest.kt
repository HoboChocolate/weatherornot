package com.hobochocolate.weatherornot

import com.hobochocolate.weatherornot.core.AppState
import com.hobochocolate.weatherornot.core.Store
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * A second pair of eyes on the settings file, from the app's side.
 *
 * The thorough version lives in :core's conformance suite, where it runs
 * without an emulator. This is here so `gradle :app:test` fails too if
 * the format the app writes stops being the format it reads - the one
 * bug in an app that quietly loses somebody's alarms.
 *
 * Plain JUnit rather than kotlin.test: under AGP's built-in Kotlin the
 * kotlin-test artifact resolves to its common variant, where Test is a
 * typealias that only the -junit variant supplies, so every annotation
 * came back unresolved.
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

    @Test
    fun aHalfWrittenFileKeepsWhatItCanRead() {
        val partial = Store.decode("""{"theme":"light","volume":10}""")
        assertEquals("light", partial.settings.theme)
        assertEquals(10, partial.settings.volume)
        assertTrue(partial.alarms.isNotEmpty())
    }
}

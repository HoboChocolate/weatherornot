package com.hobochocolate.weatherornot.data

import android.content.Context
import androidx.core.content.edit
import com.hobochocolate.weatherornot.core.AppState
import com.hobochocolate.weatherornot.core.Store

/**
 * Where the settings file lives.
 *
 * The *format* is [Store], down in `:core`, where it is round-tripped by
 * the conformance suite. This is only the part that needs a Context: one
 * SharedPreferences entry holding the whole thing as a string.
 *
 * One string rather than a key per setting on purpose. A half-applied set
 * of individual keys is a state no reader has ever been written for; a
 * single string is either the old one or the new one.
 */
class Storage(context: Context) {

    private val prefs = context.applicationContext
        .getSharedPreferences(FILE, Context.MODE_PRIVATE)

    fun load(): AppState = Store.decode(prefs.getString(KEY, null))

    fun save(state: AppState) {
        prefs.edit { putString(KEY, Store.encode(state)) }
    }

    /** For the "forget everything" button in Settings. */
    fun clear() {
        prefs.edit { remove(KEY) }
    }

    companion object {
        /** Named in backup_rules.xml too; keep the two in step. */
        const val FILE = "weatherornot"
        private const val KEY = "state"
    }
}

package com.hobochocolate.weatherornot.core

/**
 * Writing JSON, to go with [Json] reading it.
 *
 * Same reasoning: `:core` stays a plain Kotlin library so its tests run on
 * any JVM, and the app's saved settings are then something the conformance
 * suite can round-trip rather than something only an emulator can check.
 *
 * Keys come out in the order they were added, so a saved file is stable
 * between runs and a diff of it means something changed.
 */
object JsonText {

    /** Build an object. Nulls are written, so absent and null stay distinct. */
    class Obj {
        private val parts = StringBuilder()

        private fun comma() { if (parts.isNotEmpty()) parts.append(',') }

        fun put(key: String, value: String?): Obj = apply {
            comma(); parts.append(quote(key)).append(':')
                .append(if (value == null) "null" else quote(value))
        }

        fun put(key: String, value: Boolean): Obj = apply {
            comma(); parts.append(quote(key)).append(':').append(value)
        }

        fun put(key: String, value: Int): Obj = apply {
            comma(); parts.append(quote(key)).append(':').append(value)
        }

        fun put(key: String, value: Double): Obj = apply {
            comma(); parts.append(quote(key)).append(':').append(number(value))
        }

        /** A nested object or array, already rendered. */
        fun raw(key: String, rendered: String): Obj = apply {
            comma(); parts.append(quote(key)).append(':').append(rendered)
        }

        fun strings(key: String, values: List<String>): Obj =
            raw(key, values.joinToString(",", "[", "]") { quote(it) })

        fun ints(key: String, values: List<Int>): Obj =
            raw(key, values.joinToString(",", "[", "]"))

        fun objects(key: String, values: List<Obj>): Obj =
            raw(key, values.joinToString(",", "[", "]") { it.render() })

        fun render(): String = "{$parts}"

        override fun toString(): String = render()
    }

    fun obj(): Obj = Obj()

    /**
     * A number, without Kotlin's habit of writing 5.0 as "5.0" in some
     * places and "5" in others, and without ever emitting NaN or Infinity,
     * which are not JSON and would make the file unreadable on next start.
     */
    fun number(value: Double): String = when {
        value.isNaN() || value.isInfinite() -> "0"
        value == Math.floor(value) && Math.abs(value) < 1e15 ->
            value.toLong().toString() + ".0"
        else -> value.toString()
    }

    fun quote(text: String): String {
        val out = StringBuilder(text.length + 2)
        out.append('"')
        for (c in text) {
            when {
                c == '"' -> out.append("\\\"")
                c == '\\' -> out.append("\\\\")
                c == '\n' -> out.append("\\n")
                c == '\r' -> out.append("\\r")
                c == '\t' -> out.append("\\t")
                c == '\b' -> out.append("\\b")
                c == '\u000C' -> out.append("\\f")
                // Control characters are not allowed raw in a JSON string.
                c < ' ' -> out.append(String.format("\\u%04x", c.code))
                else -> out.append(c)
            }
        }
        out.append('"')
        return out.toString()
    }
}

package com.hobochocolate.weatherornot.core

/**
 * A small JSON reader.
 *
 * Android ships `org.json`, but `:core` is a plain Kotlin library on
 * purpose: its tests run on any JVM in a second rather than needing an
 * emulator, and that is what lets the conformance suite hold this code to
 * the Python's answers. Pulling in a JSON dependency just to decode one
 * weather response would cost that.
 *
 * So: enough JSON to read what Open-Meteo sends, and no more. It reads
 * values, it does not write them.
 *
 * Decoded shapes are the obvious ones - [Map]<String, Any?>, [List]<Any?>,
 * [String], [Double], [Boolean], null - with every number a Double, which
 * is what the weather fields are anyway.
 */
object Json {

    class ParseError(message: String) : Exception(message)

    fun parse(text: String): Any? {
        val reader = Reader(text)
        reader.skipSpace()
        val value = reader.readValue()
        reader.skipSpace()
        if (!reader.done) reader.fail("trailing text")
        return value
    }

    /** [parse], but null instead of throwing. For untrusted input. */
    fun parseOrNull(text: String?): Any? =
        if (text.isNullOrBlank()) null
        else try { parse(text) } catch (error: Exception) { null }

    // -- readers for the shapes the weather code wants --------------------

    @Suppress("UNCHECKED_CAST")
    fun asObject(value: Any?): Map<String, Any?> =
        value as? Map<String, Any?> ?: emptyMap()

    fun asList(value: Any?): List<Any?> = value as? List<Any?> ?: emptyList()

    fun asDouble(value: Any?): Double? = when (value) {
        is Double -> value
        is Number -> value.toDouble()
        is String -> value.toDoubleOrNull()
        else -> null
    }

    fun asInt(value: Any?): Int? = asDouble(value)?.let {
        if (it.isNaN() || it.isInfinite()) null else it.toInt()
    }

    fun asString(value: Any?): String? = value as? String

    // -- the parser itself ------------------------------------------------

    private class Reader(private val text: String) {
        private var at = 0

        val done: Boolean get() = at >= text.length

        fun fail(what: String): Nothing =
            throw ParseError("$what at offset $at")

        fun skipSpace() {
            while (at < text.length && text[at].isWhitespace()) at++
        }

        fun readValue(): Any? {
            if (done) fail("ran out of input")
            return when (val c = text[at]) {
                '{' -> readObject()
                '[' -> readArray()
                '"' -> readString()
                't' -> readWord("true", true)
                'f' -> readWord("false", false)
                'n' -> readWord("null", null)
                else ->
                    if (c == '-' || c in '0'..'9') readNumber()
                    else fail("unexpected '$c'")
            }
        }

        private fun readWord(word: String, value: Any?): Any? {
            if (!text.startsWith(word, at)) fail("expected $word")
            at += word.length
            return value
        }

        private fun readObject(): Map<String, Any?> {
            at++                                     // past '{'
            val out = LinkedHashMap<String, Any?>()
            skipSpace()
            if (!done && text[at] == '}') { at++; return out }
            while (true) {
                skipSpace()
                if (done || text[at] != '"') fail("expected a key")
                val key = readString()
                skipSpace()
                if (done || text[at] != ':') fail("expected ':'")
                at++
                skipSpace()
                out[key] = readValue()
                skipSpace()
                if (done) fail("unterminated object")
                when (text[at]) {
                    ',' -> at++
                    '}' -> { at++; return out }
                    else -> fail("expected ',' or '}'")
                }
            }
        }

        private fun readArray(): List<Any?> {
            at++                                     // past '['
            val out = ArrayList<Any?>()
            skipSpace()
            if (!done && text[at] == ']') { at++; return out }
            while (true) {
                skipSpace()
                out.add(readValue())
                skipSpace()
                if (done) fail("unterminated array")
                when (text[at]) {
                    ',' -> at++
                    ']' -> { at++; return out }
                    else -> fail("expected ',' or ']'")
                }
            }
        }

        private fun readString(): String {
            at++                                     // past the opening quote
            val out = StringBuilder()
            while (true) {
                if (done) fail("unterminated string")
                when (val c = text[at]) {
                    '"' -> { at++; return out.toString() }
                    '\\' -> {
                        at++
                        if (done) fail("unterminated escape")
                        when (val escape = text[at]) {
                            '"' -> out.append('"')
                            '\\' -> out.append('\\')
                            '/' -> out.append('/')
                            'b' -> out.append('\b')
                            'f' -> out.append('\u000C')
                            'n' -> out.append('\n')
                            'r' -> out.append('\r')
                            't' -> out.append('\t')
                            'u' -> {
                                if (at + 4 >= text.length) fail("short \\u escape")
                                val hex = text.substring(at + 1, at + 5)
                                val code = hex.toIntOrNull(16)
                                    ?: fail("bad \\u escape '$hex'")
                                out.append(code.toChar())
                                at += 4
                            }
                            else -> fail("bad escape '\\$escape'")
                        }
                        at++
                    }
                    else -> { out.append(c); at++ }
                }
            }
        }

        private fun readNumber(): Double {
            val start = at
            if (!done && text[at] == '-') at++
            while (!done && text[at] in '0'..'9') at++
            if (!done && text[at] == '.') {
                at++
                while (!done && text[at] in '0'..'9') at++
            }
            if (!done && (text[at] == 'e' || text[at] == 'E')) {
                at++
                if (!done && (text[at] == '+' || text[at] == '-')) at++
                while (!done && text[at] in '0'..'9') at++
            }
            val slice = text.substring(start, at)
            return slice.toDoubleOrNull() ?: fail("bad number '$slice'")
        }
    }
}

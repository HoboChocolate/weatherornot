package com.hobochocolate.weatherornot.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.hobochocolate.weatherornot.core.Conditions
import com.hobochocolate.weatherornot.core.Moon
import java.time.Instant
import java.time.LocalDateTime
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin

/**
 * The weather picture under the alarm.
 *
 * Drawn in code, the same way the desktop draws it on a Tk canvas and the
 * browser draws it in SVG - no image files on any of the three, so a new
 * weather code is a few lines rather than an asset pipeline.
 *
 * The moon in the corner is the real phase, from [Moon], which is the
 * Meeus series the other two use.
 */
@Composable
fun WeatherArt(
    conditions: Conditions?,
    now: LocalDateTime,
    metric: Boolean,
    animationStep: Int,
    modifier: Modifier = Modifier,
) {
    val night = now.hour < 7 || now.hour >= 18
    val base = Ink.palette
    // After dark the light theme's daytime-blue sky with a grey disc on
    // it reads as a bug rather than as night.
    val ink = if (night) base.nightSky() else base
    val kind = conditions?.art ?: "unknown"

    Box(
        modifier
            .fillMaxWidth()
            .height(118.dp)
            .padding(bottom = 10.dp)
            .clip(RoundedCornerShape(16.dp))
            .background(base.surface),
    ) {
        Canvas(Modifier.fillMaxSize()) {
            val w = size.width
            val h = size.height

            drawRect(
                brush = Brush.verticalGradient(listOf(ink.skyTop, ink.skyBottom)),
                size = Size(w, h),
            )
            drawRect(
                color = ink.ground,
                topLeft = Offset(0f, h * 0.81f),
                size = Size(w, h * 0.19f),
            )

            val cx = w * 0.19f
            val cy = h * 0.37f
            when (kind) {
                "clear" -> if (night) {
                    drawCircle(ink.moon.copy(alpha = 0.9f), h * 0.15f,
                        Offset(cx, cy))
                } else {
                    drawCircle(ink.sun, h * 0.155f, Offset(cx, cy))
                    repeat(8) { ray ->
                        val angle = ray * PI / 4
                        drawLine(
                            ink.sun,
                            Offset(cx + (cos(angle) * h * 0.21f).toFloat(),
                                   cy + (sin(angle) * h * 0.21f).toFloat()),
                            Offset(cx + (cos(angle) * h * 0.27f).toFloat(),
                                   cy + (sin(angle) * h * 0.27f).toFloat()),
                            strokeWidth = h * 0.026f, cap = StrokeCap.Round,
                        )
                    }
                }
                "partly" -> {
                    drawCircle(if (night) ink.moon else ink.sun, h * 0.13f,
                        Offset(cx - h * 0.05f, cy - h * 0.06f))
                    cloud(Offset(cx + h * 0.1f, cy + h * 0.1f), h * 0.0095f, ink.cloud)
                }
                "thunder" -> {
                    cloud(Offset(cx, cy), h * 0.0105f, ink.cloudDark)
                    val bolt = Path().apply {
                        moveTo(cx + h * 0.02f, h * 0.55f)
                        lineTo(cx - h * 0.06f, h * 0.73f)
                        lineTo(cx + h * 0.01f, h * 0.73f)
                        lineTo(cx - h * 0.05f, h * 0.9f)
                    }
                    drawPath(bolt, ink.sun,
                        style = Stroke(width = h * 0.032f, cap = StrokeCap.Round))
                }
                "unknown" -> cloud(Offset(cx, cy), h * 0.0095f, ink.cloudDark)
                else -> cloud(Offset(cx, cy), h * 0.0105f,
                    if (kind == "fog") ink.cloud else ink.cloudDark)
            }

            // what is falling
            val falling = when (kind) {
                "snow" -> Pair(ink.snow, 14)
                "rain", "drizzle" -> Pair(ink.rain, 11)
                "ice" -> Pair(ink.ice, 12)
                else -> null
            }
            if (falling != null) {
                val (colour, count) = falling
                repeat(count) { i ->
                    val x = w * 0.08f + ((i * 73) % 262) / 330f * w +
                        (i % 3) * w * 0.02f
                    val y = h * 0.52f + ((i * 29 + animationStep * 7) % 36) /
                        118f * h
                    when (kind) {
                        "snow" -> drawCircle(colour.copy(alpha = 0.92f),
                            h * 0.021f, Offset(x, y))
                        "ice" -> {
                            drawCircle(colour, h * 0.017f, Offset(x, y))
                            drawLine(colour, Offset(x, y + h * 0.017f),
                                Offset(x - h * 0.013f, y + h * 0.06f),
                                strokeWidth = h * 0.014f, cap = StrokeCap.Round)
                        }
                        else -> drawLine(colour, Offset(x, y),
                            Offset(x - h * 0.026f, y + h * 0.077f),
                            strokeWidth = h * 0.017f, cap = StrokeCap.Round)
                    }
                }
            }
            if (kind == "fog") {
                repeat(3) { band ->
                    drawLine(
                        ink.cloud.copy(alpha = 0.5f),
                        Offset(w * 0.06f, h * (0.61f + band * 0.085f)),
                        Offset(w * 0.45f, h * (0.61f + band * 0.085f)),
                        strokeWidth = h * 0.026f, cap = StrokeCap.Round,
                    )
                }
            }

            moonBadge(this, ink, now, w, h)
        }

        // The reading, as text rather than drawn glyphs, so it scales with
        // the system font size like everything else.
        Column(
            Modifier.fillMaxSize().padding(end = 12.dp, bottom = 8.dp),
            horizontalAlignment = Alignment.End,
            verticalArrangement = androidx.compose.foundation.layout.Arrangement.Bottom,
        ) {
            Text(
                conditions?.temperatureText(
                    if (metric) "metric" else "imperial") ?: "--",
                style = Type.clock, color = ink.text, textAlign = TextAlign.End,
            )
            Text(
                conditions?.description ?: "No forecast yet",
                style = Type.small, color = ink.textDim, textAlign = TextAlign.End,
            )
        }
    }
}

private fun DrawScope.cloud(centre: Offset, scale: Float, colour: Color) {
    val s = scale * 100f
    drawCircle(colour, s * 0.13f, Offset(centre.x - s * 0.16f, centre.y + s * 0.04f))
    drawCircle(colour, s * 0.17f, Offset(centre.x, centre.y - s * 0.04f))
    drawCircle(colour, s * 0.13f, Offset(centre.x + s * 0.18f, centre.y + s * 0.04f))
    drawRect(
        colour,
        topLeft = Offset(centre.x - s * 0.29f, centre.y + s * 0.04f),
        size = Size(s * 0.58f, s * 0.14f),
    )
}

/**
 * The moon, upper right.
 *
 * The sliver floor is a drawing decision only: below about 7% lit the
 * crescent is thinner than a pixel at this size and the outline ring is
 * all you can see, which reads as a full moon. [Moon] still reports the
 * real figure everywhere else.
 */
private const val MIN_VISIBLE_SLIVER = 0.07

private fun moonBadge(scope: DrawScope, ink: Palette, now: LocalDateTime,
                      w: Float, h: Float) {
    val instant: Instant = now.atZone(java.time.ZoneId.systemDefault()).toInstant()
    val lit = Moon.illumination(instant)
    val waxing = Moon.isWaxing(instant)

    val r = h * 0.11f
    val centre = Offset(w - r - h * 0.09f, r + h * 0.09f)

    scope.drawCircle(ink.cloudDark, r, centre)

    var shown = lit
    if (shown > 0 && shown < MIN_VISIBLE_SLIVER) shown = MIN_VISIBLE_SLIVER
    if (shown > 1 - MIN_VISIBLE_SLIVER && shown < 1) shown = 1 - MIN_VISIBLE_SLIVER

    val points = Moon.outline(centre.x, centre.y, r, shown, waxing)
    if (points != null && points.size >= 3) {
        val path = Path()
        points.forEachIndexed { index, (x, y) ->
            if (index == 0) path.moveTo(x, y) else path.lineTo(x, y)
        }
        path.close()
        scope.drawPath(path, ink.moon)
    }
    scope.drawCircle(ink.divider, r, centre, style = Stroke(width = 1f))
}

/** "First quarter, 47% lit" - for the content description and Settings. */
fun moonText(now: LocalDateTime): String {
    val instant = now.atZone(java.time.ZoneId.systemDefault()).toInstant()
    val percent = (Moon.illumination(instant) * 100).roundToInt()
    return "${Moon.name(instant)}, $percent% lit"
}

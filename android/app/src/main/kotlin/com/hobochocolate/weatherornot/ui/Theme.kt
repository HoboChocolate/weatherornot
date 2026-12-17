package com.hobochocolate.weatherornot.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.ProvidableCompositionLocal
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

/**
 * The palette, ported straight from `desktop/ui/theme.py`.
 *
 * Same numbers, not "roughly the same" - the point of the phone-shaped
 * desktop window was that the phone build would be a translation rather
 * than a fresh design, and a palette that drifts is how that promise gets
 * quietly broken. Both sets were contrast-checked on the desktop side; the
 * light accent is #13689C rather than #1A7FC4 because the lighter blue
 * missed 4.5:1 on white.
 */
data class Palette(
    val bg: Color,
    val surface: Color,
    val surfaceAlt: Color,
    val divider: Color,
    val text: Color,
    val textDim: Color,
    val textFaint: Color,
    val accent: Color,
    val accentDim: Color,
    val accentText: Color,
    val success: Color,
    val warning: Color,
    val danger: Color,
    val navBg: Color,
    val navInactive: Color,
    val switchOff: Color,
    val skyTop: Color,
    val skyBottom: Color,
    val sun: Color,
    val moon: Color,
    val cloud: Color,
    val cloudDark: Color,
    val snow: Color,
    val rain: Color,
    val ice: Color,
    val ground: Color,
    val isDark: Boolean,
)

val DarkPalette = Palette(
    bg = Color(0xFF0E1419),
    surface = Color(0xFF171F26),
    surfaceAlt = Color(0xFF202B34),
    divider = Color(0xFF26323B),
    text = Color(0xFFF2F6F8),
    textDim = Color(0xFF9AA8B2),
    textFaint = Color(0xFF5E6B75),
    accent = Color(0xFF4FB3F0),
    accentDim = Color(0xFF2A6E97),
    accentText = Color(0xFF06131C),
    success = Color(0xFF4ED6A3),
    warning = Color(0xFFF0B64F),
    danger = Color(0xFFF0674F),
    navBg = Color(0xFF121A20),
    navInactive = Color(0xFF5E6B75),
    switchOff = Color(0xFF333F49),
    skyTop = Color(0xFF101F2E),
    skyBottom = Color(0xFF1D3347),
    sun = Color(0xFFFFCC4D),
    moon = Color(0xFFE8EEF2),
    cloud = Color(0xFF4A5C6B),
    cloudDark = Color(0xFF36454F),
    snow = Color(0xFFEAF4FB),
    rain = Color(0xFF6FB6DE),
    ice = Color(0xFF9FE0F0),
    ground = Color(0xFF223240),
    isDark = true,
)

val LightPalette = Palette(
    bg = Color(0xFFF1F5F9),
    surface = Color(0xFFFFFFFF),
    surfaceAlt = Color(0xFFE8EFF5),
    divider = Color(0xFFD9E2EA),
    text = Color(0xFF14212B),
    textDim = Color(0xFF566876),
    textFaint = Color(0xFF8A9AA6),
    accent = Color(0xFF13689C),
    accentDim = Color(0xFF9CCBE8),
    accentText = Color(0xFFFFFFFF),
    success = Color(0xFF0F8F63),
    warning = Color(0xFFB9770B),
    danger = Color(0xFFC33B24),
    navBg = Color(0xFFFFFFFF),
    navInactive = Color(0xFF8A9AA6),
    switchOff = Color(0xFFC8D4DD),
    skyTop = Color(0xFF8FC6EC),
    skyBottom = Color(0xFFCFE6F6),
    sun = Color(0xFFF5A623),
    moon = Color(0xFF7E8FA0),
    cloud = Color(0xFFFFFFFF),
    cloudDark = Color(0xFFD3E0EA),
    snow = Color(0xFFFFFFFF),
    rain = Color(0xFF3D8FC4),
    ice = Color(0xFF5FC3DC),
    ground = Color(0xFFE3EDF4),
    isDark = false,
)

/**
 * After dark the light palette's daytime-blue sky with a grey disc on it
 * reads as a bug rather than as night, so the weather picture borrows the
 * dark set's sky whatever the theme is. Same fix as the browser build.
 */
fun Palette.nightSky(): Palette =
    if (isDark) this else copy(
        skyTop = DarkPalette.skyTop,
        skyBottom = DarkPalette.skyBottom,
        ground = DarkPalette.ground,
        text = DarkPalette.text,
        textDim = DarkPalette.textDim,
        cloud = DarkPalette.cloud,
        cloudDark = DarkPalette.cloudDark,
        moon = DarkPalette.moon,
        divider = DarkPalette.divider,
    )

val LocalPalette: ProvidableCompositionLocal<Palette> =
    staticCompositionLocalOf { DarkPalette }

object Ink {
    val palette: Palette
        @Composable @ReadOnlyComposable get() = LocalPalette.current
}

/** The handful of text styles the five screens actually use. */
object Type {
    val hero = TextStyle(fontSize = 46.sp, fontWeight = FontWeight.Light,
        letterSpacing = (-1.6).sp)
    val clock = TextStyle(fontSize = 30.sp, fontWeight = FontWeight.Light,
        letterSpacing = (-0.9).sp)
    val title = TextStyle(fontSize = 24.sp, fontWeight = FontWeight.Bold,
        letterSpacing = (-0.4).sp)
    val body = TextStyle(fontSize = 15.sp)
    val label = TextStyle(fontSize = 13.sp)
    val small = TextStyle(fontSize = 12.sp)
    val caps = TextStyle(fontSize = 11.sp, fontWeight = FontWeight.Bold,
        letterSpacing = 1.1.sp)
}

@Composable
fun WeatherOrNotTheme(
    theme: String,
    content: @Composable () -> Unit,
) {
    val dark = when (theme) {
        "light" -> false
        "dark" -> true
        else -> isSystemInDarkTheme()
    }
    CompositionLocalProvider(
        LocalPalette provides if (dark) DarkPalette else LightPalette,
        content = content,
    )
}

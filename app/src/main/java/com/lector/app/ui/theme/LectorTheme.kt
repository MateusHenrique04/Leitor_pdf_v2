package com.lector.app.ui.theme

import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import com.lector.app.data.ThemeMode

val LightColorScheme = lightColorScheme(
    primary = Color(0xFF1F6587),
    onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Color(0xFFCBE6F6),
    onPrimaryContainer = Color(0xFF001E2D),
    secondary = Color(0xFF4C616C),
    onSecondary = Color(0xFFFFFFFF),
    secondaryContainer = Color(0xFFCFE5F2),
    onSecondaryContainer = Color(0xFF081E27),
    surface = Color(0xFFF7F9FB),
    onSurface = Color(0xFF191C1E),
    surfaceContainer = Color(0xFFEDF1F5),
    surfaceVariant = Color(0xFFDEE3E8),
    onSurfaceVariant = Color(0xFF40484E),
)

val DarkColorScheme = darkColorScheme(
    primary = Color(0xFF8ECEEE),
    onPrimary = Color(0xFF00344A),
    primaryContainer = Color(0xFF004B6A),
    onPrimaryContainer = Color(0xFFCBE6F6),
    secondary = Color(0xFFB3C9D6),
    onSecondary = Color(0xFF1E333D),
    secondaryContainer = Color(0xFF354A54),
    onSecondaryContainer = Color(0xFFCFE5F2),
    surface = Color(0xFF111416),
    onSurface = Color(0xFFE1E2E5),
    surfaceContainer = Color(0xFF1E2225),
    surfaceVariant = Color(0xFF40484E),
    onSurfaceVariant = Color(0xFFC0C7CD),
)

val SepiaColorScheme = lightColorScheme(
    primary = Color(0xFF8D4E2A),
    onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Color(0xFFF7DCB9),
    onPrimaryContainer = Color(0xFF331600),
    secondary = Color(0xFF725B4E),
    onSecondary = Color(0xFFFFFFFF),
    secondaryContainer = Color(0xFFFBEAD8),
    onSecondaryContainer = Color(0xFF291910),
    surface = Color(0xFFFBF0D9),
    onSurface = Color(0xFF2C1D11),
    surfaceContainer = Color(0xFFF3E4C8),
    surfaceVariant = Color(0xFFE8D7B8),
    onSurfaceVariant = Color(0xFF51443B),
)

val OledColorScheme = darkColorScheme(
    primary = Color(0xFF7CD4FC),
    onPrimary = Color(0xFF003548),
    primaryContainer = Color(0xFF004D68),
    onPrimaryContainer = Color(0xFFC7E7FF),
    secondary = Color(0xFFB1CBD9),
    onSecondary = Color(0xFF1C333F),
    surface = Color(0xFF000000),
    onSurface = Color(0xFFF0F0F0),
    surfaceContainer = Color(0xFF121212),
    surfaceVariant = Color(0xFF242424),
    onSurfaceVariant = Color(0xFFC4C4C4),
)

@Composable
fun LectorTheme(
    themeMode: ThemeMode,
    content: @Composable () -> Unit,
) {
    val context = LocalContext.current
    val systemInDark = isSystemInDarkTheme()

    val colorScheme: ColorScheme = when (themeMode) {
        ThemeMode.SYSTEM -> {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                if (systemInDark) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
            } else {
                if (systemInDark) DarkColorScheme else LightColorScheme
            }
        }
        ThemeMode.LIGHT -> LightColorScheme
        ThemeMode.DARK -> DarkColorScheme
        ThemeMode.SEPIA -> SepiaColorScheme
        ThemeMode.OLED -> OledColorScheme
    }

    MaterialTheme(
        colorScheme = colorScheme,
        content = content,
    )
}

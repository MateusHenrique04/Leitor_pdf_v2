package com.lector.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.lector.app.data.LectorPrefs
import com.lector.app.data.ThemeMode
import com.lector.app.ui.library.LibraryScreen
import com.lector.app.ui.reader.ReaderScreen
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val prefs = LectorPrefs(applicationContext)
        // Lê o tema salvo antes da 1ª tela, para não piscar branco ao abrir no modo escuro.
        val initialTheme = runBlocking { prefs.themeMode.first() }
        setContent {
            val themeMode by prefs.themeMode.collectAsStateWithLifecycle(initialValue = initialTheme)
            val dark = when (themeMode) {
                ThemeMode.SYSTEM -> isSystemInDarkTheme()
                ThemeMode.LIGHT -> false
                ThemeMode.DARK -> true
            }
            val scheme = if (dark) darkColorScheme() else lightColorScheme()
            val view = LocalView.current
            // Barras do sistema (status e navegação) acompanham o tema.
            SideEffect {
                window.statusBarColor = scheme.surface.toArgb()
                window.navigationBarColor = scheme.surface.toArgb()
                val controller = WindowCompat.getInsetsController(window, view)
                controller.isAppearanceLightStatusBars = !dark
                controller.isAppearanceLightNavigationBars = !dark
            }
            MaterialTheme(colorScheme = scheme) {
                // Navegação simples por estado (sem biblioteca de navegação por enquanto).
                var openBookId by rememberSaveable { mutableStateOf<String?>(null) }
                val id = openBookId
                if (id == null) {
                    LibraryScreen(onOpenBook = { openBookId = it.id })
                } else {
                    BackHandler { openBookId = null }
                    ReaderScreen(bookId = id, onBack = { openBookId = null })
                }
            }
        }
    }
}

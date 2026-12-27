package com.lector.app

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.lector.app.data.AddBookResult
import com.lector.app.data.BookRepository
import com.lector.app.data.LectorDatabase
import com.lector.app.data.LectorPrefs
import com.lector.app.data.ThemeMode
import com.lector.app.ui.library.LibraryScreen
import com.lector.app.ui.reader.ReaderScreen
import com.lector.app.ui.theme.LectorTheme
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking

class MainActivity : ComponentActivity() {

    private val pendingUriState = mutableStateOf<Uri?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        handleIntent(intent)

        val prefs = LectorPrefs(applicationContext)
        val repo = BookRepository(applicationContext, LectorDatabase.get(applicationContext).bookDao())
        // Lê o tema salvo antes da 1ª tela, para não piscar branco ao abrir no modo escuro.
        val initialTheme = runBlocking { prefs.themeMode.first() }

        setContent {
            val themeMode by prefs.themeMode.collectAsStateWithLifecycle(initialValue = initialTheme)
            var openBookId by rememberSaveable { mutableStateOf<String?>(null) }
            val pendingUri by pendingUriState

            // Quando o usuário clica num arquivo .epub ou .pdf externo ("Abrir com..."), importa e abre automaticamente
            LaunchedEffect(pendingUri) {
                val uri = pendingUri
                if (uri != null) {
                    when (val result = repo.addFromUri(uri)) {
                        is AddBookResult.Added -> {
                            openBookId = result.book.id
                        }
                        is AddBookResult.AlreadyExists -> {
                            openBookId = result.book.id
                        }
                        is AddBookResult.Failed -> {
                            // Erro ao importar
                        }
                    }
                    pendingUriState.value = null
                }
            }

            LectorTheme(themeMode = themeMode) {
                val scheme = MaterialTheme.colorScheme
                val systemInDark = isSystemInDarkTheme()
                val isLight = when (themeMode) {
                    ThemeMode.SYSTEM -> !systemInDark
                    ThemeMode.LIGHT, ThemeMode.SEPIA -> true
                    ThemeMode.DARK, ThemeMode.OLED -> false
                }
                val view = LocalView.current
                // Barras do sistema (status e navegação) acompanham o tema.
                SideEffect {
                    window.statusBarColor = scheme.surface.toArgb()
                    window.navigationBarColor = scheme.surface.toArgb()
                    val controller = WindowCompat.getInsetsController(window, view)
                    controller.isAppearanceLightStatusBars = isLight
                    controller.isAppearanceLightNavigationBars = isLight
                }

                // Navegação simples por estado (sem biblioteca de navegação por enquanto).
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

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleIntent(intent)
    }

    private fun handleIntent(intent: Intent?) {
        if (intent?.action == Intent.ACTION_VIEW) {
            intent.data?.let { uri ->
                pendingUriState.value = uri
            }
        }
    }
}

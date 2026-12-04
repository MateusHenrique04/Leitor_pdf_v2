package com.lector.app.ui.library

import android.app.Application
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.lector.app.data.AddBookResult
import com.lector.app.data.BookEntity
import com.lector.app.data.BookRepository
import com.lector.app.data.LectorDatabase
import com.lector.app.data.LectorPrefs
import com.lector.app.data.ThemeMode
import com.lector.app.data.audio.AudioDatabase
import com.lector.app.sync.SyncManager
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class LibraryViewModel(app: Application) : AndroidViewModel(app) {
    private val repo = BookRepository(app, LectorDatabase.get(app).bookDao())
    private val prefs = LectorPrefs(app)
    private val sync = SyncManager.get(app)

    val books: StateFlow<List<BookEntity>> =
        repo.observeAll().stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    /** Livros com algum trecho de áudio baixado (selo "Disponível offline"). */
    val offlineBooks: StateFlow<Set<String>> =
        AudioDatabase.get(app).audioDao().observeBookIdsWithAudio()
            .map { it.toSet() }
            .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptySet())

    private val _isAdding = MutableStateFlow(false)
    val isAdding: StateFlow<Boolean> = _isAdding.asStateFlow()

    private val _messages = MutableSharedFlow<String>(extraBufferCapacity = 4)
    val messages: SharedFlow<String> = _messages.asSharedFlow()

    fun onPdfPicked(uri: Uri?) {
        if (uri == null) return
        viewModelScope.launch {
            _isAdding.value = true
            val msg = when (val r = repo.addFromUri(uri)) {
                is AddBookResult.Added -> "Adicionado: ${r.book.title}"
                is AddBookResult.AlreadyExists -> "\"${r.book.title}\" já está na biblioteca."
                is AddBookResult.Failed -> r.reason
            }
            _isAdding.value = false
            _messages.tryEmit(msg)
        }
    }

    val themeMode: StateFlow<ThemeMode> =
        prefs.themeMode.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), ThemeMode.SYSTEM)

    fun setThemeMode(mode: ThemeMode) {
        viewModelScope.launch { prefs.setThemeMode(mode) }
    }

    /** E-mail da conta da sincronização, ou null se não está conectado. */
    val syncAccount: StateFlow<String?> = sync.account

    /** Devolve null se entrou, ou a mensagem de erro. */
    suspend fun syncLogin(email: String, password: String): String? =
        sync.login(email, password).fold(onSuccess = { null }, onFailure = { it.message ?: "Não consegui entrar." })

    fun syncLogout() = sync.logout()

    fun remove(book: BookEntity) {
        viewModelScope.launch { repo.remove(book) }
    }
}

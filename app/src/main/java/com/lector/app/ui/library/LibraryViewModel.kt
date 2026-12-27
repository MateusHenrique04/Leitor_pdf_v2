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
import com.lector.app.data.LibraryLayoutMode
import com.lector.app.data.ThemeMode
import com.lector.app.data.audio.AudioDatabase
import com.lector.app.pdf.BookCoverProvider
import com.lector.app.sync.SyncManager
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

enum class LibraryFilter(val label: String) {
    ALL("Todos"),
    READING("Em Leitura"),
    FINISHED("Concluídos"),
    OFFLINE("Offline")
}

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

    val layoutMode: StateFlow<LibraryLayoutMode> =
        prefs.libraryLayoutMode.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), LibraryLayoutMode.GRID)

    val searchQuery = MutableStateFlow("")
    val selectedFilter = MutableStateFlow(LibraryFilter.ALL)

    /** Estantes de livros cadastradas no banco. */
    val bookshelves: StateFlow<List<String>> =
        repo.observeBookshelves().stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    /** Estante selecionada para filtro (null = todas). */
    val selectedBookshelf = MutableStateFlow<String?>(null)

    val filteredBooks: StateFlow<List<BookEntity>> = combine(
        books,
        searchQuery,
        selectedFilter,
        offlineBooks,
        selectedBookshelf,
    ) { list, query, filter, offSet, shelf ->
        list.filter { book ->
            val matchesQuery = query.isBlank() || book.title.contains(query, ignoreCase = true)
            val matchesFilter = when (filter) {
                LibraryFilter.ALL -> true
                LibraryFilter.READING -> !book.finished && book.lastPage > 0
                LibraryFilter.FINISHED -> book.finished
                LibraryFilter.OFFLINE -> book.id in offSet
            }
            val matchesBookshelf = shelf == null || book.bookshelf.equals(shelf, ignoreCase = true)
            matchesQuery && matchesFilter && matchesBookshelf
        }
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    private val _isAdding = MutableStateFlow(false)
    val isAdding: StateFlow<Boolean> = _isAdding.asStateFlow()

    private val _messages = MutableSharedFlow<String>(extraBufferCapacity = 4)
    val messages: SharedFlow<String> = _messages.asSharedFlow()

    init {
        // Pré-gera capas para todos os livros da biblioteca
        viewModelScope.launch {
            books.collect { bookList ->
                bookList.forEach { book ->
                    BookCoverProvider.ensureCover(getApplication(), book.id, book.uri)
                }
            }
        }
    }

    fun onBookPicked(uri: Uri?) = onPdfPicked(uri)

    fun onPdfPicked(uri: Uri?) {
        if (uri == null) return
        viewModelScope.launch {
            _isAdding.value = true
            val msg = when (val r = repo.addFromUri(uri)) {
                is AddBookResult.Added -> {
                    BookCoverProvider.ensureCover(getApplication(), r.book.id, r.book.uri)
                    "Adicionado: ${r.book.title}"
                }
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

    fun setLayoutMode(mode: LibraryLayoutMode) {
        viewModelScope.launch { prefs.setLibraryLayoutMode(mode) }
    }

    /** E-mail da conta da sincronização, ou null se não está conectado. */
    val syncAccount: StateFlow<String?> = sync.account

    /** Devolve null se entrou, ou a mensagem de erro. */
    suspend fun syncLogin(email: String, password: String): String? =
        sync.login(email, password).fold(onSuccess = { null }, onFailure = { it.message ?: "Não consegui entrar." })

    fun syncLogout() = sync.logout()

    fun selectBookshelf(shelf: String?) {
        selectedBookshelf.value = shelf
    }

    fun setBookBookshelf(bookId: String, bookshelf: String?) {
        viewModelScope.launch {
            val cleanShelf = bookshelf?.trim()?.takeIf { it.isNotEmpty() }
            repo.updateBookshelf(bookId, cleanShelf)
        }
    }

    fun remove(book: BookEntity) {
        viewModelScope.launch {
            BookCoverProvider.deleteCover(getApplication(), book.id)
            repo.remove(book)
        }
    }
}

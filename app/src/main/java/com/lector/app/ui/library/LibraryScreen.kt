package com.lector.app.ui.library

import android.graphics.BitmapFactory
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.Crossfade
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Book
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.FilterList
import androidx.compose.material.icons.filled.GridView
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.OfflinePin
import androidx.compose.material.icons.filled.PictureAsPdf
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.lector.app.R
import com.lector.app.data.BookEntity
import com.lector.app.data.LibraryLayoutMode
import com.lector.app.domain.ReadingProgress
import com.lector.app.pdf.BookCoverProvider
import com.lector.app.ui.theme.ThemeModeMenu
import java.io.File

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LibraryScreen(onOpenBook: (BookEntity) -> Unit, viewModel: LibraryViewModel = viewModel()) {
    val books by viewModel.books.collectAsStateWithLifecycle()
    val filteredBooks by viewModel.filteredBooks.collectAsStateWithLifecycle()
    val offlineBooks by viewModel.offlineBooks.collectAsStateWithLifecycle()
    val layoutMode by viewModel.layoutMode.collectAsStateWithLifecycle()
    val searchQuery by viewModel.searchQuery.collectAsStateWithLifecycle()
    val selectedFilter by viewModel.selectedFilter.collectAsStateWithLifecycle()
    val bookshelves by viewModel.bookshelves.collectAsStateWithLifecycle()
    val selectedBookshelf by viewModel.selectedBookshelf.collectAsStateWithLifecycle()
    val isAdding by viewModel.isAdding.collectAsStateWithLifecycle()
    val themeMode by viewModel.themeMode.collectAsStateWithLifecycle()
    val syncAccount by viewModel.syncAccount.collectAsStateWithLifecycle()

    var showLogin by remember { mutableStateOf(false) }
    val snackbarHostState = remember { SnackbarHostState() }
    var bookToDelete by remember { mutableStateOf<BookEntity?>(null) }
    var bookForBookshelf by remember { mutableStateOf<BookEntity?>(null) }
    var showSearchField by remember { mutableStateOf(false) }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        viewModel.onBookPicked(uri)
    }

    LaunchedEffect(Unit) {
        viewModel.messages.collect { snackbarHostState.showSnackbar(it) }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            imageVector = Icons.Default.Book,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(28.dp),
                        )
                        Spacer(Modifier.width(10.dp))
                        Text(
                            text = stringResource(R.string.app_name),
                            fontWeight = FontWeight.Bold,
                            style = MaterialTheme.typography.titleLarge,
                        )
                    }
                },
                actions = {
                    IconButton(onClick = { showSearchField = !showSearchField }) {
                        Icon(
                            imageVector = if (showSearchField) Icons.Default.Clear else Icons.Default.Search,
                            contentDescription = "Buscar livros",
                        )
                    }
                    IconButton(onClick = {
                        val nextMode = if (layoutMode == LibraryLayoutMode.GRID) LibraryLayoutMode.LIST else LibraryLayoutMode.GRID
                        viewModel.setLayoutMode(nextMode)
                    }) {
                        Icon(
                            imageVector = if (layoutMode == LibraryLayoutMode.GRID) Icons.AutoMirrored.Filled.List else Icons.Default.GridView,
                            contentDescription = "Alternar visualização",
                        )
                    }
                    ThemeModeMenu(
                        current = themeMode,
                        onSelect = viewModel::setThemeMode,
                        syncAccount = syncAccount,
                        onSyncLogin = { showLogin = true },
                        onSyncLogout = viewModel::syncLogout,
                    )
                },
            )
        },
        snackbarHost = { SnackbarHost(snackbarHostState) },
        floatingActionButton = {
            ExtendedFloatingActionButton(
                onClick = { if (!isAdding) picker.launch(SUPPORTED_BOOK_MIME_TYPES) },
                icon = { Icon(Icons.Default.Add, contentDescription = null) },
                text = { Text("Adicionar Livro") },
                containerColor = MaterialTheme.colorScheme.primaryContainer,
                contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
            )
        },
    ) { padding ->
        Column(
            Modifier
                .padding(padding)
                .fillMaxSize(),
        ) {
            if (isAdding) {
                LinearProgressIndicator(Modifier.fillMaxWidth())
            }

            // Campo de Busca Expandível
            if (showSearchField) {
                OutlinedTextField(
                    value = searchQuery,
                    onValueChange = { viewModel.searchQuery.value = it },
                    placeholder = { Text("Buscar por título...") },
                    leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                    trailingIcon = {
                        if (searchQuery.isNotEmpty()) {
                            IconButton(onClick = { viewModel.searchQuery.value = "" }) {
                                Icon(Icons.Default.Clear, contentDescription = "Limpar busca")
                            }
                        }
                    },
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 4.dp),
                    singleLine = true,
                    shape = RoundedCornerShape(24.dp),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedContainerColor = MaterialTheme.colorScheme.surfaceContainer,
                        unfocusedContainerColor = MaterialTheme.colorScheme.surfaceContainer,
                    ),
                )
            }

            // Carrossel de Chips de Filtro
            if (books.isNotEmpty()) {
                LazyRow(
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 6.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    items(LibraryFilter.entries.toTypedArray()) { filter ->
                        FilterChip(
                            selected = selectedFilter == filter,
                            onClick = { viewModel.selectedFilter.value = filter },
                            label = { Text(filter.label) },
                        )
                    }
                }
            }

            // Carrossel de Chips de Estantes (Categorias)
            if (bookshelves.isNotEmpty()) {
                LazyRow(
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 2.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    item {
                        Text(
                            text = "Estante:",
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.padding(end = 2.dp),
                        )
                    }
                    item {
                        FilterChip(
                            selected = selectedBookshelf == null,
                            onClick = { viewModel.selectBookshelf(null) },
                            label = { Text("Todas") },
                        )
                    }
                    items(bookshelves) { shelf ->
                        FilterChip(
                            selected = selectedBookshelf.equals(shelf, ignoreCase = true),
                            onClick = { viewModel.selectBookshelf(shelf) },
                            label = { Text(shelf) },
                        )
                    }
                }
            }

            // Conteúdo Principal (Grade ou Lista / Empty State)
            Box(Modifier.fillMaxSize()) {
                if (books.isEmpty()) {
                    EmptyLibraryState(onAddBook = { picker.launch(SUPPORTED_BOOK_MIME_TYPES) })
                } else if (filteredBooks.isEmpty()) {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        Text(
                            "Nenhum livro encontrado para os filtros selecionados.",
                            style = MaterialTheme.typography.bodyLarge,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            textAlign = TextAlign.Center,
                            modifier = Modifier.padding(32.dp),
                        )
                    }
                } else {
                    Crossfade(targetState = layoutMode, label = "layout_crossfade") { mode ->
                        when (mode) {
                            LibraryLayoutMode.GRID -> {
                                LazyVerticalGrid(
                                    columns = GridCells.Adaptive(minSize = 140.dp),
                                    contentPadding = PaddingValues(16.dp, 8.dp, 16.dp, 96.dp),
                                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                                    verticalArrangement = Arrangement.spacedBy(16.dp),
                                ) {
                                    items(filteredBooks, key = { it.id }) { book ->
                                        BookGridCard(
                                            book = book,
                                            offline = book.id in offlineBooks,
                                            onClick = { onOpenBook(book) },
                                            onSetBookshelf = { bookForBookshelf = book },
                                            onDelete = { bookToDelete = book },
                                        )
                                    }
                                }
                            }
                            LibraryLayoutMode.LIST -> {
                                LazyColumn(
                                    contentPadding = PaddingValues(16.dp, 8.dp, 16.dp, 96.dp),
                                    verticalArrangement = Arrangement.spacedBy(10.dp),
                                ) {
                                    items(filteredBooks, key = { it.id }) { book ->
                                        BookListCard(
                                            book = book,
                                            offline = book.id in offlineBooks,
                                            onClick = { onOpenBook(book) },
                                            onSetBookshelf = { bookForBookshelf = book },
                                            onDelete = { bookToDelete = book },
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    if (showLogin) {
        SyncLoginDialog(onDismiss = { showLogin = false }, onLogin = viewModel::syncLogin)
    }

    bookToDelete?.let { book ->
        AlertDialog(
            onDismissRequest = { bookToDelete = null },
            title = { Text("Remover da biblioteca?") },
            text = { Text("\"${book.title}\" sai da biblioteca. O arquivo original não é apagado do aparelho.") },
            confirmButton = {
                TextButton(onClick = { viewModel.remove(book); bookToDelete = null }) {
                    Text("Remover", color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = { TextButton(onClick = { bookToDelete = null }) { Text("Cancelar") } },
        )
    }

    bookForBookshelf?.let { book ->
        BookshelfDialog(
            currentBookshelf = book.bookshelf,
            existingBookshelves = bookshelves,
            onDismiss = { bookForBookshelf = null },
            onSave = { shelf ->
                viewModel.setBookBookshelf(book.id, shelf)
                bookForBookshelf = null
            },
        )
    }
}

/** Diálogo para atribuir ou alterar a estante/categoria do livro. */
@Composable
private fun BookshelfDialog(
    currentBookshelf: String?,
    existingBookshelves: List<String>,
    onDismiss: () -> Unit,
    onSave: (String?) -> Unit,
) {
    var textValue by remember { mutableStateOf(currentBookshelf ?: "") }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Definir Estante") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(
                    "Organize seu livro atribuindo uma estante (ex: Romance, Ficção, Estudo):",
                    style = MaterialTheme.typography.bodyMedium,
                )
                OutlinedTextField(
                    value = textValue,
                    onValueChange = { textValue = it },
                    label = { Text("Nome da Estante") },
                    placeholder = { Text("ex: Romance") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                )
                if (existingBookshelves.isNotEmpty()) {
                    Text("Estantes existentes:", style = MaterialTheme.typography.labelMedium)
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        items(existingBookshelves) { shelf ->
                            FilterChip(
                                selected = textValue.equals(shelf, ignoreCase = true),
                                onClick = { textValue = shelf },
                                label = { Text(shelf) },
                            )
                        }
                    }
                }
            }
        },
        confirmButton = {
            Button(onClick = { onSave(textValue); onDismiss() }) {
                Text("Salvar")
            }
        },
        dismissButton = {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (!currentBookshelf.isNullOrBlank()) {
                    TextButton(onClick = { onSave(null); onDismiss() }) {
                        Text("Remover da Estante", color = MaterialTheme.colorScheme.error)
                    }
                }
                TextButton(onClick = onDismiss) {
                    Text("Cancelar")
                }
            }
        },
    )
}

/** Card em estilo Grade (Grid Item) com capa de PDF 3:4 e gradiente de progresso. */
@Composable
private fun BookGridCard(
    book: BookEntity,
    offline: Boolean,
    onClick: () -> Unit,
    onSetBookshelf: () -> Unit,
    onDelete: () -> Unit,
) {
    val context = LocalContext.current
    val coverFile = remember(book.id) { BookCoverProvider.getCoverFile(context, book.id) }
    var menuOpen by remember { mutableStateOf(false) }
    val percent = if (book.totalPages > 0) ((book.lastPage.toFloat() / book.totalPages) * 100).toInt().coerceIn(0, 100) else 0

    Card(
        onClick = onClick,
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainer),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column {
            Box(
                Modifier
                    .fillMaxWidth()
                    .aspectRatio(0.72f)
                    .background(MaterialTheme.colorScheme.surfaceVariant),
            ) {
                BookCoverImage(coverFile = coverFile, title = book.title)

                // Gradiente escuro no topo e base da capa
                Box(
                    Modifier
                        .fillMaxSize()
                        .background(
                            Brush.verticalGradient(
                                colors = listOf(
                                    Color.Black.copy(alpha = 0.4f),
                                    Color.Transparent,
                                    Color.Black.copy(alpha = 0.7f),
                                ),
                            ),
                        ),
                )

                // Badge de Porcentagem / Status no topo
                Surface(
                    color = if (book.finished) MaterialTheme.colorScheme.primaryContainer else Color.Black.copy(alpha = 0.65f),
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier
                        .padding(8.dp)
                        .align(Alignment.TopStart),
                ) {
                    Text(
                        text = if (book.finished) "Concluído" else "$percent%",
                        style = MaterialTheme.typography.labelSmall,
                        color = if (book.finished) MaterialTheme.colorScheme.onPrimaryContainer else Color.White,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                    )
                }

                // Menu 3 Pontos no topo direito
                Box(Modifier.align(Alignment.TopEnd)) {
                    IconButton(onClick = { menuOpen = true }) {
                        Icon(
                            imageVector = Icons.Default.MoreVert,
                            contentDescription = "Opções",
                            tint = Color.White,
                        )
                    }
                    DropdownMenu(expanded = menuOpen, onDismissRequest = { menuOpen = false }) {
                        DropdownMenuItem(
                            text = { Text("Abrir livro") },
                            onClick = { menuOpen = false; onClick() },
                        )
                        DropdownMenuItem(
                            text = { Text(if (book.bookshelf.isNullOrBlank()) "Definir estante" else "Alterar estante") },
                            onClick = { menuOpen = false; onSetBookshelf() },
                        )
                        DropdownMenuItem(
                            text = { Text("Remover da biblioteca", color = MaterialTheme.colorScheme.error) },
                            onClick = { menuOpen = false; onDelete() },
                        )
                    }
                }

                // Badge de Disponível Offline
                if (offline) {
                    Icon(
                        imageVector = Icons.Default.OfflinePin,
                        contentDescription = "Offline",
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier
                            .padding(8.dp)
                            .align(Alignment.BottomEnd)
                            .size(22.dp),
                    )
                }
            }

            // Título e Progresso abaixo da Capa
            Column(Modifier.padding(12.dp)) {
                Text(
                    text = book.title,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                if (!book.bookshelf.isNullOrBlank()) {
                    Spacer(Modifier.height(4.dp))
                    Surface(
                        color = MaterialTheme.colorScheme.secondaryContainer,
                        shape = RoundedCornerShape(6.dp),
                    ) {
                        Text(
                            text = book.bookshelf,
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSecondaryContainer,
                            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
                Spacer(Modifier.height(6.dp))
                LinearProgressIndicator(
                    progress = { if (book.totalPages > 0) book.lastPage / book.totalPages.toFloat() else 0f },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(4.dp)
                        .clip(RoundedCornerShape(2.dp)),
                )
            }
        }
    }
}

/** Card em estilo Lista (List Item) com thumbnail de capa e progresso horizontal. */
@Composable
private fun BookListCard(
    book: BookEntity,
    offline: Boolean,
    onClick: () -> Unit,
    onSetBookshelf: () -> Unit,
    onDelete: () -> Unit,
) {
    val context = LocalContext.current
    val coverFile = remember(book.id) { BookCoverProvider.getCoverFile(context, book.id) }
    var menuOpen by remember { mutableStateOf(false) }

    Card(
        onClick = onClick,
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainer),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            Modifier.padding(10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            // Thumbnail da Capa (60x80dp)
            Box(
                Modifier
                    .size(width = 60.dp, height = 80.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(MaterialTheme.colorScheme.surfaceVariant),
            ) {
                BookCoverImage(coverFile = coverFile, title = book.title)
            }

            Spacer(Modifier.width(14.dp))

            // Informações do Livro
            Column(Modifier.weight(1f)) {
                Text(
                    text = book.title,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                if (!book.bookshelf.isNullOrBlank()) {
                    Spacer(Modifier.height(2.dp))
                    Surface(
                        color = MaterialTheme.colorScheme.secondaryContainer,
                        shape = RoundedCornerShape(6.dp),
                    ) {
                        Text(
                            text = book.bookshelf,
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSecondaryContainer,
                            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
                Spacer(Modifier.height(4.dp))
                Text(
                    text = ReadingProgress.label(book.lastPage, book.totalPages, book.finished),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(6.dp))
                LinearProgressIndicator(
                    progress = { if (book.totalPages > 0) book.lastPage / book.totalPages.toFloat() else 0f },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(4.dp)
                        .clip(RoundedCornerShape(2.dp)),
                )
                if (offline) {
                    Spacer(Modifier.height(4.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            imageVector = Icons.Default.OfflinePin,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(14.dp),
                        )
                        Spacer(Modifier.width(4.dp))
                        Text(
                            text = "Disponível offline",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.primary,
                        )
                    }
                }
            }

            // Menu de Opções (3 pontinhos)
            Box {
                IconButton(onClick = { menuOpen = true }) {
                    Icon(Icons.Default.MoreVert, contentDescription = "Mais opções")
                }
                DropdownMenu(expanded = menuOpen, onDismissRequest = { menuOpen = false }) {
                    DropdownMenuItem(
                        text = { Text("Abrir livro") },
                        onClick = { menuOpen = false; onClick() },
                    )
                    DropdownMenuItem(
                        text = { Text(if (book.bookshelf.isNullOrBlank()) "Definir estante" else "Alterar estante") },
                        onClick = { menuOpen = false; onSetBookshelf() },
                    )
                    DropdownMenuItem(
                        text = { Text("Remover da biblioteca", color = MaterialTheme.colorScheme.error) },
                        onClick = { menuOpen = false; onDelete() },
                    )
                }
            }
        }
    }
}

/** Componente de Imagem de Capa do PDF (lê o arquivo bitmap gerado ou usa placeholder visual). */
@Composable
private fun BookCoverImage(coverFile: File, title: String) {
    val bitmap = remember(coverFile.lastModified()) {
        if (coverFile.exists() && coverFile.length() > 0) {
            runCatching { BitmapFactory.decodeFile(coverFile.absolutePath) }.getOrNull()
        } else null
    }

    if (bitmap != null) {
        Image(
            bitmap = bitmap.asImageBitmap(),
            contentDescription = title,
            contentScale = ContentScale.Crop,
            modifier = Modifier.fillMaxSize(),
        )
    } else {
        // Placeholder estiloso com ícone e inicial do título
        Box(
            Modifier
                .fillMaxSize()
                .background(MaterialTheme.colorScheme.primaryContainer),
            contentAlignment = Alignment.Center,
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Icon(
                    imageVector = Icons.Default.PictureAsPdf,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onPrimaryContainer,
                    modifier = Modifier.size(32.dp),
                )
                Spacer(Modifier.height(4.dp))
                Text(
                    text = title.take(2).uppercase(),
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                )
            }
        }
    }
}

private val SUPPORTED_BOOK_MIME_TYPES = arrayOf(
    "application/pdf",
    "application/epub+zip",
    "application/x-mobipocket-ebook",
    "application/vnd.amazon.mobi8-ebook",
    "text/plain",
    "application/x-fictionbook+xml",
    "application/x-cbz",
    "application/x-cbr",
    "*/*",
)

/** Layout de Biblioteca Vazia (Hero Empty State). */
@Composable
private fun EmptyLibraryState(onAddBook: () -> Unit) {
    Box(
        Modifier.fillMaxSize(),
        contentAlignment = Alignment.Center,
    ) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
            modifier = Modifier.padding(32.dp),
        ) {
            Surface(
                color = MaterialTheme.colorScheme.primaryContainer,
                shape = RoundedCornerShape(32.dp),
                modifier = Modifier.size(96.dp),
            ) {
                Box(contentAlignment = Alignment.Center) {
                    Icon(
                        imageVector = Icons.Default.Book,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onPrimaryContainer,
                        modifier = Modifier.size(48.dp),
                    )
                }
            }
            Spacer(Modifier.height(24.dp))
            Text(
                text = "Sua biblioteca está vazia",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
            )
            Spacer(Modifier.height(8.dp))
            Text(
                text = "Adicione seus livros (PDF, EPUB, MOBI, TXT, etc.) para ler e ouvir com narração síncrona.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(24.dp))
            Button(
                onClick = onAddBook,
                shape = RoundedCornerShape(20.dp),
                contentPadding = PaddingValues(horizontal = 24.dp, vertical = 12.dp),
            ) {
                Icon(Icons.Default.Add, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Text("Adicionar 1º Livro", fontSize = 16.sp)
            }
        }
    }
}

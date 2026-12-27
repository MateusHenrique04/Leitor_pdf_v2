package com.lector.app.data

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import com.lector.app.domain.BookTitle
import com.lector.app.sync.SyncManager
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.withContext
import java.io.File
import java.util.UUID

sealed interface AddBookResult {
    data class Added(val book: BookEntity) : AddBookResult
    data class AlreadyExists(val book: BookEntity) : AddBookResult
    data class Failed(val reason: String) : AddBookResult
}

class BookRepository(
    private val context: Context,
    private val dao: BookDao,
    private val clock: () -> Long = System::currentTimeMillis,
) {
    fun observeAll(): Flow<List<BookEntity>> = dao.observeAll()

    fun observeBookshelves(): Flow<List<String>> = dao.observeBookshelves()

    suspend fun updateBookshelf(id: String, bookshelf: String?) = dao.updateBookshelf(id, bookshelf)

    suspend fun addFromUri(uri: Uri): AddBookResult = withContext(Dispatchers.IO) {
        val resolver = context.contentResolver
        try {
            // 1) Permissão persistente: tenta adquirir se a fonte permitir (alguns apps de terceiros enviam URIs temporários via ACTION_VIEW).
            try {
                resolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            } catch (_: SecurityException) {
                // Permissão temporária mantida para esta sessão de leitura
            }

            val existing = dao.getByUri(uri.toString())
            if (existing != null) return@withContext AddBookResult.AlreadyExists(existing)

            // 2) Valida o arquivo do livro e obtém a contagem de páginas (para PDF e EPUB via PdfPageRenderer).
            var pages: Int? = null
            try {
                pages = com.lector.app.pdf.PdfPageRenderer.open(context, uri).use { it.pageCount }
            } catch (_: Exception) {
                // Para outros formatos, valida a leitura do fluxo de dados
                val isAccessible = resolver.openInputStream(uri)?.use { stream ->
                    stream.read() != -1
                } ?: false
                if (isAccessible) {
                    pages = 1
                }
            }

            if (pages == null || pages <= 0) {
                releaseQuietly(uri)
                return@withContext AddBookResult.Failed("Não consegui ler as páginas deste livro.")
            }

            // 3) Título a partir do nome do arquivo.
            val displayName = resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
                ?.use { c -> if (c.moveToFirst()) c.getString(0) else null }

            val now = clock()
            val book = BookEntity(
                id = UUID.randomUUID().toString(),
                uri = uri.toString(),
                title = BookTitle.fromFileName(displayName),
                totalPages = pages,
                addedAt = now,
                lastOpenedAt = now,
            )
            dao.insert(book)
            AddBookResult.Added(book)
        } catch (e: CancellationException) {
            throw e
        } catch (e: SecurityException) {
            releaseQuietly(uri)
            AddBookResult.Failed("Sem permissão para abrir este arquivo (livro protegido por senha?).")
        } catch (e: Exception) {
            releaseQuietly(uri)
            AddBookResult.Failed("Não consegui abrir este arquivo como livro.")
        }
    }

    suspend fun remove(book: BookEntity) = withContext(Dispatchers.IO) {
        dao.deleteById(book.id)
        runCatching { BookIndexStore(File(context.filesDir, "index")).delete(book.id) }
        runCatching { com.lector.app.download.DownloadManager(context).deleteBook(book.id) }
        releaseQuietly(Uri.parse(book.uri)) // libera a cota de permissões persistentes
    }

    suspend fun getBook(id: String): BookEntity? = dao.getById(id)

    suspend fun touch(id: String) = dao.touch(id, clock())

    /** Chave do livro para a sincronização (SHA-256 do PDF). Calcula na 1ª vez e guarda no banco. */
    suspend fun ensureBookKey(book: BookEntity): String = withContext(Dispatchers.IO) {
        book.bookKey ?: BookKey.compute(context, Uri.parse(book.uri)).also { dao.setBookKey(book.id, it) }
    }

    suspend fun savePosition(bookId: String, page: Int, chunkIndex: Int) {
        dao.updatePosition(bookId, page, chunkIndex, clock())
        // Sincronização: só envia quando a página muda (o próprio gerenciador decide, em segundo plano).
        SyncManager.get(context).onPositionSaved(bookId, page)
    }

    private fun releaseQuietly(uri: Uri) {
        try {
            context.contentResolver.releasePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
        } catch (_: Exception) {
        }
    }
}

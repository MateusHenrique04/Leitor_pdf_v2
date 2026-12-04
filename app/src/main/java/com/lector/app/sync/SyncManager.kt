package com.lector.app.sync

import android.content.Context
import android.util.Log
import com.lector.app.data.BookEntity
import com.lector.app.data.BookRepository
import com.lector.app.data.LectorDatabase
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.IOException
import java.util.concurrent.ConcurrentHashMap

/**
 * Sincronização do progresso de leitura com o Firebase. Um só objeto para o app inteiro.
 *
 * Regras:
 *  - o envio acontece no [BookRepository.savePosition], só quando a PÁGINA muda, depois de uma pequena espera
 *    (agrupa viradas rápidas) e sempre em segundo plano;
 *  - ao abrir um livro, a tela de leitura chama [hold] e consulta a nuvem ([fetchRemoteIfNewer]). Enquanto isso
 *    nada é enviado para esse livro, senão a posição local antiga apagaria a do outro aparelho. Depois, chama
 *    [release].
 */
class SyncManager private constructor(context: Context) {
    private val appContext = context.applicationContext
    private val store = SyncStore(appContext)
    private val api = FirebaseRest()
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val authMutex = Mutex()
    @Volatile private var session: AuthSession? = null

    private val repo by lazy { BookRepository(appContext, LectorDatabase.get(appContext).bookDao()) }

    private val holds: MutableSet<String> = ConcurrentHashMap.newKeySet()
    private val pending = ConcurrentHashMap<String, Job>()
    private val lastSentPage = ConcurrentHashMap<String, Int>()

    private val _account = MutableStateFlow(if (store.refreshToken != null) store.email else null)

    /** E-mail da conta conectada, ou null se não há ninguém conectado. */
    val account: StateFlow<String?> = _account.asStateFlow()

    val isLoggedIn: Boolean get() = store.refreshToken != null

    suspend fun login(email: String, password: String): Result<Unit> = withContext(Dispatchers.IO) {
        try {
            val s = api.signIn(email.trim(), password)
            session = s
            store.saveSession(email.trim(), s.refreshToken)
            _account.value = email.trim()
            Result.success(Unit)
        } catch (e: CancellationException) {
            throw e
        } catch (e: SyncException) {
            Result.failure(e)
        } catch (e: IOException) {
            Result.failure(SyncException("Sem conexão com a internet."))
        } catch (e: Exception) {
            Log.w(TAG, "Login falhou", e)
            Result.failure(SyncException("Não consegui entrar. Tente de novo."))
        }
    }

    fun logout() {
        session = null
        store.clearSession()
        _account.value = null
        pending.values.forEach { it.cancel() }
        pending.clear()
        holds.clear()
        lastSentPage.clear()
    }

    private suspend fun validSession(): AuthSession = authMutex.withLock {
        val current = session
        if (current != null && System.currentTimeMillis() < current.expiresAtMs - 60_000) return current
        val refreshToken = store.refreshToken ?: throw SyncException("Você não está conectado.", authFailed = true)
        try {
            val fresh = withContext(Dispatchers.IO) { api.refresh(refreshToken) }
            session = fresh
            store.updateRefreshToken(fresh.refreshToken)
            fresh
        } catch (e: SyncException) {
            if (e.authFailed) logout()
            throw e
        }
    }

    // ---- envio ----

    /** Chamado pelo [BookRepository.savePosition] a cada posição salva (leitura manual e narração). */
    fun onPositionSaved(bookId: String, page: Int) {
        if (!isLoggedIn || bookId in holds) return
        pending.remove(bookId)?.cancel()
        if (lastSentPage[bookId] == page) return
        pending[bookId] = scope.launch {
            delay(DEBOUNCE_MS)
            pushNow(bookId, page)
        }
    }

    /** Segura os envios deste livro até a consulta à nuvem terminar. */
    fun hold(bookId: String) {
        holds.add(bookId)
        pending.remove(bookId)?.cancel()
    }

    /** Libera os envios. Com [publish], envia já a página que está salva neste aparelho. */
    fun release(bookId: String, publish: Boolean) {
        holds.remove(bookId)
        if (!publish || !isLoggedIn) return
        pending.remove(bookId)?.cancel()
        pending[bookId] = scope.launch {
            val book = repo.getBook(bookId) ?: return@launch
            pushNow(bookId, book.lastPage)
        }
    }

    private suspend fun pushNow(bookId: String, page: Int) {
        try {
            val book = repo.getBook(bookId) ?: return
            val key = repo.ensureBookKey(book)
            val s = validSession()
            api.putProgress(s, key, page, book.finished, store.deviceId)
            lastSentPage[bookId] = page
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            Log.w(TAG, "Não consegui enviar o progresso: ${e.message}")
        }
    }

    // ---- consulta ----

    /**
     * Posição de outro aparelho, se for mais recente que a daqui e numa página diferente; senão null.
     * Lança exceção se não conseguir consultar (sem internet, sessão inválida...).
     */
    suspend fun fetchRemoteIfNewer(book: BookEntity): RemoteProgress? = withContext(Dispatchers.IO) {
        val key = repo.ensureBookKey(book)
        val s = validSession()
        val remote = api.getProgress(s, key) ?: return@withContext null
        when {
            remote.deviceId == store.deviceId -> null
            remote.lastPage < 0 || remote.lastPage == book.lastPage -> null
            remote.updatedAt <= book.positionUpdatedAt -> null
            else -> remote
        }
    }

    companion object {
        private const val TAG = "SyncManager"
        private const val DEBOUNCE_MS = 2_000L

        @Volatile private var instance: SyncManager? = null

        fun get(context: Context): SyncManager =
            instance ?: synchronized(this) {
                instance ?: SyncManager(context).also { instance = it }
            }
    }
}

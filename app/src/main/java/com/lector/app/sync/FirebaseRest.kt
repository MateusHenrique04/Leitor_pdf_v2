package com.lector.app.sync

import okhttp3.FormBody
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONException
import org.json.JSONObject
import java.util.concurrent.TimeUnit

object FirebaseConfig {
    const val API_KEY = "AIzaSyCh4bQwxR8wyENpotW0npK_FlJHYtLZNvI"
    const val DB_URL = "https://lectorsync-41aae-default-rtdb.firebaseio.com"
}

/** Erro de sincronização com mensagem pronta para mostrar ao usuário. */
class SyncException(message: String, val authFailed: Boolean = false) : Exception(message)

data class AuthSession(val uid: String, val idToken: String, val refreshToken: String, val expiresAtMs: Long)

/** Registro de um livro na nuvem. [lastPage] começa em zero, igual ao desktop. */
data class RemoteProgress(val lastPage: Int, val finished: Boolean, val updatedAt: Long, val deviceId: String)

/**
 * Cliente REST do Firebase (Authentication + Realtime Database), sem SDK.
 * Todas as chamadas BLOQUEIAM: use fora da thread principal.
 */
class FirebaseRest(
    private val http: OkHttpClient = OkHttpClient.Builder().callTimeout(20, TimeUnit.SECONDS).build(),
) {
    private val jsonType = "application/json; charset=utf-8".toMediaType()

    fun signIn(email: String, password: String): AuthSession {
        val body = JSONObject()
            .put("email", email)
            .put("password", password)
            .put("returnSecureToken", true)
            .toString()
            .toRequestBody(jsonType)
        val request = Request.Builder()
            .url("https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=${FirebaseConfig.API_KEY}")
            .post(body)
            .build()
        http.newCall(request).execute().use { r ->
            val text = r.body?.string().orEmpty()
            if (!r.isSuccessful) throw authError(text)
            val o = parse(text)
            return AuthSession(
                uid = o.getString("localId"),
                idToken = o.getString("idToken"),
                refreshToken = o.getString("refreshToken"),
                expiresAtMs = System.currentTimeMillis() + o.getString("expiresIn").toLong() * 1000,
            )
        }
    }

    fun refresh(refreshToken: String): AuthSession {
        val body = FormBody.Builder()
            .add("grant_type", "refresh_token")
            .add("refresh_token", refreshToken)
            .build()
        val request = Request.Builder()
            .url("https://securetoken.googleapis.com/v1/token?key=${FirebaseConfig.API_KEY}")
            .post(body)
            .build()
        http.newCall(request).execute().use { r ->
            val text = r.body?.string().orEmpty()
            if (!r.isSuccessful) {
                throw SyncException("Sessão expirada. Entre de novo na sincronização.", authFailed = r.code == 400 || r.code == 401)
            }
            val o = parse(text)
            return AuthSession(
                uid = o.getString("user_id"),
                idToken = o.getString("id_token"),
                refreshToken = o.getString("refresh_token"),
                expiresAtMs = System.currentTimeMillis() + o.getString("expires_in").toLong() * 1000,
            )
        }
    }

    /** Devolve null se o livro ainda não existe na nuvem. */
    fun getProgress(session: AuthSession, bookKey: String): RemoteProgress? {
        val request = Request.Builder().url(bookUrl(session, bookKey)).get().build()
        http.newCall(request).execute().use { r ->
            val text = r.body?.string().orEmpty()
            if (!r.isSuccessful) throw dbError(r.code)
            if (text.isBlank() || text == "null") return null
            val o = parse(text)
            return RemoteProgress(
                lastPage = o.optInt("lastPage", -1),
                finished = o.optBoolean("finished", false),
                updatedAt = o.optLong("updatedAt", 0L),
                deviceId = o.optString("deviceId", ""),
            )
        }
    }

    /** Grava a posição. O carimbo de hora é do servidor (as regras do banco exigem). */
    fun putProgress(session: AuthSession, bookKey: String, page: Int, finished: Boolean, deviceId: String) {
        val body = JSONObject()
            .put("lastPage", page)
            .put("finished", finished)
            .put("updatedAt", JSONObject().put(".sv", "timestamp"))
            .put("deviceId", deviceId)
            .toString()
            .toRequestBody(jsonType)
        val request = Request.Builder().url(bookUrl(session, bookKey)).put(body).build()
        http.newCall(request).execute().use { r ->
            if (!r.isSuccessful) throw dbError(r.code)
        }
    }

    private fun bookUrl(session: AuthSession, bookKey: String): HttpUrl =
        "${FirebaseConfig.DB_URL}/users/${session.uid}/books/$bookKey.json".toHttpUrl()
            .newBuilder()
            .addQueryParameter("auth", session.idToken)
            .build()

    private fun parse(text: String): JSONObject =
        try {
            JSONObject(text)
        } catch (e: JSONException) {
            throw SyncException("Resposta inesperada do servidor.")
        }

    private fun dbError(code: Int) = SyncException("O Firebase recusou o pedido (código $code).")

    private fun authError(text: String): SyncException {
        val code = try {
            JSONObject(text).getJSONObject("error").getString("message")
        } catch (e: JSONException) {
            ""
        }
        val message = when {
            code.startsWith("INVALID_LOGIN_CREDENTIALS") ||
                code.startsWith("INVALID_PASSWORD") ||
                code.startsWith("EMAIL_NOT_FOUND") -> "E-mail ou senha incorretos."
            code.startsWith("INVALID_EMAIL") -> "E-mail inválido."
            code.startsWith("TOO_MANY_ATTEMPTS") -> "Muitas tentativas. Espere um pouco e tente de novo."
            code.startsWith("USER_DISABLED") -> "Esta conta foi desativada."
            else -> "Não consegui entrar (${code.ifEmpty { "erro desconhecido" }})."
        }
        return SyncException(message, authFailed = true)
    }
}

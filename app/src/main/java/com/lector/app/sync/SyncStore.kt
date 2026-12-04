package com.lector.app.sync

import android.content.Context
import java.util.UUID

/**
 * Guarda no aparelho (armazenamento privado do app) quem está conectado e o identificador deste aparelho.
 * Só o token de renovação fica salvo; a senha nunca é guardada.
 */
class SyncStore(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("lector_sync", Context.MODE_PRIVATE)

    /** Identificador aleatório deste aparelho (não é o do hardware). Criado na primeira leitura. */
    val deviceId: String
        get() {
            val saved = prefs.getString(KEY_DEVICE, null)
            if (saved != null) return saved
            val created = "android-" + UUID.randomUUID().toString().take(8)
            prefs.edit().putString(KEY_DEVICE, created).apply()
            return created
        }

    val refreshToken: String? get() = prefs.getString(KEY_REFRESH, null)
    val email: String? get() = prefs.getString(KEY_EMAIL, null)

    fun saveSession(email: String, refreshToken: String) {
        prefs.edit().putString(KEY_EMAIL, email).putString(KEY_REFRESH, refreshToken).apply()
    }

    fun updateRefreshToken(refreshToken: String) {
        prefs.edit().putString(KEY_REFRESH, refreshToken).apply()
    }

    fun clearSession() {
        prefs.edit().remove(KEY_EMAIL).remove(KEY_REFRESH).apply()
    }

    private companion object {
        const val KEY_DEVICE = "device_id"
        const val KEY_REFRESH = "refresh_token"
        const val KEY_EMAIL = "email"
    }
}

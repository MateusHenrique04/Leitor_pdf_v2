package com.lector.app.data

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.lector.app.domain.Voices
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.lectorDataStore: DataStore<Preferences> by preferencesDataStore(name = "lector_prefs")

/** Tema do app: segue o sistema ou fica fixo em claro, escuro, sépia ou OLED. */
enum class ThemeMode {
    SYSTEM, LIGHT, DARK, SEPIA, OLED;

    companion object {
        fun fromKey(key: String?): ThemeMode = values().firstOrNull { it.name == key } ?: SYSTEM
    }
}

/** Modo de visualização da biblioteca: Grade de capas ou Lista detalhada. */
enum class LibraryLayoutMode {
    GRID, LIST;

    companion object {
        fun fromKey(key: String?): LibraryLayoutMode = values().firstOrNull { it.name == key } ?: GRID
    }
}

/** Modo de grifo da narração: trecho inteiro + palavra, ou somente a palavra atual com destaque intenso. */
enum class HighlightMode {
    CHUNK_AND_WORD, WORD_ONLY;

    companion object {
        fun fromKey(key: String?): HighlightMode = values().firstOrNull { it.name == key } ?: CHUNK_AND_WORD
    }
}

/** Cores de grifo disponíveis: Âmbar, Azul, Verde, Vermelho. */
enum class HighlightColor(val label: String) {
    AMBER("Âmbar"),
    BLUE("Azul"),
    GREEN("Verde"),
    RED("Vermelho");

    companion object {
        fun fromKey(key: String?): HighlightColor = values().firstOrNull { it.name == key } ?: AMBER
    }
}

/** Preferências do app: voz e velocidade da narração, restrições do download e tema. */
class LectorPrefs(context: Context) {
    private val store = context.applicationContext.lectorDataStore

    /** Voz da narração e dos downloads; se a guardada não existe mais na lista, volta à padrão. */
    val voice: Flow<String> = store.data.map { p ->
        p[VOICE]?.takeIf { Voices.byId(it) != null } ?: Voices.DEFAULT_ID
    }

    val speed: Flow<Float> = store.data.map { p -> (p[SPEED] ?: 1f).coerceIn(0.5f, 2.5f) }

    val wifiOnly: Flow<Boolean> = store.data.map { p -> p[WIFI_ONLY] ?: true }

    val chargingOnly: Flow<Boolean> = store.data.map { p -> p[CHARGING_ONLY] ?: false }

    val themeMode: Flow<ThemeMode> = store.data.map { p -> ThemeMode.fromKey(p[THEME_MODE]) }

    val libraryLayoutMode: Flow<LibraryLayoutMode> = store.data.map { p -> LibraryLayoutMode.fromKey(p[LIBRARY_LAYOUT_MODE]) }

    val highlightMode: Flow<HighlightMode> = store.data.map { p -> HighlightMode.fromKey(p[HIGHLIGHT_MODE]) }

    val highlightColor: Flow<HighlightColor> = store.data.map { p -> HighlightColor.fromKey(p[HIGHLIGHT_COLOR]) }

    suspend fun setVoice(id: String) { store.edit { it[VOICE] = id } }
    suspend fun setSpeed(v: Float) { store.edit { it[SPEED] = v } }
    suspend fun setWifiOnly(v: Boolean) { store.edit { it[WIFI_ONLY] = v } }
    suspend fun setChargingOnly(v: Boolean) { store.edit { it[CHARGING_ONLY] = v } }
    suspend fun setThemeMode(m: ThemeMode) { store.edit { it[THEME_MODE] = m.name } }
    suspend fun setLibraryLayoutMode(m: LibraryLayoutMode) { store.edit { it[LIBRARY_LAYOUT_MODE] = m.name } }
    suspend fun setHighlightMode(m: HighlightMode) { store.edit { it[HIGHLIGHT_MODE] = m.name } }
    suspend fun setHighlightColor(c: HighlightColor) { store.edit { it[HIGHLIGHT_COLOR] = c.name } }

    private companion object {
        val VOICE = stringPreferencesKey("voice")
        val SPEED = floatPreferencesKey("speed")
        val WIFI_ONLY = booleanPreferencesKey("download_wifi_only")
        val CHARGING_ONLY = booleanPreferencesKey("download_charging_only")
        val THEME_MODE = stringPreferencesKey("theme_mode")
        val LIBRARY_LAYOUT_MODE = stringPreferencesKey("library_layout_mode")
        val HIGHLIGHT_MODE = stringPreferencesKey("highlight_mode")
        val HIGHLIGHT_COLOR = stringPreferencesKey("highlight_color")
    }
}

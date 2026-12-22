package com.lector.app.domain

import com.google.mlkit.common.model.DownloadConditions
import com.google.mlkit.nl.translate.TranslateLanguage
import com.google.mlkit.nl.translate.Translation
import com.google.mlkit.nl.translate.TranslatorOptions
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.tasks.await
import kotlinx.coroutines.withContext

sealed interface TranslationUiState {
    data object Idle : TranslationUiState
    data class Loading(val message: String = "Traduzindo...") : TranslationUiState
    data class Success(
        val originalText: String,
        val translatedText: String,
        val sourceLang: String = TranslateLanguage.ENGLISH,
        val targetLang: String = TranslateLanguage.PORTUGUESE
    ) : TranslationUiState
    data class Error(val message: String) : TranslationUiState
}

object MlKitTranslator {

    suspend fun translate(
        text: String,
        sourceLanguage: String = TranslateLanguage.ENGLISH,
        targetLanguage: String = TranslateLanguage.PORTUGUESE,
        onProgress: (String) -> Unit = {}
    ): Result<String> = withContext(Dispatchers.IO) {
        runCatching {
            val options = TranslatorOptions.Builder()
                .setSourceLanguage(sourceLanguage)
                .setTargetLanguage(targetLanguage)
                .build()

            val translator = Translation.getClient(options)
            try {
                onProgress("Baixando pacote de tradução se necessário...")
                val conditions = DownloadConditions.Builder().build()
                translator.downloadModelIfNeeded(conditions).await()

                onProgress("Traduzindo...")
                val result = translator.translate(text).await()
                if (result.isBlank()) {
                    throw IllegalStateException("A tradução retornou um texto vazio.")
                }
                result
            } finally {
                translator.close()
            }
        }
    }
}

package com.lector.app.domain

import org.junit.Assert.assertEquals
import org.junit.Test

class MlKitTranslatorTest {

    @Test
    fun testTranslationStateData() {
        val successState = TranslationUiState.Success(
            originalText = "hello",
            translatedText = "olá"
        )
        assertEquals("hello", successState.originalText)
        assertEquals("olá", successState.translatedText)
    }

    @Test
    fun testSupportedLanguages() {
        val languages = com.lector.app.ui.reader.SUPPORTED_LANGUAGES
        assertEquals(6, languages.size)
        assertEquals("Inglês", languages[0].name)
        assertEquals("Português", languages[1].name)
    }
}

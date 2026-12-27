package com.lector.app.domain

/** Vozes oferecidas no app (as que você usa no desktop). [id] é o nome curto aceito pelo EdgeTtsClient. */
data class VoiceOption(
    val id: String,
    val label: String,
    val language: String,
    val sampleText: String = "Olá! Esta é uma demonstração da narração por voz no aplicativo Lector.",
)

object Voices {
    const val DEFAULT_ID = "pt-BR-AntonioNeural"

    val ALL = listOf(
        VoiceOption(DEFAULT_ID, "Antonio (português do Brasil)", "pt-BR", "Olá! Esta é uma demonstração da narração por voz no Lector."),
        VoiceOption("en-US-GuyNeural", "Guy (inglês dos EUA)", "en-US", "Hello! This is a voice narration sample in Lector."),
        VoiceOption("es-ES-AlvaroNeural", "Alvaro (espanhol da Espanha)", "es-ES", "¡Hola! Esta es una muestra de narración de voz en Lector."),
        VoiceOption("de-DE-KillianNeural", "Killian (alemão da Alemanha)", "de-DE", "Hallo! Dies ist eine Sprachbeispiel für Lector."),
        VoiceOption("de-DE-KatjaNeural", "Katja (alemão da Alemanha)", "de-DE", "Hallo! Dies ist eine Sprachbeispiel für Lector."),
    )

    fun byId(id: String): VoiceOption? = ALL.firstOrNull { it.id == id }
}

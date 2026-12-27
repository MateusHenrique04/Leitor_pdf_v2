package com.lector.app.domain

/** Um item do sumário/índice de capítulos do livro. [pageIndex] é base 0. */
data class TocItem(
    val title: String,
    val pageIndex: Int,
    val level: Int = 0,
)

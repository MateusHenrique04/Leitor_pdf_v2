package com.lector.app.ui.reader

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculateCentroid
import androidx.compose.foundation.gestures.calculateCentroidSize
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.geometry.isSpecified
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import com.lector.app.domain.Highlight
import com.lector.app.domain.PageLayout
import kotlin.math.abs
import kotlin.math.roundToInt

private val LINE_COLOR = Color(0xFFFFF9C4) // amarelo bem claro: linhas do trecho
private val WORD_COLOR = Color(0xFFFFB74D) // laranja: palavra falada

// Tema escuro: a página é pintada num cinza escuro e o texto fica claro. Os grifos viram camadas
// translúcidas (Multiply escureceria ainda mais um fundo que já é escuro).
private val DARK_PAPER = Color(0xFF121212)
private val LINE_COLOR_DARK = Color(0x40FFF176)
private val WORD_COLOR_DARK = Color(0x99FFB74D)

/**
 * Inverte a imagem da página: branco vira 0x12 (fundo) e preto vira 0xE0 (letra), em vez de preto e branco
 * puros, que cansam a vista. Figuras e fotos do PDF também são invertidas.
 */
private val DARK_PAGE_FILTER = ColorFilter.colorMatrix(
    ColorMatrix(
        floatArrayOf(
            -0.8078f, 0f, 0f, 0f, 224f,
            0f, -0.8078f, 0f, 0f, 224f,
            0f, 0f, -0.8078f, 0f, 224f,
            0f, 0f, 0f, 1f, 0f,
        ),
    ),
)

/**
 * Desenha a página (papel branco na hora, imagem nítida quando chega) com pinça, arrasto,
 * toque duplo e deslize horizontal para virar de página. Na Fase 7 os grifos serão
 * desenhados aqui, com a mesma escala/deslocamento.
 */
@Composable
fun PageCanvas(
    page: Int,
    state: PageViewState,
    rendered: RenderedPage?,
    highlight: Highlight?,
    onSwipePage: (direction: Int) -> Unit,
    modifier: Modifier = Modifier,
    onTap: () -> Unit = {},
    onLongPress: ((Offset) -> Unit)? = null,
) {
    val swipeCallback by rememberUpdatedState(onSwipePage)
    val tapCallback by rememberUpdatedState(onTap)
    val longPressCallback by rememberUpdatedState(onLongPress)
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f

    Canvas(
        modifier = modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.surfaceVariant)
            .onSizeChanged { state.onViewportChanged(it) }
            .pointerInput(Unit) {
                detectTapGestures(
                    onTap = { tapCallback() },
                    onDoubleTap = { p -> state.markUserInteraction(); if (state.zoom > 1.05f) state.resetView() else state.zoomTo(2.5f, p) },
                    onLongPress = { p -> longPressCallback?.invoke(p) },
                )
            }
            .pointerInput(Unit) {
                val slop = viewConfiguration.touchSlop
                val swipeThreshold = 80.dp.toPx()
                awaitEachGesture {
                    awaitFirstDown(requireUnconsumed = false)
                    var pastSlop = false
                    var accZoom = 1f
                    var accPan = Offset.Zero
                    var totalPan = Offset.Zero
                    var multiTouch = false
                    do {
                        val event = awaitPointerEvent()
                        if (event.changes.any { it.isConsumed }) break
                        if (event.changes.size > 1) multiTouch = true
                        val zoomChange = event.calculateZoom()
                        val pan = event.calculatePan()
                        totalPan += pan
                        if (!pastSlop) {
                            accZoom *= zoomChange
                            accPan += pan
                            val zoomMotion = abs(1f - accZoom) * event.calculateCentroidSize(useCurrent = false)
                            if (zoomMotion > slop || accPan.getDistance() > slop) pastSlop = true
                        }
                        if (pastSlop) {
                            state.markUserInteraction()
                            val centroid = event.calculateCentroid(useCurrent = true)
                            if (zoomChange != 1f && centroid.isSpecified) state.zoomBy(zoomChange, centroid)
                            if (pan != Offset.Zero) state.panBy(pan)
                            event.changes.forEach { if (it.positionChanged()) it.consume() }
                        }
                    } while (event.changes.any { it.pressed })

                    // Deslize horizontal só vira a página quando não há como arrastar na horizontal.
                    val cannotPanSideways = state.contentWidthPx() <= state.viewport.width + 1f
                    if (!multiTouch && cannotPanSideways &&
                        abs(totalPan.x) > swipeThreshold && abs(totalPan.x) > 2f * abs(totalPan.y)
                    ) {
                        swipeCallback(if (totalPan.x < 0) +1 else -1)
                    }
                }
            },
    ) {
        val s = state.scale
        if (s <= 0f) return@Canvas
        val m = PageLayout.MARGIN_PT * s
        val left = state.offset.x + m
        val top = state.offset.y + m
        val pw = state.pageSize.width * s
        val ph = state.pageSize.height * s

        drawRect(if (dark) DARK_PAPER else Color.White, topLeft = Offset(left, top), size = Size(pw, ph))
        rendered?.takeIf { it.page == page }?.let { r ->
            drawImage(
                image = r.image,
                srcOffset = IntOffset.Zero,
                srcSize = IntSize(r.image.width, r.image.height),
                dstOffset = IntOffset(left.roundToInt(), top.roundToInt()),
                dstSize = IntSize(pw.roundToInt(), ph.roundToInt()),
                colorFilter = if (dark) DARK_PAGE_FILTER else null,
                filterQuality = FilterQuality.High,
            )
        }
        // Grifo da narração (Fase 7): mesma escala e deslocamento da página. Multiply: o texto continua escuro.
        highlight?.takeIf { it.page == page }?.let { h ->
            val lineColor = if (dark) LINE_COLOR_DARK else LINE_COLOR
            val wordColor = if (dark) WORD_COLOR_DARK else WORD_COLOR
            val blend = if (dark) BlendMode.SrcOver else BlendMode.Multiply
            for (l in h.lines) drawRect(lineColor, Offset(left + l.x0 * s, top + l.y0 * s), Size((l.x1 - l.x0) * s, (l.y1 - l.y0) * s), blendMode = blend)
            h.word?.let { w ->
                val pad = 1.5f * s
                drawRect(wordColor, Offset(left + w.x0 * s - pad, top + w.y0 * s - pad), Size((w.x1 - w.x0) * s + 2 * pad, (w.y1 - w.y0) * s + 2 * pad), blendMode = blend)
            }
        }
    }
}

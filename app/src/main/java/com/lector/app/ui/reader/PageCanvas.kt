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
import androidx.compose.ui.geometry.CornerRadius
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
import com.lector.app.data.HighlightColor
import com.lector.app.data.HighlightMode
import com.lector.app.domain.Highlight
import com.lector.app.domain.PageLayout
import kotlin.math.abs
import kotlin.math.roundToInt

private val DARK_PAPER = Color(0xFF121212)

private fun resolveHighlightColors(
    color: HighlightColor,
    dark: Boolean,
    mode: HighlightMode,
): Pair<Color, Color> {
    val (line, word, wordIntense) = when (color) {
        HighlightColor.AMBER -> if (dark) {
            Triple(Color(0x35FFF176), Color(0x55FFB74D), Color(0x66FFB74D))
        } else {
            Triple(Color(0x44FFF59D), Color(0x77FFA726), Color(0x77FFA726))
        }
        HighlightColor.BLUE -> if (dark) {
            Triple(Color(0x3590CAF9), Color(0x5564B5F6), Color(0x6664B5F6))
        } else {
            Triple(Color(0x44E3F2FD), Color(0x6642A5F5), Color(0x6642A5F5))
        }
        HighlightColor.GREEN -> if (dark) {
            Triple(Color(0x35A5D6A7), Color(0x5581C784), Color(0x6681C784))
        } else {
            Triple(Color(0x44E8F5E9), Color(0x6666BB6A), Color(0x6666BB6A))
        }
        HighlightColor.RED -> if (dark) {
            Triple(Color(0x35EF9A9A), Color(0x55E57373), Color(0x66E57373))
        } else {
            Triple(Color(0x44FFEBEE), Color(0x66EF5350), Color(0x66EF5350))
        }
    }
    val activeWord = if (mode == HighlightMode.WORD_ONLY) wordIntense else word
    return Pair(line, activeWord)
}

/**
 * Inverte a imagem da página: branco vira 0x12 (fundo) e preto vira 0xE0 (letra).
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

@Composable
fun PageCanvas(
    page: Int,
    state: PageViewState,
    rendered: RenderedPage?,
    highlight: Highlight?,
    onSwipePage: (direction: Int) -> Unit,
    modifier: Modifier = Modifier,
    highlightMode: HighlightMode = HighlightMode.CHUNK_AND_WORD,
    highlightColor: HighlightColor = HighlightColor.AMBER,
    onTap: () -> Unit = {},
    onLongPress: ((Offset) -> Unit)? = null,
) {
    val swipeCallback by rememberUpdatedState(onSwipePage)
    val tapCallback by rememberUpdatedState(onTap)
    val longPressCallback by rememberUpdatedState(onLongPress)
    val surface = MaterialTheme.colorScheme.surface
    val dark = surface.luminance() < 0.5f
    val paperColor = if (dark) {
        if (surface == Color.Black) Color.Black else DARK_PAPER
    } else {
        surface
    }

    Canvas(
        modifier = modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.surfaceContainer)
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

        // Desenha a página (fundo do papel suave ou escuro se invertido)
        drawRect(paperColor, topLeft = Offset(left, top), size = Size(pw, ph))
        rendered?.takeIf { it.page == page }?.let { r ->
            drawImage(
                image = r.image,
                srcOffset = IntOffset.Zero,
                srcSize = IntSize(r.image.width, r.image.height),
                dstOffset = IntOffset(left.roundToInt(), top.roundToInt()),
                dstSize = IntSize(pw.roundToInt(), ph.roundToInt()),
                colorFilter = if (dark) DARK_PAGE_FILTER else null,
                blendMode = if (dark) BlendMode.SrcOver else BlendMode.Multiply,
                filterQuality = FilterQuality.High,
            )
        }

        // Grifo da narração com cantos arredondados suaves
        highlight?.takeIf { it.page == page }?.let { h ->
            val (lineColor, wordColor) = resolveHighlightColors(highlightColor, dark, highlightMode)
            val blend = if (dark) BlendMode.SrcOver else BlendMode.Multiply
            val radius = CornerRadius(3.dp.toPx(), 3.dp.toPx())

            if (highlightMode == HighlightMode.CHUNK_AND_WORD) {
                for (l in h.lines) {
                    drawRoundRect(
                        color = lineColor,
                        topLeft = Offset(left + l.x0 * s, top + l.y0 * s),
                        size = Size((l.x1 - l.x0) * s, (l.y1 - l.y0) * s),
                        cornerRadius = radius,
                        blendMode = blend,
                    )
                }
            }
            h.word?.let { w ->
                val pad = (if (highlightMode == HighlightMode.WORD_ONLY) 3f else 2f) * s
                drawRoundRect(
                    color = wordColor,
                    topLeft = Offset(left + w.x0 * s - pad, top + w.y0 * s - pad),
                    size = Size((w.x1 - w.x0) * s + 2 * pad, (w.y1 - w.y0) * s + 2 * pad),
                    cornerRadius = radius,
                    blendMode = blend,
                )
            }
        }
    }
}

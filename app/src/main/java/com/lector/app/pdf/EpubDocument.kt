package com.lector.app.pdf

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.net.Uri
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import com.lector.app.domain.PageSize
import com.lector.app.domain.ParagraphGrouper
import com.lector.app.domain.RawPage
import com.lector.app.domain.TextLine
import com.lector.app.domain.WordBox
import kotlin.math.roundToInt

class EpubDocument private constructor(val data: EpubBookData) {

    val pageCount: Int get() = data.pages.size.coerceAtLeast(1)

    fun pageSize(index: Int): PageSize = PageSize(PAGE_WIDTH, PAGE_HEIGHT)

    fun render(index: Int, pixelsPerPoint: Float): Bitmap {
        val w = (PAGE_WIDTH * pixelsPerPoint).roundToInt().coerceAtLeast(1)
        val h = (PAGE_HEIGHT * pixelsPerPoint).roundToInt().coerceAtLeast(1)
        val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        bmp.eraseColor(Color.WHITE)

        val canvas = Canvas(bmp)
        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.BLACK
            textSize = 18f * pixelsPerPoint
        }

        val margin = 32f * pixelsPerPoint
        val contentWidth = (w - 2 * margin).roundToInt().coerceAtLeast(1)

        val page = data.pages.getOrNull(index) ?: return bmp
        val layout = StaticLayout.Builder.obtain(page.text, 0, page.text.length, paint, contentWidth)
            .setAlignment(Layout.Alignment.ALIGN_NORMAL)
            .setLineSpacing(0f, 1.2f)
            .build()

        canvas.save()
        canvas.translate(margin, margin)
        layout.draw(canvas)
        canvas.restore()

        return bmp
    }

    fun extractPage(index: Int): ExtractedPage {
        val t0 = System.nanoTime()
        val page = data.pages.getOrNull(index)
        val text = page?.text ?: ""
        val paragraphs = page?.paragraphs ?: emptyList()

        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.BLACK
            textSize = 18f
        }

        val margin = 32f
        val contentWidth = (PAGE_WIDTH - 2 * margin).roundToInt().coerceAtLeast(1)
        val layout = StaticLayout.Builder.obtain(text, 0, text.length, paint, contentWidth)
            .setAlignment(Layout.Alignment.ALIGN_NORMAL)
            .setLineSpacing(0f, 1.2f)
            .build()

        val words = ArrayList<WordBox>()
        val lines = ArrayList<TextLine>()

        val lineCount = layout.lineCount
        val tokenRegex = Regex("""\S+""")

        for (lineIdx in 0 until lineCount) {
            val lineStart = layout.getLineStart(lineIdx)
            val lineEnd = layout.getLineEnd(lineIdx)
            val lineText = text.substring(lineStart, lineEnd).trim()
            if (lineText.isEmpty()) continue

            val lineTop = layout.getLineTop(lineIdx).toFloat() + margin
            val lineBottom = layout.getLineBottom(lineIdx).toFloat() + margin

            var lineLeft = Float.MAX_VALUE
            var lineRight = 0f

            for (match in tokenRegex.findAll(lineText)) {
                val wordStr = match.value
                val wordStartInLine = lineStart + match.range.first
                val wordEndInLine = lineStart + match.range.last + 1

                val wordLeft = layout.getPrimaryHorizontal(wordStartInLine) + margin
                val wordRight = layout.getPrimaryHorizontal(wordEndInLine) + margin

                val box = WordBox(wordStr, wordLeft, lineTop, wordRight, lineBottom)
                words.add(box)

                if (wordLeft < lineLeft) lineLeft = wordLeft
                if (wordRight > lineRight) lineRight = wordRight
            }

            if (lineLeft < lineRight) {
                lines.add(TextLine(lineText, lineLeft, lineTop, lineRight, lineBottom))
            }
        }

        val raw = RawPage(ParagraphGrouper.group(lines).ifEmpty { listOf(paragraphs.ifEmpty { listOf(text) }) })
        val ms = (System.nanoTime() - t0) / 1_000_000
        return ExtractedPage(index, words, lines, raw, PageSize(PAGE_WIDTH, PAGE_HEIGHT), 0, ms)
    }

    companion object {
        const val PAGE_WIDTH = 600f
        const val PAGE_HEIGHT = 800f

        fun open(context: Context, uri: Uri): EpubDocument {
            val data = EpubParser.parse(context, uri)
            return EpubDocument(data)
        }
    }
}

package com.lector.app.pdf

import android.content.Context
import android.graphics.Bitmap
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream

object BookCoverProvider {
    fun getCoverFile(context: Context, bookId: String): File {
        val dir = File(context.cacheDir, "covers").apply { mkdirs() }
        return File(dir, "$bookId.png")
    }

    suspend fun ensureCover(context: Context, bookId: String, uriString: String): File? = withContext(Dispatchers.IO) {
        val file = getCoverFile(context, bookId)
        if (file.exists() && file.length() > 0) return@withContext file

        runCatching {
            val uri = Uri.parse(uriString)
            PdfPageRenderer.open(context, uri).use { renderer ->
                if (renderer.pageCount <= 0) return@use null
                val size = renderer.pageSize(0)
                // Escala para gerar thumbnail com ~240px de largura
                val scale = 240f / size.width.coerceAtLeast(1f)
                val bitmap = renderer.render(0, scale)
                FileOutputStream(file).use { out ->
                    bitmap.compress(Bitmap.CompressFormat.PNG, 90, out)
                }
                bitmap.recycle()
                file
            }
        }.getOrNull()
    }

    fun deleteCover(context: Context, bookId: String) {
        runCatching { getCoverFile(context, bookId).delete() }
    }
}

package com.lector.app.pdf

import android.content.Context
import android.net.Uri
import com.lector.app.domain.Glyph
import com.lector.app.domain.PageSize
import com.lector.app.domain.RawPage
import com.lector.app.domain.TextLine
import com.lector.app.domain.WordBox
import java.io.InputStream
import java.util.zip.ZipInputStream

data class EpubBookData(
    val title: String?,
    val paragraphs: List<String>,
    val pages: List<EpubPageData>,
)

data class EpubPageData(
    val index: Int,
    val paragraphs: List<String>,
    val text: String,
)

object EpubParser {

    fun parse(context: Context, uri: Uri): EpubBookData {
        val stream = context.contentResolver.openInputStream(uri)
            ?: error("Não foi possível abrir o arquivo EPUB")
        return stream.use { parseFromStream(it) }
    }

    private fun parseFromStream(stream: InputStream): EpubBookData {
        val bytesMap = HashMap<String, ByteArray>()
        ZipInputStream(stream).use { zip ->
            var entry = zip.nextEntry
            while (entry != null) {
                if (!entry.isDirectory) {
                    bytesMap[entry.name] = zip.readBytes()
                }
                zip.closeEntry()
                entry = zip.nextEntry
            }
        }

        // 1) Encontra container.xml
        val containerBytes = bytesMap["META-INF/container.xml"]
            ?: bytesMap.entries.firstOrNull { it.key.equals("META-INF/container.xml", ignoreCase = true) }?.value
            ?: error("Arquivo container.xml não encontrado no EPUB.")

        val containerXml = String(containerBytes, Charsets.UTF_8)
        val opfPathMatch = Regex("""full-path="([^"]+)"""").find(containerXml)
        val opfPath = opfPathMatch?.groupValues?.get(1) ?: "content.opf"

        val opfBytes = bytesMap[opfPath]
            ?: bytesMap.entries.firstOrNull { it.key.equals(opfPath, ignoreCase = true) }?.value
            ?: error("Arquivo OPF não encontrado: $opfPath")

        val opfXml = String(opfBytes, Charsets.UTF_8)
        val baseDir = if (opfPath.contains("/")) opfPath.substringBeforeLast("/") + "/" else ""

        // 2) Extrai título do livro
        val titleMatch = Regex("""<dc:title[^>]*>(.*?)</dc:title>""", RegexOption.DOT_MATCHES_ALL).find(opfXml)
        val title = titleMatch?.groupValues?.get(1)?.let { stripTags(it).trim() }

        // 3) Extrai itens do manifesto (id -> href)
        val manifestItems = HashMap<String, String>()
        val itemRegex = Regex("""<item\s+[^>]*id="([^"]+)"[^>]*href="([^"]+)"[^>]*>""")
        for (m in itemRegex.findAll(opfXml)) {
            manifestItems[m.groupValues[1]] = m.groupValues[2]
        }
        val itemRegex2 = Regex("""<item\s+[^>]*href="([^"]+)"[^>]*id="([^"]+)"[^>]*>""")
        for (m in itemRegex2.findAll(opfXml)) {
            manifestItems[m.groupValues[2]] = m.groupValues[1]
        }

        // 4) Extrai a ordem de leitura do spine
        val spineItemRefs = ArrayList<String>()
        val spineMatch = Regex("""<spine[^>]*>(.*?)</spine>""", RegexOption.DOT_MATCHES_ALL).find(opfXml)
        if (spineMatch != null) {
            val itemrefRegex = Regex("""<itemref\s+[^>]*idref="([^"]+)"[^>]*>""")
            for (m in itemrefRegex.findAll(spineMatch.groupValues[1])) {
                spineItemRefs.add(m.groupValues[1])
            }
        }

        // 5) Lê os capítulos HTML na ordem definida pelo spine
        val paragraphs = ArrayList<String>()
        for (idref in spineItemRefs) {
            val href = manifestItems[idref] ?: continue
            val fullHref = (baseDir + href).replace("//", "/")
            val htmlBytes = bytesMap[fullHref]
                ?: bytesMap[href]
                ?: bytesMap.entries.firstOrNull { it.key.equals(fullHref, ignoreCase = true) || it.key.endsWith(href) }?.value
                ?: continue

            val htmlText = String(htmlBytes, Charsets.UTF_8)
            paragraphs.addAll(stripHtmlToParagraphs(htmlText))
        }

        val pages = paginateParagraphs(paragraphs)
        return EpubBookData(title, paragraphs, pages)
    }

    private fun stripHtmlToParagraphs(html: String): List<String> {
        val noScript = html.replace(Regex("""(?s)<(script|style)[^>]*>.*?</\1>"""), "")
        val blockFormatted = noScript.replace(Regex("""(?i)</?(p|div|h[1-6]|li|br|tr|blockquote)[^>]*>"""), "\n")
        val stripped = stripTags(blockFormatted)
        val unescaped = unescapeHtml(stripped)
        return unescaped.split("\n")
            .map { it.replace(Regex("""\s+"""), " ").trim() }
            .filter { it.isNotBlank() }
    }

    private fun stripTags(text: String): String {
        return text.replace(Regex("""<[^>]+>"""), " ")
    }

    private fun unescapeHtml(text: String): String {
        return text
            .replace("&nbsp;", " ")
            .replace("&amp;", "&")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
            .replace("&quot;", "\"")
            .replace("&apos;", "'")
            .replace("&#39;", "'")
    }

    private fun paginateParagraphs(paragraphs: List<String>): List<EpubPageData> {
        val pages = ArrayList<EpubPageData>()
        val currentParas = ArrayList<String>()
        var currentLength = 0
        val targetPageLength = 1400

        for (p in paragraphs) {
            if (currentLength > 0 && currentLength + p.length > targetPageLength) {
                pages.add(EpubPageData(pages.size, ArrayList(currentParas), currentParas.joinToString("\n\n")))
                currentParas.clear()
                currentLength = 0
            }
            currentParas.add(p)
            currentLength += p.length
        }
        if (currentParas.isNotEmpty() || pages.isEmpty()) {
            pages.add(EpubPageData(pages.size, ArrayList(currentParas), currentParas.joinToString("\n\n")))
        }
        return pages
    }
}

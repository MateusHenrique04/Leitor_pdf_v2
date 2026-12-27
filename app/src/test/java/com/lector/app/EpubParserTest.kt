package com.lector.app

import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class EpubParserTest {

    @Test
    fun testParseEpubFile() {
        val file = File("C:/Users/mateus2/Downloads/hume1748.epub")
        if (!file.exists()) return

        file.inputStream().use { stream ->
            val bytesMap = HashMap<String, ByteArray>()
            java.util.zip.ZipInputStream(stream).use { zip ->
                var entry = zip.nextEntry
                while (entry != null) {
                    if (!entry.isDirectory) {
                        bytesMap[entry.name] = zip.readBytes()
                    }
                    zip.closeEntry()
                    entry = zip.nextEntry
                }
            }
            assertTrue(bytesMap.containsKey("META-INF/container.xml") || bytesMap.keys.any { it.equals("META-INF/container.xml", ignoreCase = true) })
        }
    }
}

package com.lector.app

import org.junit.Test
import java.io.File
import java.util.zip.ZipFile

class EpubTest {
    @Test
    fun inspectEpub() {
        val file = File("C:/Users/mateus2/Downloads/hume1748.epub")
        if (!file.exists()) {
            println("File does not exist")
            return
        }
        val zip = ZipFile(file)
        val containerEntry = zip.getEntry("META-INF/container.xml")
        val containerXml = zip.getInputStream(containerEntry).bufferedReader().readText()
        println("Container XML:\n$containerXml")

        // Find opf path
        val opfPathMatch = Regex("""full-path="([^"]+)"""").find(containerXml)
        val opfPath = opfPathMatch?.groupValues?.get(1) ?: "content.opf"
        println("OPF path: $opfPath")

        val opfEntry = zip.getEntry(opfPath)
        val opfXml = zip.getInputStream(opfEntry).bufferedReader().readText()
        println("OPF XML snippet (first 500 chars):\n${opfXml.take(500)}")
    }
}

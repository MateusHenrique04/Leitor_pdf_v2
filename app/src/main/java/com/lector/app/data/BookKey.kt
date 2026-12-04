package com.lector.app.data

import android.content.Context
import android.net.Uri
import java.io.IOException
import java.security.MessageDigest

/**
 * Chave do livro na sincronização: SHA-256 do conteúdo do PDF, em hexadecimal minúsculo.
 * É a mesma conta do desktop, então o mesmo arquivo gera a mesma chave nos dois aparelhos.
 * Bloqueia na leitura do arquivo: chame fora da thread principal.
 */
object BookKey {
    fun compute(context: Context, uri: Uri): String {
        val digest = MessageDigest.getInstance("SHA-256")
        val input = context.contentResolver.openInputStream(uri)
            ?: throw IOException("Não consegui ler o arquivo para calcular a chave.")
        input.use { stream ->
            val buffer = ByteArray(256 * 1024)
            while (true) {
                val n = stream.read(buffer)
                if (n < 0) break
                digest.update(buffer, 0, n)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }
}

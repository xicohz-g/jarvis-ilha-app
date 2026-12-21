package app.jarvis.ilha

import java.security.MessageDigest
import java.security.SecureRandom
import java.util.Base64
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

/** As mesmas contas do PC (celular_portao.py e tunel.py). A chave do pareamento nunca é enviada. */
object Cripto {
    fun b64(b: ByteArray): String = Base64.getUrlEncoder().withoutPadding().encodeToString(b)
    fun deB64(t: String): ByteArray = Base64.getUrlDecoder().decode(t.trimEnd('='))
    fun hex(b: ByteArray): String = b.joinToString("") { "%02x".format(it) }
    fun sorteio(): String = ByteArray(16).also { SecureRandom().nextBytes(it) }.let(::hex)

    private fun hmac(chave: ByteArray, dados: ByteArray): ByteArray =
        Mac.getInstance("HmacSHA256").run { init(SecretKeySpec(chave, "HmacSHA256")); doFinal(dados) }

    fun prova(chave: ByteArray, quem: String, a: String, b: String): String = hex(hmac(chave, "$quem|$a|$b".toByteArray()))

    fun igual(a: String, b: String): Boolean = MessageDigest.isEqual(a.toByteArray(), b.toByteArray())

    /** Canal do ntfy onde o PC deixa o endereço embaralhado. */
    fun canal(chave: ByteArray): String =
        "ji" + hex(MessageDigest.getInstance("SHA-256").digest("canal|".toByteArray() + chave)).take(40)

    /** Devolve (endereço, hora) ou erro se não foi o PC que escreveu. */
    fun decifrar(chave: ByteArray, texto: String): Pair<String, Long> {
        val b = deB64(texto.trim())
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.DECRYPT_MODE, SecretKeySpec(hmac(chave, "tunel".toByteArray()), "AES"), GCMParameterSpec(128, b, 0, 12))
        c.updateAAD("jarvis-ilha".toByteArray())
        val claro = String(c.doFinal(b, 12, b.size - 12))
        // sem org.json aqui para o teste rodar no PC
        val u = Regex("\"u\":\"([^\"]+)\"").find(claro)!!.groupValues[1]
        val t = Regex("\"t\":(\\d+)").find(claro)!!.groupValues[1].toLong()
        return u to t
    }

    fun enderecoCerto(u: String): Boolean = Regex("https://[a-z0-9-]+\\.trycloudflare\\.com").matches(u)
}

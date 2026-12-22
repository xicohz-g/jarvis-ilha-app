package app.jarvis.ilha

import android.content.Context
import android.os.Build
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import org.json.JSONArray
import org.json.JSONObject
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Tudo que o app guarda. A chave do PC fica cifrada pelo cofre de hardware do Android. */
class Ajustes(ctx: Context) {
    private val p = ctx.getSharedPreferences("ilha", Context.MODE_PRIVATE)

    val pareado get() = p.contains("id") && chave() != null
    val id: String get() = p.getString("id", "")!!
    var url: String
        get() = p.getString("url", "")!!
        set(v) = p.edit().putString("url", v).apply()

    @Volatile private var guardada: ByteArray? = null
    fun chave(): ByteArray? {
        guardada?.let { return it }
        val t = p.getString("chave", null) ?: return null
        return try {
            val b = Cripto.deB64(t)
            val c = Cipher.getInstance("AES/GCM/NoPadding")
            c.init(Cipher.DECRYPT_MODE, hardware(), GCMParameterSpec(128, b, 0, 12))
            c.doFinal(b, 12, b.size - 12).also { guardada = it }
        } catch (_: Exception) { null }
    }

    fun parear(id: String, chave: ByteArray, url: String) {
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.ENCRYPT_MODE, hardware())
        p.edit().putString("id", id).putString("chave", Cripto.b64(c.iv + c.doFinal(chave))).putString("url", url).apply()
        guardada = chave
    }

    fun esquecer() { guardada = null; p.edit().remove("id").remove("chave").remove("url").apply() }

    private fun hardware(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey("ilha", null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").run {
            init(KeyGenParameterSpec.Builder("ilha", KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
            generateKey()
        }
    }

    // ── preferências (a tela mostra e muda) ──
    fun tudo(): JSONObject = JSONObject()
        .put("continua", continua).put("volume", volume).put("gestos", gestos).put("avisos_fone", avisosFone)
        .put("abre_ouvindo", abreOuvindo).put("recados_pc", recadosPc).put("aparelho", aparelho).put("pareado", pareado).put("tranca", tranca)

    fun mudar(k: String, v: Any) {
        val e = p.edit()
        when (k) {
            "continua", "volume", "avisos_fone", "abre_ouvindo", "recados_pc", "tranca" -> e.putBoolean(k, v == true)
            "gestos" -> if (Cliques.ler(v.toString()).isNotEmpty()) e.putString(k, v.toString())
            "aparelho" -> e.putString(k, v.toString().trim().take(40))
        }
        e.apply()
    }
    val continua get() = p.getBoolean("continua", true)
    val volume get() = p.getBoolean("volume", true)
    val avisosFone get() = p.getBoolean("avisos_fone", false)
    val abreOuvindo get() = p.getBoolean("abre_ouvindo", false)
    /** Pedir a digital toda vez que o app abre. */
    val tranca get() = p.getBoolean("tranca", true)
    val recadosPc get() = p.getBoolean("recados_pc", true)
    val gestos: String get() = p.getString("gestos", GESTOS)!!
    val aparelho: String get() = p.getString("aparelho", null)?.ifBlank { null } ?: Build.MODEL ?: "Celular"

    /** Trabalhos mandados sem ligação: esperam aqui, com as fotos. */
    var fila: JSONArray
        get() = JSONArray(p.getString("fila", "[]"))
        set(v) { p.edit().putString("fila", v.toString()).commit() }

    /** Último retrato do PC, para o app abrir cheio mesmo antes de ligar. */
    var retrato: String
        get() = p.getString("retrato", "")!!
        set(v) = p.edit().putString("retrato", v).apply()

    companion object { const val GESTOS = "--=falar;-+=olhar;-+-=parar_tudo" }
}

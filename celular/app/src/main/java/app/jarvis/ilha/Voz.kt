package app.jarvis.ilha

import android.annotation.SuppressLint
import android.content.Context
import android.media.*
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import org.json.JSONObject
import java.io.File
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import kotlin.math.PI
import kotlin.math.sin

/**
 * Conversa por voz, uma fala de cada vez: ouve até ele parar, manda enquanto ele fala e toca a resposta chegando.
 * Com a conversa contínua, volta a ouvir sozinho depois de responder. Interromper = tocar, clicar no volume ou,
 * com fone, simplesmente falar por cima.
 */
class Voz(
    private val ctx: Context,
    private val aj: Ajustes,
    private val con: Conexao,
    private val aoMudar: (JSONObject) -> Unit,      // para a tela e a notificação
) {
    enum class E { PARADO, OUVINDO, PENSANDO, FALANDO }

    private val am = ctx.getSystemService(AudioManager::class.java)
    private val main = Handler(Looper.getMainLooper())
    @Volatile var estado = E.PARADO; private set
    @Volatile private var num = 0                    // número da fala: descarta sobra da anterior
    @Volatile private var ouvido: Thread? = null
    @Volatile private var segurando = false
    @Volatile private var nivel = 0f
    private var falante: Falante? = null
    private var mp3: MediaPlayer? = null
    private var foco: AudioFocusRequest? = null
    private var comFone = false
    private var teveResposta = false
    private var fimChegou = false
    private var seguida = false                      // voltou a ouvir sozinho depois de responder

    val ativa get() = estado != E.PARADO

    // ── comandos (sempre na thread principal) ──
    /** Um toque: começa; tocando de novo, encerra a fala (ouvindo) ou interrompe e ouve (falando). */
    fun tocar() = when (estado) {
        E.PARADO -> comecar()
        E.OUVINDO -> terminarFala()
        E.PENSANDO -> parar()
        E.FALANDO -> comecar()
    }

    @SuppressLint("MissingPermission")
    fun comecar(segurar: Boolean = false, texto: String = "", continuando: Boolean = false) {
        if (!con.ligado) { bip(false); con.ja(); aviso("erro", "Procurando o PC. Assim que ligar, é só chamar de novo."); return }
        calarSom()
        num = (num + 1) and 255
        segurando = segurar; seguida = continuando; teveResposta = false; fimChegou = false
        abrirSom()
        con.mandar(JSONObject().put("t", "voz").put("a", "comecar").put("s", num).put("texto", texto).put("voz", true))
        if (texto.isEmpty()) { mudar(E.OUVINDO); bip(true); ouvir(num) } else mudar(E.PENSANDO)
    }

    fun terminarFala() { if (estado == E.OUVINDO) { pararOuvido(); con.mandar(JSONObject().put("t", "voz").put("a", "fim")); mudar(E.PENSANDO) } }

    /** Encerra a conversa toda. */
    fun parar() {
        if (estado == E.PARADO) return
        con.mandar(JSONObject().put("t", "voz").put("a", "calar"))
        num = (num + 1) and 255
        fechar()
    }

    // ── do PC ──
    fun evento(m: JSONObject) {
        if (m.optInt("s", -1) != num || estado == E.PARADO) return
        when (m.optString("e")) {
            "fase" -> if (m.optString("modo") == "trabalhando" || m.optString("modo") == "pensando") { if (estado != E.OUVINDO && estado != E.FALANDO) mudar(E.PENSANDO) }
            "resposta" -> teveResposta = m.optString("texto").isNotBlank()
            "vazio", "erro" -> { pararOuvido(); teveResposta = false }
            "fim" -> { fimChegou = true; pararOuvido(); talvezAcabou() }
        }
        aoMudar(m)
    }

    fun som(b: ByteArray) {     // thread da rede: não espera a tela
        if (b.size < 3 || (b[1].toInt() and 255) != num) return
        if (b[0].toInt() == 2) {
            falante?.por(MuLaw.ler(b, 2))
            if (estado != E.FALANDO) main.post { if (estado == E.PENSANDO || estado == E.OUVINDO) { pararOuvido(); mudar(E.FALANDO); if (comFone) vigiar(num) } }
        } else if (b[0].toInt() == 3) {
            val meu = num
            val f = File(ctx.cacheDir, "fala.mp3").apply { writeBytes(b.copyOfRange(2, b.size)) }
            main.post {
                if (meu != num) return@post
                mudar(E.FALANDO)
                mp3 = MediaPlayer().apply {
                    setAudioAttributes(attr()); setDataSource(f.path)
                    setOnCompletionListener { release(); mp3 = null; talvezAcabou() }
                    prepare(); start()
                }
            }
        }
    }

    fun caiuALigacao() { if (ativa) { aviso("erro", "A ligação com o PC caiu."); num = (num + 1) and 255; fechar() } }

    private fun talvezAcabou() {
        if (!fimChegou || estado == E.PARADO || mp3 != null) return
        val meu = num
        val falta = falante?.faltaMs() ?: 0
        if (falta > 0) { main.postDelayed({ if (meu == num) talvezAcabou() }, falta + 60); return }
        if (teveResposta && aj.continua) main.postDelayed({ if (meu == num && ativa) comecar(continuando = true) }, if (comFone) 80 else 280)
        else fechar()
    }

    private fun fechar() {
        pararOuvido(); calarSom()
        val eraAtiva = ativa
        mudar(E.PARADO)
        if (eraAtiva) bip(false)
        main.postDelayed({ if (estado == E.PARADO) soltarSom() }, 350)
    }

    private fun mudar(e: E) { estado = e; if (e != E.OUVINDO) nivel = 0f; aoMudar(JSONObject().put("t", "voz").put("e", "estado").put("estado", e.name.lowercase())) }
    private fun aviso(e: String, t: String) = aoMudar(JSONObject().put("t", "voz").put("e", e).put("texto", t))
    fun nivelAgora(): Float = if (estado == E.FALANDO) falante?.nivel() ?: 0.4f else nivel

    // ── microfone ──
    private fun pararOuvido() { ouvido?.interrupt(); ouvido = null }

    @SuppressLint("MissingPermission")
    private fun microfone(): AudioRecord? {
        val fonte = if (comFone) MediaRecorder.AudioSource.VOICE_COMMUNICATION else MediaRecorder.AudioSource.VOICE_RECOGNITION
        return try {
            AudioRecord(fonte, 16000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT,
                maxOf(AudioRecord.getMinBufferSize(16000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT), 12800))
                .takeIf { it.state == AudioRecord.STATE_INITIALIZED }?.also { it.startRecording() }
        } catch (_: Exception) { null }
    }

    private fun lerCheio(r: AudioRecord, b: ShortArray): Boolean {
        var n = 0
        while (n < b.size) { val k = r.read(b, n, b.size - n); if (k <= 0) return false; n += k }
        return true
    }

    private fun ouvir(meu: Int) {
        pararOuvido()
        ouvido = Thread({
            val r = microfone()
            if (r == null) { main.post { aviso("erro", "Não consegui abrir o microfone."); if (meu == num) parar() }; return@Thread }
            val b = ShortArray(PASSO); val pacote = ByteArray(PASSO + 2).also { it[0] = 1; it[1] = meu.toByte() }
            val vad = Vad(40)
            try {
                var zeros = 0; var passos = 0
                while (meu == num && !Thread.currentThread().isInterrupted && lerCheio(r, b)) {
                    val rms = Vad.rms(b, b.size)
                    nivel = ((rms - vad.limiar * 0.5) / 5000).coerceIn(0.0, 1.0).toFloat()
                    MuLaw.escrever(b, b.size, pacote, 2)
                    con.som(pacote.copyOf())
                    // microfone de verdade nunca dá zero puro por mais de 1 s: é o Android que calou
                    passos++; if (rms == 0.0) zeros++
                    if (passos == 30 && (zeros == passos || r.activeRecordingConfiguration?.isClientSilenced == true)) {
                        main.post { if (meu == num) { aviso("mudo", "O Android não deixou o microfone abrir com a tela apagada. Toque para falar."); parar() } }; break
                    }
                    val v = vad.passo(rms)
                    if (segurando) continue
                    if (v == Vad.R.ACABOU) { main.post { if (meu == num) terminarFala() }; break }
                    // na dúvida manda: quem decide se teve fala é o PC. Só na conversa contínua o silêncio encerra.
                    if (v == Vad.R.NADA) { main.post { if (meu == num) { if (seguida) parar() else terminarFala() } }; break }
                }
            } finally { nivel = 0f; try { r.stop() } catch (_: Exception) {}; r.release() }
        }, "ouvido").apply { priority = Thread.MAX_PRIORITY; start() }
    }

    /** Com fone, falar por cima interrompe. No alto-falante não: ele ouviria a si mesmo. */
    private fun vigiar(meu: Int) {
        pararOuvido()
        ouvido = Thread({
            val r = microfone() ?: return@Thread
            val b = ShortArray(PASSO); val vad = Vad(40, vazioMs = 80_000, surdoMs = 0); var firme = 0
            try {
                while (meu == num && estado == E.FALANDO && !Thread.currentThread().isInterrupted && lerCheio(r, b)) {
                    val rms = Vad.rms(b, b.size); vad.passo(rms)
                    firme = if (rms > maxOf(vad.limiar * 1.6, 1200.0)) firme + 1 else 0
                    if (firme >= 8) { main.post { if (meu == num && estado == E.FALANDO) comecar() }; break }
                }
            } finally { try { r.stop() } catch (_: Exception) {}; r.release() }
        }, "vigia").apply { start() }
    }

    // ── som ──
    private fun attr() = AudioAttributes.Builder()
        .setUsage(if (comFone) AudioAttributes.USAGE_VOICE_COMMUNICATION else AudioAttributes.USAGE_ASSISTANT)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()

    private fun aparelhoDeFone(): AudioDeviceInfo? {
        if (android.os.Build.VERSION.SDK_INT < 31) return null
        val d = try { am.availableCommunicationDevices } catch (_: SecurityException) { return null }
        return listOf(AudioDeviceInfo.TYPE_BLE_HEADSET, AudioDeviceInfo.TYPE_BLUETOOTH_SCO, AudioDeviceInfo.TYPE_WIRED_HEADSET, AudioDeviceInfo.TYPE_USB_HEADSET)
            .firstNotNullOfOrNull { t -> d.firstOrNull { it.type == t } }
    }

    fun temFone(): Boolean = am.getDevices(AudioManager.GET_DEVICES_OUTPUTS).any {
        it.type in setOf(AudioDeviceInfo.TYPE_BLUETOOTH_A2DP, AudioDeviceInfo.TYPE_BLE_HEADSET, AudioDeviceInfo.TYPE_WIRED_HEADSET, AudioDeviceInfo.TYPE_WIRED_HEADPHONES, AudioDeviceInfo.TYPE_USB_HEADSET)
    }

    private fun abrirSom() {
        if (falante != null) return
        val f = aparelhoDeFone()
        comFone = f != null
        if (f != null && android.os.Build.VERSION.SDK_INT >= 31) { am.mode = AudioManager.MODE_IN_COMMUNICATION; am.setCommunicationDevice(f) }
        foco = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT).setAudioAttributes(attr())
            .setOnAudioFocusChangeListener { if (it == AudioManager.AUDIOFOCUS_LOSS || it == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) main.post { parar() } }
            .build().also { am.requestAudioFocus(it) }
        falante = Falante(attr())
    }

    private fun calarSom() { falante?.calar(); mp3?.let { try { it.stop() } catch (_: Exception) {}; it.release() }; mp3 = null }

    private fun soltarSom() {
        falante?.fechar(); falante = null
        foco?.let { am.abandonAudioFocusRequest(it) }; foco = null
        if (comFone && android.os.Build.VERSION.SDK_INT >= 31) { am.clearCommunicationDevice(); am.mode = AudioManager.MODE_NORMAL }
        comFone = false
    }

    /** Dois tons curtos: subindo = estou ouvindo, descendo = acabou. */
    private fun bip(sobe: Boolean) {
        val f = if (sobe) doubleArrayOf(660.0, 990.0) else doubleArrayOf(740.0, 520.0)
        val n = 24000 * 60 / 1000
        val pcm = ShortArray(n * 2) { i ->
            val k = i % n
            (sin(2 * PI * f[i / n] * k / 24000) * 5200 * minOf(1.0, k / 200.0, (n - k) / 500.0)).toInt().toShort()
        }
        val t = falante
        if (t != null) { t.por(pcm); return }
        Falante(attr()).apply { por(pcm); main.postDelayed({ fechar() }, 500) }
    }

    /** Toca o que chega, na hora, em 24 kHz. */
    private class Falante(attr: AudioAttributes) {
        private val fila = LinkedBlockingQueue<ShortArray>()
        @Volatile private var vivo = true
        @Volatile private var ate = 0L
        @Volatile private var niv = 0f
        private val t = AudioTrack.Builder().setAudioAttributes(attr)
            .setAudioFormat(AudioFormat.Builder().setSampleRate(24000).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
            .setBufferSizeInBytes(maxOf(AudioTrack.getMinBufferSize(24000, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT), 9600))
            .setTransferMode(AudioTrack.MODE_STREAM).build().also { it.play() }

        init {
            Thread({
                while (vivo) {
                    val p = fila.poll(200, TimeUnit.MILLISECONDS) ?: continue
                    var i = 0
                    while (vivo && i < p.size) {       // pedaços de 40 ms: a boca do mascote segue a voz
                        val n = minOf(960, p.size - i)
                        niv = (Vad.rms(p.copyOfRange(i, i + n), n) / 6000).coerceIn(0.0, 1.0).toFloat()
                        if (t.write(p, i, n) < 0) break
                        i += n
                    }
                }
                try { t.release() } catch (_: Exception) {}
            }, "falante").start()
        }

        fun por(p: ShortArray) { ate = maxOf(ate, SystemClock.elapsedRealtime() + 80) + p.size / 24; fila.offer(p) }
        fun faltaMs() = ate - SystemClock.elapsedRealtime()
        fun nivel() = if (faltaMs() > 0) niv else 0f
        fun calar() { fila.clear(); ate = 0; niv = 0f; try { t.pause(); t.flush(); t.play() } catch (_: Exception) {} }
        fun fechar() { vivo = false }
    }

    private companion object { const val PASSO = 640 }     // 40 ms em 16 kHz
}

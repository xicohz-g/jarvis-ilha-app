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
    private val situacao: () -> JSONObject,         // para o diagnóstico: o serviço tem microfone? a tela está aberta?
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

    private var comecou = 0L                         // quando a fala começou: apertos seguidos não reiniciam
    private var focoEm = 0L
    private var pensandoDesde = 0L
    private var esperandoLigar = 0L                  // chamou sem ligação: começa sozinho quando ligar
    private var textoEsperando = ""

    // notícia do microfone para o PC: sem isto, um microfone que não abre some calado
    @Volatile private var dFonte = ""; @Volatile private var dQuadros = 0; @Volatile private var dPico = 0; @Volatile private var dTent = 0; @Volatile private var dErro = ""

    val ativa get() = estado != E.PARADO

    // ── comandos (sempre na thread principal) ──
    /** Um toque: começa; tocando de novo, encerra a fala (ouvindo) ou interrompe e ouve (falando). */
    fun tocar() = when (estado) {
        E.PARADO -> comecar()
        E.OUVINDO -> if (SystemClock.elapsedRealtime() - comecou > 900) terminarFala() else Unit
        E.PENSANDO -> if (SystemClock.elapsedRealtime() - pensandoDesde > 700) comecar() else Unit      // pode falar outra coisa sem esperar
        E.FALANDO -> comecar()
    }

    @SuppressLint("MissingPermission")
    fun comecar(segurar: Boolean = false, texto: String = "", continuando: Boolean = false) {
        val agora = SystemClock.elapsedRealtime()
        if (!con.ligado) {
            esperandoLigar = agora; textoEsperando = texto; con.ja()
            aviso("ligando", "Procurando o PC. Começo assim que ligar."); return
        }
        if (texto.isEmpty() && !continuando && estado == E.OUVINDO && agora - comecou < 900) return
        comecou = agora; esperandoLigar = 0
        calarSom()
        num = (num + 1) and 255
        segurando = segurar; seguida = continuando; teveResposta = false; fimChegou = false
        abrirSom()
        con.mandar(JSONObject().put("t", "voz").put("a", "comecar").put("s", num).put("texto", texto).put("voz", true))
        if (texto.isEmpty()) { mudar(E.OUVINDO); bip(true); ouvir(num) } else mudar(E.PENSANDO)
    }

    fun terminarFala() { if (estado == E.OUVINDO) { diag(); pararOuvido(); con.mandar(JSONObject().put("t", "voz").put("a", "fim")); mudar(E.PENSANDO) } }

    /** Ligou agora: se ele tinha chamado há pouco, já começa a ouvir. */
    fun ligou() {
        val t = esperandoLigar; esperandoLigar = 0
        if (t > 0 && SystemClock.elapsedRealtime() - t < 12_000 && !ativa) comecar(texto = textoEsperando)
    }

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

    private fun mudar(e: E) { estado = e; if (e != E.OUVINDO) nivel = 0f; if (e == E.PENSANDO) pensandoDesde = SystemClock.elapsedRealtime(); aoMudar(JSONObject().put("t", "voz").put("e", "estado").put("estado", e.name.lowercase())) }
    private fun aviso(e: String, t: String) = aoMudar(JSONObject().put("t", "voz").put("e", e).put("texto", t))
    fun nivelAgora(): Float = if (estado == E.FALANDO) falante?.nivel() ?: 0.4f else nivel

    // ── microfone ──
    private fun pararOuvido() { ouvido?.interrupt(); ouvido = null }

    /** Cada aparelho gosta de uma entrada; se uma não der som, a próxima assume. */
    private fun fontes(): List<Pair<String, Int>> {
        val reconhecer = "reconhecimento" to MediaRecorder.AudioSource.VOICE_RECOGNITION
        val conversa = "conversa" to MediaRecorder.AudioSource.VOICE_COMMUNICATION
        val puro = "microfone" to MediaRecorder.AudioSource.MIC
        return if (comFone) listOf(conversa, reconhecer, puro) else listOf(reconhecer, puro, conversa)
    }

    @SuppressLint("MissingPermission")
    private fun abrir(fonte: Int): AudioRecord? {
        var r: AudioRecord? = null
        return try {
            r = AudioRecord(fonte, 16000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT,
                maxOf(AudioRecord.getMinBufferSize(16000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT), 12800))
            check(r.state == AudioRecord.STATE_INITIALIZED); r.startRecording()
            check(r.recordingState == AudioRecord.RECORDSTATE_RECORDING); r     // microfone preso por outra gravação "abre" e não grava
        } catch (_: Exception) { try { r?.release() } catch (_: Exception) {}; null }
    }

    private fun lerCheio(r: AudioRecord, b: ShortArray): Boolean {
        var n = 0; var vazias = 0
        while (n < b.size) {
            val k = r.read(b, n, b.size - n)
            if (k > 0) { n += k; vazias = 0 } else { if (k < 0 || ++vazias > 25 || Thread.currentThread().isInterrupted) return false; Thread.yield() }
        }
        return true
    }

    private fun diag() = con.mandar(situacao().put("t", "diag").put("fonte", dFonte).put("quadros", dQuadros).put("pico", dPico).put("tentativas", dTent).put("erro", dErro))

    private enum class Fim { PRONTO, MORREU, MUDO, CALADO }

    private fun ouvir(meu: Int) {
        val antes = ouvido
        pararOuvido()
        dFonte = ""; dQuadros = 0; dPico = 0; dTent = 0; dErro = ""
        ouvido = Thread({
            try { antes?.join(500) } catch (_: InterruptedException) { return@Thread }      // a gravação de antes precisa soltar o microfone
            val vad = Vad(40); val fs = fontes(); var fim = Fim.MORREU
            fun vale() = meu == num && !Thread.currentThread().isInterrupted
            while (vale() && dTent < fs.size * 2) {
                val f = fs[dTent % fs.size]; dTent++
                val r = abrir(f.second)
                if (r == null) { dErro = "${f.first} não abriu"; try { Thread.sleep(90) } catch (_: InterruptedException) { return@Thread }; continue }
                dFonte = f.first
                fim = captar(r, meu, vad)
                if (fim == Fim.PRONTO || fim == Fim.CALADO) break
                dErro = f.first + if (fim == Fim.MUDO) " só deu silêncio" else " parou"
            }
            if (fim == Fim.PRONTO || !vale()) return@Thread
            diag()
            val t = if (fim == Fim.MORREU) "O microfone não abriu. Feche outro app que esteja gravando e tente de novo."
                    else "O Android calou o microfone com a tela apagada. Toque aqui para falar."
            main.post { if (meu == num) { aviso(if (fim == Fim.MORREU) "erro" else "mudo", t); parar() } }
        }, "ouvido").apply { priority = Thread.MAX_PRIORITY; start() }
    }

    private fun captar(r: AudioRecord, meu: Int, vad: Vad): Fim {
        val b = ShortArray(PASSO); val pacote = ByteArray(PASSO + 2).also { it[0] = 1; it[1] = meu.toByte() }
        var zeros = 0; var passos = 0
        try {
            while (meu == num && !Thread.currentThread().isInterrupted) {
                if (!lerCheio(r, b)) return if (meu == num && !Thread.currentThread().isInterrupted) Fim.MORREU else Fim.PRONTO
                val rms = Vad.rms(b, b.size)
                nivel = ((rms - vad.limiar * 0.5) / 5000).coerceIn(0.0, 1.0).toFloat()
                passos++; if (rms == 0.0) zeros++
                // microfone de verdade nunca dá zero puro: ou o Android calou, ou esta entrada não serve
                if (passos == 15 && zeros == passos) return if (r.activeRecordingConfiguration?.isClientSilenced == true) Fim.CALADO else Fim.MUDO
                MuLaw.escrever(b, b.size, pacote, 2)
                if (con.som(pacote.copyOf())) dQuadros++
                dPico = maxOf(dPico, rms.toInt())
                if (dQuadros == 1 || dQuadros == 50) diag()
                val v = vad.passo(rms)
                if (segurando) continue
                if (v == Vad.R.ACABOU) { main.post { if (meu == num) terminarFala() }; return Fim.PRONTO }
                // na dúvida manda: quem decide se teve fala é o PC. Só na conversa contínua o silêncio encerra.
                if (v == Vad.R.NADA) { main.post { if (meu == num) { if (seguida) parar() else terminarFala() } }; return Fim.PRONTO }
            }
            return Fim.PRONTO
        } finally { nivel = 0f; try { r.stop() } catch (_: Exception) {}; r.release() }
    }

    /** Com fone, falar por cima interrompe. No alto-falante não: ele ouviria a si mesmo. */
    private fun vigiar(meu: Int) {
        val antes = ouvido
        pararOuvido()
        ouvido = Thread({
            antes?.join(400)
            val r = fontes().firstNotNullOfOrNull { abrir(it.second) } ?: return@Thread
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
        focoEm = SystemClock.elapsedRealtime()       // o próprio bipe mexe no foco: isso não encerra a conversa que acabou de começar
        foco = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT).setAudioAttributes(attr())
            .setOnAudioFocusChangeListener { if (SystemClock.elapsedRealtime() - focoEm > 1500 && (it == AudioManager.AUDIOFOCUS_LOSS || it == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT)) main.post { parar() } }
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

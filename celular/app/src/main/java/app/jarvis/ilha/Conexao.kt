package app.jarvis.ilha

import android.os.Handler
import android.os.Looper
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.BufferedSink
import okio.ByteString
import okio.ByteString.Companion.toByteString
import org.json.JSONObject
import java.io.InputStream
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

/** Um WebSocket só com o PC. Acha o endereço, prova que tem a chave, confere que é mesmo o PC e religa sozinho. */
class Conexao(
    private val aj: Ajustes,
    private val aoMudar: (Estado) -> Unit,
    private val aoAviso: (JSONObject) -> Unit,
    private val aoSom: (ByteArray) -> Unit,
) {
    enum class Estado { DESLIGADO, PROCURANDO, LIGADO, RECUSADO }

    private val http = OkHttpClient.Builder().connectTimeout(12, TimeUnit.SECONDS).readTimeout(60, TimeUnit.SECONDS)
        .writeTimeout(60, TimeUnit.SECONDS).pingInterval(20, TimeUnit.SECONDS).build()
    private val main = Handler(Looper.getMainLooper())
    private val fora = Executors.newCachedThreadPool()
    @Volatile var estado = Estado.DESLIGADO; private set
    @Volatile private var ws: WebSocket? = null
    @Volatile private var querendo = false
    private var tentando = false
    private var espera = 1000L
    private var falhasNoEndereco = 0
    private val num = AtomicInteger()
    private val esperas = ConcurrentHashMap<Int, (JSONObject) -> Unit>()

    val ligado get() = estado == Estado.LIGADO

    fun ligar() { if (!querendo) { querendo = true; ja() } }

    /** Tentar agora (voltou a internet, abriu o app, chamou o Jarvis). */
    fun ja() = main.post {
        if (!querendo || ws != null || tentando) return@post
        espera = 1000L
        main.removeCallbacks(tentar); tentar.run()
    }

    /** Trocou de rede: o fio antigo morreu, não espera descobrir. */
    fun trocouRede() = main.post { val w = ws; ws = null; w?.cancel(); limpar(); if (querendo) { mudar(Estado.PROCURANDO); ja() } }

    fun desligar() {
        querendo = false
        main.removeCallbacks(tentar)
        ws?.close(1000, null); ws = null
        limpar(); mudar(Estado.DESLIGADO)
    }

    fun mandar(d: JSONObject): Boolean = ligado && ws?.send(d.toString()) == true

    /** Microfone: com a rede engasgada, perde um pedaço em vez de juntar atraso. */
    fun som(b: ByteArray): Boolean {
        val w = ws ?: return false
        return ligado && w.queueSize() < 48_000 && w.send(b.toByteString())
    }

    /** Foto e outras coisas que não podem perder pedaço. */
    fun bytes(b: ByteArray): Boolean = ligado && ws?.send(b.toByteString()) == true

    fun pedir(r: String, d: JSONObject = JSONObject(), volta: (JSONObject) -> Unit = {}) {
        val i = num.incrementAndGet()
        esperas[i] = volta
        if (!mandar(JSONObject().put("t", "pedir").put("i", i).put("r", r).put("d", d))) { responder(i, erro("Sem ligação com o PC.")); return }
        main.postDelayed({ responder(i, erro("O PC demorou demais para responder.")) }, 90_000)
    }

    private fun responder(i: Int, d: JSONObject) { val f = esperas.remove(i) ?: return; main.post { f(d) } }
    private fun erro(t: String) = JSONObject().put("ok", false).put("erro", t)
    private fun limpar() { esperas.keys.toList().forEach { responder(it, erro("A ligação caiu. Tente de novo.")) } }

    fun subir(caminho: String, tamanho: Long, abrir: () -> InputStream, volta: (JSONObject) -> Unit) {
        val corpo = object : RequestBody() {
            override fun contentType() = "application/octet-stream".toMediaType()
            override fun contentLength() = tamanho
            override fun writeTo(sink: BufferedSink) {
                abrir().use { e -> val b = ByteArray(32 * 1024); while (true) { val n = e.read(b); if (n < 0) break; sink.write(b, 0, n) } }
            }
        }
        val alvo = aj.url + caminho
        fora.execute {
            val r = try {
                http.newCall(Request.Builder().url(alvo).post(corpo).build()).execute().use { JSONObject(it.body?.string() ?: "{}") }
            } catch (_: Exception) { erro("O arquivo não subiu.") }
            main.post { volta(r) }
        }
    }

    // ── achar e abrir ──
    private val tentar = Runnable {
        if (!querendo || ws != null || tentando) return@Runnable
        val chave = aj.chave() ?: return@Runnable mudar(Estado.RECUSADO)
        tentando = true
        if (estado != Estado.PROCURANDO) mudar(Estado.PROCURANDO)
        fora.execute {
            // o último endereço quase sempre ainda vale; se falhou, pergunta o novo
            var u = aj.url
            if (u.isEmpty() || falhasNoEndereco > 0) buscar(chave)?.let { u = it; aj.url = it }
            main.post { tentando = false; if (querendo && ws == null) { if (u.isEmpty()) depois() else abrir(u, chave) } }
        }
    }

    private fun depois() {
        if (!querendo) return
        falhasNoEndereco++
        main.removeCallbacks(tentar); main.postDelayed(tentar, espera)
        espera = (espera * 1.7).toLong().coerceAtMost(45_000)
    }

    private fun buscar(chave: ByteArray): String? = try {
        http.newCall(Request.Builder().url("https://ntfy.sh/${Cripto.canal(chave)}/json?poll=1&since=12h").build()).execute().use { r ->
            r.body?.string().orEmpty().lineSequence().mapNotNull { l ->
                try { Cripto.decifrar(chave, JSONObject(l).getString("message")) } catch (_: Exception) { null }
            }.filter { Cripto.enderecoCerto(it.first) }.maxByOrNull { it.second }?.first
        }
    } catch (_: Exception) { null }

    private fun abrir(u: String, chave: ByteArray) {
        val meu = Cripto.sorteio()
        var dele = ""
        ws = http.newWebSocket(Request.Builder().url("$u/cel".replaceFirst("https", "wss")).build(), object : WebSocketListener() {
            override fun onMessage(webSocket: WebSocket, text: String) {
                if (ws !== webSocket) return
                val m = try { JSONObject(text) } catch (_: Exception) { return }
                when (m.optString("t")) {
                    "ola" -> {
                        dele = m.optString("n")
                        webSocket.send(JSONObject().put("t", "entrar").put("id", aj.id).put("n", meu).put("nome", aj.aparelho)
                            .put("prova", Cripto.prova(chave, "cel", dele, meu)).toString())
                    }
                    "dentro" -> main.post {
                        if (ws !== webSocket) return@post
                        if (dele.isEmpty() || !Cripto.igual(m.optString("prova"), Cripto.prova(chave, "pc", meu, dele))) { webSocket.cancel(); return@post }
                        espera = 1000L; falhasNoEndereco = 0; mudar(Estado.LIGADO)
                    }
                    "resp" -> if (ligado) responder(m.optInt("i"), m)
                    else -> if (ligado) aoAviso(m)
                }
            }

            override fun onMessage(webSocket: WebSocket, bytes: ByteString) { if (ws === webSocket && ligado) aoSom(bytes.toByteArray()) }
            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) { webSocket.close(1000, null); caiu(webSocket, code == 4001) }
            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) = caiu(webSocket, false)

            private fun caiu(w: WebSocket, recusou: Boolean) {
                main.post {
                    if (ws !== w) return@post
                    ws = null; limpar()
                    if (recusou) { querendo = false; mudar(Estado.RECUSADO); return@post }
                    mudar(if (querendo) Estado.PROCURANDO else Estado.DESLIGADO); depois()
                }
            }
        })
    }

    private fun mudar(e: Estado) { if (estado != e) { estado = e; main.post { aoMudar(e) } } }
}

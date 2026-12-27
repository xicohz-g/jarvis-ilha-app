package app.jarvis.ilha

import android.Manifest
import android.app.DownloadManager
import android.app.NotificationManager
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.net.ConnectivityManager
import android.net.Network
import android.net.Uri
import android.os.BatteryManager
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.VibrationEffect
import android.os.VibratorManager
import android.provider.Settings
import android.speech.tts.TextToSpeech
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.Locale
import java.util.UUID

/** O motor: vive sem a tela. Guarda a ligação, a voz, os gestos, os avisos e a fila de trabalhos. */
class Servico : Service() {
    lateinit var aj: Ajustes; private set
    lateinit var con: Conexao; private set
    lateinit var voz: Voz; private set
    private lateinit var avisos: Avisos
    private lateinit var gestos: Gestos
    private lateinit var maos: Maos
    private lateinit var olho: Olho
    private lateinit var espelho: Espelho
    private lateinit var camera: CameraViva
    /** Último quadro da tela ou da webcam do PC, e a última foto: só na memória, nunca em arquivo. A página busca aqui. */
    @Volatile var quadro: ByteArray? = null; private set
    @Volatile var foto: ByteArray? = null; private set
    private val main = Handler(Looper.getMainLooper())
    private var tts: TextToSpeech? = null
    private var trava: PowerManager.WakeLock? = null
    private var mandando = false
    private var rede: Network? = null

    /** A tela, quando está aberta. */
    var tela: ((JSONObject) -> Unit)? = null
    var visivel = false
        set(v) { field = v; ajeitarGestos(); if (v) { avisos.tirar("falar", 5); avisos.tirar("conversa", 6); maos.pararToque(); contarSobre(); frente(true); con.ligar(); con.ja() } }
    /** Pedidos esperando o sim: id -> pedido. O tipo daqui decide se precisa da digital, não a página. */
    val pedidos = LinkedHashMap<String, JSONObject>()
    private val perguntas = HashSet<String>()

    override fun onBind(i: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        aj = Ajustes(this); avisos = Avisos(this)
        maos = Maos(this); olho = Olho(this)
        con = Conexao(aj, ::mudouLigacao, ::aviso, ::bytes)
        espelho = Espelho(this, con); camera = CameraViva(this, con)
        voz = Voz(this, aj, con, { JSONObject().put("servico", comMic).put("tela", visivel) }) { m -> tela?.invoke(m); if (m.optString("e") == "estado") mudouVoz() else if (!visivel) vozSemTela(m) }
        gestos = Gestos(this, aj, ::gesto)
        vivo = this
        frente(false)
        getSystemService(ConnectivityManager::class.java).registerDefaultNetworkCallback(object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(n: Network) { main.post { if (rede != null && rede != n) con.trocouRede() else con.ja(); rede = n } }
        })
        registerReceiver(pilha, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        con.ligar(); ajeitarGestos()
        esperando.forEach { it(this) }; esperando.clear()
    }

    override fun onStartCommand(i: Intent?, f: Int, id: Int): Int { frente(visivel); if (aj.pareado) con.ligar(); return START_STICKY }

    override fun onDestroy() { vivo = null; try { unregisterReceiver(pilha) } catch (_: Exception) {}; maos.pararToque(); espelho.parar(); camera.parar(); voz.parar(); con.desligar(); gestos.soltar(); tts?.shutdown(); super.onDestroy() }

    /** Microfone, câmera e GPS só podem entrar no serviço com o app na tela; depois continuam valendo com ela apagada. */
    private var comMic = false
    private var comOlho = false
    private var comLugar = false
    private var comTela = false          // mostrando a tela no PC: só depois do sim na pergunta do Android
    fun tem(p: String) = checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED
    private fun frente(naTela: Boolean) {
        val novo = Build.VERSION.SDK_INT >= 34
        fun vale(p: String, ja: Boolean) = tem(p) && (naTela || ja || !novo)
        val mic = vale(Manifest.permission.RECORD_AUDIO, comMic)
        val cam = vale(Manifest.permission.CAMERA, comOlho)
        val gps = vale(Manifest.permission.ACCESS_FINE_LOCATION, comLugar) || vale(Manifest.permission.ACCESS_COARSE_LOCATION, comLugar)
        val n = fixa()
        val base = if (novo) ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE else ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK
        fun ligar(m: Boolean, c: Boolean, g: Boolean): Boolean = try {
            var t = base
            if (m) t = t or ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE or ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK
            if (c) t = t or ServiceInfo.FOREGROUND_SERVICE_TYPE_CAMERA
            if (g) t = t or ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION
            if (comTela) t = t or ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION
            startForeground(1, n, t); comMic = m; comOlho = c; comLugar = g; true
        } catch (_: Exception) { false }
        // se a câmera ou o GPS atrapalharem, a voz não pode cair junto
        if (!ligar(mic, cam, gps) && !ligar(mic, false, false)) ligar(false, false, false)
    }

    // ── a tela deste celular no PC ──
    /** Abre a pergunta do Android. Com o app fechado e sem "Aparecer sobre outros apps", vai pela notificação. */
    fun pedirTela() {
        vibrar(40)
        val i = Intent(this, Mostrar::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (!visivel) avisos.pedirTela()
        if (visivel || Settings.canDrawOverlays(this)) try { startActivity(i) } catch (_: Exception) {}
    }

    fun respondeuTela(codigo: Int, dado: Intent?) {
        avisos.tirar("tela", 8)
        if (codigo != android.app.Activity.RESULT_OK || dado == null) return espelho.negou()
        comTela = true; frente(visivel)            // o Android 14 exige o serviço marcado antes de abrir a projeção
        espelho.comecar(codigo, dado)
        if (!espelho.ligado) { comTela = false; frente(visivel) }
        avisos.fixar(fixa())
    }

    fun mudouEspelho() { comTela = false; frente(visivel) }

    // ── a câmera deste celular ao vivo no PC ──
    fun mudouCamera() = avisos.fixar(fixa())

    private fun cameraNoPc(m: JSONObject) {
        fun nao(t: String) { con.mandar(JSONObject().put("t", "camera").put("e", "naodeu").put("texto", t)) }
        if (m.optBoolean("on") && !tem(Manifest.permission.CAMERA)) return nao("Falta liberar a câmera no app do Jarvis, em Este celular.")
        if (m.optBoolean("on") && !comOlho && !visivel) return nao(SO_ABRINDO)
        camera.recado(m)
    }

    private fun dedo(m: JSONObject) {
        val d = Dedos.instancia
        val (ok, t) = if (d == null) false to BuildConfig.SEM_TELA else try { d.gesto(m) } catch (e: Exception) { false to "O celular não aceitou o toque." }
        if (!ok) con.mandar(JSONObject().put("t", "espelho").put("e", "naodeu").put("texto", t))
    }

    // ── o PC manda no celular ──
    private var nivelPilha = -1; private var carregando = false
    private val pilha = object : BroadcastReceiver() {
        override fun onReceive(c: Context, i: Intent) {
            val n = i.getIntExtra(BatteryManager.EXTRA_LEVEL, 0) * 100 / maxOf(1, i.getIntExtra(BatteryManager.EXTRA_SCALE, 100))
            val k = i.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0
            if (n != nivelPilha || k != carregando) { nivelPilha = n; carregando = k; contarSobre() }
        }
    }

    fun permissoes(): JSONObject = JSONObject().put("mic", tem(Manifest.permission.RECORD_AUDIO)).put("camera", tem(Manifest.permission.CAMERA))
        .put("contatos", tem(Manifest.permission.READ_CONTACTS) && tem(Manifest.permission.CALL_PHONE))
        .put("lugar", tem(Manifest.permission.ACCESS_FINE_LOCATION) || tem(Manifest.permission.ACCESS_COARSE_LOCATION))
        .put("agenda", tem(Manifest.permission.READ_CALENDAR) && tem(Manifest.permission.WRITE_CALENDAR))
        .put("fotos", Galeria.PERMISSOES.all { tem(it) }).put("recados", Recados.permitido(this)).put("tela", Dedos.ligado(this)).put("abrir", Settings.canDrawOverlays(this))
        .put("silencio", getSystemService(NotificationManager::class.java).isNotificationPolicyAccessGranted || Recados.permitido(this)).put("direto", BuildConfig.DIRETO)

    /** Bateria, versão e o que está liberado: o Jarvis precisa saber o que consegue fazer aqui. */
    fun contarSobre() { con.mandar(JSONObject().put("t", "sobre").put("versao", BuildConfig.VERSION_NAME).put("bateria", nivelPilha).put("carregando", carregando).put("permissoes", permissoes())) }

    fun chegouRecado(r: Recados.Recado) {
        if (!aj.recadosPc || System.currentTimeMillis() - r.hora > 90_000 || r.de.startsWith("Eu")) return     // o histórico que volta junto não é novidade
        con.mandar(JSONObject().put("t", "recado").put("app", r.app).put("de", r.de.take(60)).put("texto", r.texto.take(200)))
    }

    private fun bytes(b: ByteArray) {       // thread da rede
        if (b.isNotEmpty() && b[0].toInt() == 5) {
            if (b.size < 4) return
            quadro = b.copyOfRange(2, b.size)
            val t = tela
            val n = b[1].toInt() and 255
            if (t != null) t(JSONObject().put("t", "quadro").put("n", n)) else con.mandar(JSONObject().put("t", "vivo").put("on", false))
        } else voz.som(b)
    }

    private fun comando(m: JSONObject) {
        val i = m.optInt("i")
        fun feito(ok: Boolean, t: String) { con.mandar(JSONObject().put("t", "feito").put("i", i).put("ok", ok).put("texto", t)) }
        fun mandarFoto(b: ByteArray?, erro: String) {
            if (b == null) return feito(false, erro)
            if (!m.optBoolean("quieto")) foto = b
            con.bytes(byteArrayOf(4, (i shr 8).toByte(), i.toByte()) + b); feito(true, "")
            if (!m.optBoolean("quieto")) main.post { vibrar(20); tela?.invoke(JSONObject().put("t", "foto")) }      // no trabalho em vários passos são dezenas
        }
        when (m.optString("acao")) {
            "foto" -> if (!tem(Manifest.permission.CAMERA)) feito(false, "Falta liberar a câmera no app do Jarvis, em Celular.")
                else {
                    val f = m.optBoolean("frente"); val erro = if (comOlho || visivel) "A câmera não abriu. Outro app pode estar usando." else SO_ABRINDO
                    if (!camera.ligada) olho.foto(f) { mandarFoto(it, erro) }
                    else if (camera.frente == f) camera.fotografar { mandarFoto(it, erro) }
                    else camera.emprestar { volta -> olho.foto(f) { volta(); mandarFoto(it, erro) } }
                }
            "lanterna" -> if (camera.ligada && !camera.frente) { val l = m.optBoolean("ligar", true); camera.iluminar(l); feito(true, if (l) "Lanterna ligada." else "Lanterna desligada.") }
                else Thread({ val (ok, t) = maos.executar(m); feito(ok, t) }, "maos").start()
            "print" -> { val d = Dedos.instancia; if (d == null) feito(false, BuildConfig.SEM_TELA) else main.post { d.print { b, e -> mandarFoto(b, e ?: "O print não saiu.") } } }
            "pegar_arquivo" -> Thread({
                val a = try { if (Galeria.PERMISSOES.all { tem(it) }) Galeria.achar(this, m.optString("tipo"), m.optString("alvo")) else null } catch (_: Exception) { null }
                if (a == null) feito(false, if (Galeria.PERMISSOES.all { tem(it) }) "Não achei esse arquivo entre as fotos e os vídeos do celular. Se for documento, abra ele no celular e use Compartilhar, Jarvis." else "Falta liberar Fotos e vídeos no app do Jarvis, em Este celular.")
                else if (a.tamanho > 60L * 1024 * 1024) feito(false, "${a.nome} tem ${a.tamanho / 1048576} MB, e pela ligação do app vai até 60. Com a Depuração sem fio ligada, vai qualquer tamanho.")
                else main.post { con.pedir("subir", JSONObject().put("nome", a.nome)) { r ->
                    val c = r.optJSONObject("d")?.optString("caminho").orEmpty()
                    if (c.isEmpty()) feito(false, "O PC não aceitou o arquivo.")
                    else con.subir(c, a.tamanho, { contentResolver.openInputStream(a.uri)!! }) { x -> feito(x.optBoolean("ok"), if (x.optBoolean("ok")) x.optString("arquivo") else x.optString("erro", "O arquivo não subiu.")) }
                } }
            }, "galeria").start()
            "baixar" -> try { baixar(m.optString("caminho"), m.optString("nome")); feito(true, "Mandei ${m.optString("nome")} para o celular, na pasta Downloads, em Jarvis.") } catch (e: Exception) { feito(false, "O celular não conseguiu baixar.") }
            else -> Thread({ val (ok, t) = maos.executar(m); feito(ok, t) }, "maos").start()
        }
    }

    fun baixar(caminho: String, nome: String) {
        require(caminho.startsWith("/b/"))
        getSystemService(DownloadManager::class.java).enqueue(DownloadManager.Request(Uri.parse(aj.url + caminho)).setTitle(nome)
            .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
            .setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, "Jarvis/$nome"))
    }

    private fun fixa(): android.app.Notification {
        val t = when (con.estado) {
            Conexao.Estado.LIGADO -> "Ligado ao PC"
            Conexao.Estado.RECUSADO -> "O PC não reconhece este celular"
            Conexao.Estado.DESLIGADO -> if (aj.pareado) "Desligado" else "Falta parear com o PC"
            else -> "Procurando o PC"
        }
        val x = when (voz.estado) {
            Voz.E.OUVINDO -> "Estou ouvindo"
            Voz.E.PENSANDO -> "Pensando"
            Voz.E.FALANDO -> "Falando"
            else -> if (pedidos.isNotEmpty()) "Tem algo esperando o seu sim" else if (aj.volume && comMic) "Gesto no volume para falar" else "Toque para abrir"
        }
        if (::camera.isInitialized && camera.ligada) return avisos.fixa("Mostrando a câmera no PC", "Toque em Parar quando quiser", voz.ativa, true)
        return if (::espelho.isInitialized && espelho.ligado) avisos.fixa("Mostrando a sua tela no PC", "Toque em Parar quando quiser", voz.ativa, true) else avisos.fixa(t, x, voz.ativa)
    }

    /** Tela apagada ou em outro app: o que aconteceu com a fala aparece na barra. Antes, um erro ali sumia calado. */
    private fun vozSemTela(m: JSONObject) {
        val x = m.optString("texto")
        when (m.optString("e")) {
            "resposta" -> avisos.conversa(m.optString("ouvi").ifBlank { "Jarvis" }, x.ifBlank { "Feito." })
            "vazio" -> avisos.conversa("Não ouvi nada", "Aperte volume − − e fale depois do bipe.")
            "erro" -> { vibrar(250); avisos.conversa("Não deu para falar", x) }
            "ligando" -> avisos.conversa("Procurando o PC", x)
            "mudo" -> { vibrar(250); comMic = false; avisos.tocarParaFalar(x) }
        }
    }

    private fun mudouVoz() {
        avisos.fixar(fixa())
        if (voz.ativa && trava == null) trava = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "ilha:voz").also { it.acquire(15 * 60_000L) }
        if (!voz.ativa) { trava?.let { if (it.isHeld) it.release() }; trava = null }
    }

    private fun ajeitarGestos() = gestos.ligar(aj.volume && aj.pareado && !visivel)

    // ── ligação ──
    private fun mudouLigacao(e: Conexao.Estado) {
        avisos.fixar(fixa())
        tela?.invoke(estadoLigacao())
        if (e != Conexao.Estado.LIGADO) { espelho.caiu(); camera.caiu() }
        if (e == Conexao.Estado.LIGADO) { contarSobre(); voz.ligou(); atualizar(); esvaziarFila() } else if (e != Conexao.Estado.PROCURANDO || voz.ativa) voz.caiuALigacao()
    }

    fun estadoLigacao(): JSONObject = JSONObject().put("t", "ligacao").put("estado", con.estado.name.lowercase()).put("pareado", aj.pareado)

    fun atualizar() = con.pedir("inicio") { r ->
        val d = r.optJSONObject("d") ?: return@pedir
        aj.retrato = d.toString()
        // o que foi resolvido enquanto o celular estava fora sai da barra
        val agora = LinkedHashMap<String, JSONObject>()
        for (k in listOf("aprovacoes", "envios")) d.optJSONArray(k)?.let { l -> for (i in 0 until l.length()) l.getJSONObject(i).let { agora[it.getString("id")] = it } }
        (pedidos.keys - agora.keys).toList().forEach(::resolvido)
        agora.values.forEach(::pediu)
        val pg = d.optJSONArray("perguntas") ?: JSONArray()
        for (i in 0 until pg.length()) pg.getJSONObject(i).let { perguntou(it.optString("tarefa"), "", it.optString("texto")) }
        tela?.invoke(JSONObject().put("t", "retrato").put("d", d))
    }

    private fun aviso(m: JSONObject) {
        if (m.optString("t") == "voz") { main.post { voz.evento(m) }; return }
        if (m.optString("t") == "comando") { comando(m); return }
        if (m.optString("t") == "espelho") { main.post { espelho.recado(m) }; return }
        if (m.optString("t") == "camera") { main.post { cameraNoPc(m) }; return }
        if (m.optString("t") == "dedo") { main.post { dedo(m) }; return }
        main.post {
            tela?.invoke(m)
            val d = m.optJSONObject("d") ?: return@post
            when (m.optString("e")) {
                "aprovacao" -> if (d.optString("tipo") == "pergunta") perguntou(d.optString("tarefa"), d.optString("titulo_tarefa"), d.optString("titulo")) else pediu(d)
                "aprovacao_resolvida" -> { resolvido(d.optString("id")); if (d.optString("tipo") == "pergunta") respondida(d.optString("tarefa")) }
                "envios" -> {
                    val l = d.optJSONArray("lista") ?: JSONArray()
                    val ids = HashSet<String>()
                    for (i in 0 until l.length()) l.getJSONObject(i).let { ids += it.getString("id"); pediu(it) }
                    pedidos.values.filter { it.optString("tipo") == "envio" && it.optString("id") !in ids }.map { it.optString("id") }.forEach(::resolvido)
                }
                "lembrete" -> { vibrar(120); if (!visivel) avisos.lembrete(d.optString("titulo"), d.optString("texto")); falarNoFone(d.optString("texto")) }
                "pergunta" -> perguntou(d.optString("tarefa"), d.optString("titulo"), d.optJSONArray("perguntas")?.join(" ")?.replace("\"", "") ?: "")
                "entrega" -> pronto(d.optString("tarefa").ifBlank { d.optString("id") }, "Pronto: " + d.optString("titulo"), d.optJSONObject("entrega")?.optString("resumo") ?: d.optString("resumo"))
                "tarefa" -> {
                    if (d.optString("estado") !in setOf("perguntando", "esperando_resposta")) respondida(d.optString("id"))
                    if (d.optString("estado") == "falhou") pronto(d.optString("id"), "Parou: " + d.optString("titulo"), d.optString("erro"))
                }
            }
        }
    }

    private fun pediu(a: JSONObject) {
        val id = a.optString("id")
        val novo = pedidos.put(id, a) == null
        if (!novo) return
        if (!visivel) avisos.pedido(a)
        avisos.fixar(fixa()); falarNoFone(a.optString("titulo"))
    }
    private fun resolvido(id: String) { if (pedidos.remove(id) != null) { avisos.tirar(id, 2); avisos.fixar(fixa()) } }
    private fun perguntou(t: String, titulo: String, texto: String) { if (perguntas.add("$t|$texto") && !visivel) { avisos.pergunta(t, titulo, texto); falarNoFone(texto) } }
    private fun respondida(t: String) { if (perguntas.removeAll { it.startsWith("$t|") }) avisos.tirar(t, 3) }
    private fun pronto(t: String, titulo: String, x: String) { if (!visivel) avisos.pronto(t, titulo, x); falarNoFone(titulo) }
    fun esconderAvisos() { pedidos.keys.forEach { avisos.tirar(it, 2) } }

    private fun falarNoFone(x: String) {
        if (!aj.avisosFone || visivel || voz.ativa || x.isBlank() || !voz.temFone()) return
        val t = tts
        if (t != null) { t.speak(x, TextToSpeech.QUEUE_ADD, null, "a"); return }
        tts = TextToSpeech(this) { s -> if (s == TextToSpeech.SUCCESS) tts?.apply { language = Locale.forLanguageTag("pt-BR"); speak(x, TextToSpeech.QUEUE_ADD, null, "a") } }
    }

    // ── ações ──
    private fun gesto(a: String) {
        when (a) {
            "falar" -> { vibrar(30); if (comMic || visivel) voz.tocar() else {
                avisos.tocarParaFalar("O celular reiniciou o app. Toque uma vez aqui e o volume volta a funcionar.")
                try { startActivity(Intent(this, Tela::class.java).setAction("app.jarvis.ilha.FALAR").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) } catch (_: Exception) {}
            } }
            "olhar" -> { vibrar(30); voz.comecar(texto = "Olha isso pela câmera do celular e me diz o que é.") }
            "status" -> { vibrar(30); voz.comecar(texto = "Me conta em poucas palavras como estão os trabalhos e se algo precisa de mim.") }
            "parar_tudo" -> { vibrar(400); con.pedir("parar_tudo") { falarNoFone("Parei tudo.") } }
        }
    }

    /** Botão de notificação. Senha e pagamento não passam por aqui: abrem o app para a digital. */
    fun botao(a: String, id: String, texto: String) {
        when (a) {
            "falar" -> gesto("falar")
            "calar" -> voz.parar()
            "parar_tela" -> { espelho.pararDaqui(); camera.pararDaqui() }
            "sim", "nao" -> quandoLigar { con.pedir("aprovar", JSONObject().put("id", id).put("sim", a == "sim")) { r -> if (r.optBoolean("ok")) resolvido(id) else avisos.pronto(id, "Não consegui responder", r.optString("erro")) } }
            "responder" -> if (texto.isNotBlank()) quandoLigar { con.pedir("responder", JSONObject().put("id", id).put("texto", texto)) { r -> if (r.optBoolean("ok")) respondida(id) else avisos.pergunta(id, "Não chegou. Responda de novo", r.optString("erro")) } }
        }
    }

    private fun quandoLigar(vezes: Int = 40, f: () -> Unit) { con.ligar(); con.ja(); if (con.ligado || vezes == 0) f() else main.postDelayed({ quandoLigar(vezes - 1, f) }, 500) }

    @Suppress("DEPRECATION")
    fun vibrar(ms: Long) {
        val v = if (Build.VERSION.SDK_INT >= 31) getSystemService(VibratorManager::class.java).defaultVibrator else getSystemService(android.os.Vibrator::class.java)
        v.vibrate(VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE))
    }

    fun mudarAjuste(k: String, v: Any) { aj.mudar(k, v); ajeitarGestos(); tela?.invoke(JSONObject().put("t", "ajustes").put("d", aj.tudo())) }

    fun parear(id: String, chave: ByteArray, url: String) {
        con.desligar(); aj.parear(id, chave, url); con.ligar(); ajeitarGestos()
        tela?.invoke(JSONObject().put("t", "ajustes").put("d", aj.tudo()))
    }

    fun esquecer() {
        fun f() { con.desligar(); aj.esquecer(); aj.retrato = ""; pedidos.keys.toList().forEach(::resolvido); ajeitarGestos(); tela?.invoke(estadoLigacao()); tela?.invoke(JSONObject().put("t", "ajustes").put("d", aj.tudo())) }
        if (con.ligado) con.pedir("sair") { f() } else f()
    }

    // ── trabalhos: tudo entra na fila; com ligação sai na hora, sem ligação espera ──
    fun mandarTrabalho(texto: String, quem: String, anexos: JSONArray) {
        val l = aj.fila
        l.put(JSONObject().put("unico", UUID.randomUUID().toString()).put("texto", texto).put("quem", quem.ifBlank { "auto" }).put("anexos", anexos))
        aj.fila = l; mostrarFila(); esvaziarFila()
    }

    fun mostrarFila() { tela?.invoke(JSONObject().put("t", "fila").put("itens", aj.fila)) }

    fun mexerFila(unico: String, tirar: Boolean) {
        val l = JSONArray()
        aj.fila.let { f -> for (i in 0 until f.length()) f.getJSONObject(i).let { if (it.optString("unico") != unico) l.put(it) else if (tirar) apagarAnexos(it) else l.put(it.apply { remove("erro") }) } }
        aj.fila = l; mostrarFila(); esvaziarFila()
    }

    private fun apagarAnexos(it: JSONObject) { it.optJSONArray("anexos")?.let { a -> for (k in 0 until a.length()) File(pasta(this), File(a.getJSONObject(k).optString("arq")).name).delete() } }

    private fun guardar(item: JSONObject) {
        val l = aj.fila
        for (i in 0 until l.length()) if (l.getJSONObject(i).optString("unico") == item.optString("unico")) l.put(i, item)
        aj.fila = l
    }

    fun esvaziarFila() {
        if (mandando || !con.ligado) return
        val l = aj.fila
        val item = (0 until l.length()).map { l.getJSONObject(it) }.firstOrNull { !it.has("erro") } ?: return
        mandando = true
        fun deuErro(r: JSONObject) {
            mandando = false
            if (con.ligado) { guardar(item.put("erro", r.optString("erro"))); mostrarFila(); esvaziarFila() }     // senão fica para quando ligar
        }
        val an = item.optJSONArray("anexos") ?: JSONArray()
        fun proximo(i: Int) {
            if (i >= an.length()) {
                val nomes = JSONArray(); for (k in 0 until an.length()) nomes.put(an.getJSONObject(k).getString("no_pc"))
                con.pedir("nova", JSONObject().put("texto", item.optString("texto")).put("quem", item.optString("quem")).put("unico", item.optString("unico")).put("anexos", nomes)) { r ->
                    if (!r.optBoolean("ok")) return@pedir deuErro(r)
                    apagarAnexos(item)
                    val resto = JSONArray(); aj.fila.let { f -> for (k in 0 until f.length()) f.getJSONObject(k).let { if (it.optString("unico") != item.optString("unico")) resto.put(it) } }
                    aj.fila = resto; mandando = false; mostrarFila()
                    tela?.invoke(JSONObject().put("t", "mandou").put("d", r.optJSONObject("d")))
                    esvaziarFila()
                }
                return
            }
            val a = an.getJSONObject(i)
            if (a.has("no_pc")) return proximo(i + 1)
            subir(a) { r -> if (r.optBoolean("ok")) { a.put("no_pc", r.optString("arquivo")); guardar(item); proximo(i + 1) } else deuErro(r) }
        }
        proximo(0)
    }

    /** Sobe um arquivo guardado no app. Devolve {ok, arquivo}. */
    fun subir(a: JSONObject, volta: (JSONObject) -> Unit) {
        val f = File(pasta(this), File(a.optString("arq")).name)
        if (!f.isFile) return volta(JSONObject().put("ok", false).put("erro", "O arquivo não está mais no celular."))
        con.pedir("subir", JSONObject().put("nome", a.optString("nome"))) { r ->
            val c = r.optJSONObject("d")?.optString("caminho") ?: return@pedir volta(r)
            con.subir(c, f.length(), { f.inputStream() }, volta)
        }
    }

    companion object {
        private const val SO_ABRINDO = "O Android só libera a câmera depois que o app do Jarvis abre uma vez. Abra e peça de novo."
        @Volatile var vivo: Servico? = null; private set
        private val esperando = ArrayList<(Servico) -> Unit>()

        fun pasta(ctx: Context) = File(ctx.filesDir, "anexos").apply { mkdirs() }
        fun ligar(ctx: Context) { try { ctx.startForegroundService(Intent(ctx, Servico::class.java)) } catch (_: Exception) {} }
        fun usar(ctx: Context, f: (Servico) -> Unit) { val v = vivo; if (v != null) f(v) else { esperando += f; ligar(ctx) } }
    }
}

package app.jarvis.ilha

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.KeyguardManager
import android.content.ClipData
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.content.res.ColorStateList
import android.hardware.biometrics.BiometricManager.Authenticators.BIOMETRIC_STRONG
import android.hardware.biometrics.BiometricManager.Authenticators.DEVICE_CREDENTIAL
import android.hardware.biometrics.BiometricPrompt
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.UUID

/** A janela. A página vem de dentro do APK (nada da internet entra aqui) e conversa com o Servico por mensagens. */
class Tela : Activity() {
    private lateinit var web: WebView
    private val main = Handler(Looper.getMainLooper())
    private var srv: Servico? = null
    private var pronta = false
    private val guardadas = ArrayList<JSONObject>()
    private var fotoCamera = ""
    private var pediuVoz = false
    private val aj by lazy { Ajustes(this) }
    private val temSenha get() = getSystemService(KeyguardManager::class.java).isDeviceSecure
    private val tranca by lazy { Tranca({ aj.tranca && aj.pareado && temSenha }, SystemClock::elapsedRealtime) }
    private lateinit var porta: View
    private val aoAbrir = ArrayList<() -> Unit>()

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        window.setDecorFitsSystemWindows(false)
        web = WebView(this).apply {
            setBackgroundColor(Color.rgb(10, 10, 12))
            settings.javaScriptEnabled = true
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            settings.setSupportZoom(false)
            settings.textZoom = (100 * resources.configuration.fontScale).toInt().coerceIn(90, 130)
            overScrollMode = View.OVER_SCROLL_NEVER
            isVerticalScrollBarEnabled = false
            addJavascriptInterface(Ponte(), "Android")
            webViewClient = object : WebViewClient() {
                override fun shouldInterceptRequest(v: WebView, r: WebResourceRequest): WebResourceResponse {
                    val c = r.url.path.orEmpty().trimStart('/').ifEmpty { "index.html" }
                    if (r.url.host != CASA || ".." in c) return nada()
                    // imagem ao vivo e última foto: saem da memória, sem passar por arquivo
                    (if (c == "vivo.jpg") srv?.quadro else if (c == "foto.jpg") srv?.foto else null)?.let {
                        return WebResourceResponse("image/jpeg", null, 200, "ok", mapOf("Cache-Control" to "no-store"), it.inputStream())
                    }
                    val tipo = when (c.substringAfterLast('.')) { "html" -> "text/html"; "js" -> "text/javascript"; "css" -> "text/css"; "ttf" -> "font/ttf"; "svg" -> "image/svg+xml"; else -> "application/octet-stream" }
                    return try { WebResourceResponse(tipo, "utf-8", assets.open(c)) } catch (_: Exception) { nada() }
                }
                override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest) = r.url.host != CASA
            }
            setOnApplyWindowInsetsListener { v, i ->
                val s = i.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout()); val t = i.getInsets(WindowInsets.Type.ime())
                v.setPadding(0, 0, 0, 0)
                val d = resources.displayMetrics.density
                mandar(JSONObject().put("t", "bordas").put("cima", s.top / d).put("baixo", s.bottom / d).put("teclado", maxOf(0, t.bottom - s.bottom) / d).put("esq", s.left / d).put("dir", s.right / d))
                WindowInsets.CONSUMED
            }
        }
        porta = fazerPorta()
        setContentView(FrameLayout(this).apply { addView(web); addView(porta) })
        mostrarPorta()
        web.loadUrl("https://$CASA/index.html")
        pedirPermissoes()
        receber(intent)
    }

    private fun nada() = WebResourceResponse("text/plain", "utf-8", 404, "nao", emptyMap(), "".byteInputStream())

    // ── a digital na entrada ──
    private fun fazerPorta(): View {
        val d = resources.displayMetrics.density
        fun letra(a: String) = Typeface.createFromAsset(assets, a)
        fun px(x: Int) = (x * d).toInt()
        return LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER; isClickable = true
            setPadding(px(32), px(48), px(32), px(48)); setBackgroundColor(Color.rgb(10, 10, 12))
            addView(ImageView(context).apply { setImageResource(R.drawable.ic_frente); importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO }, LinearLayout.LayoutParams(px(220), px(220)))
            addView(TextView(context).apply { text = "Jarvis trancado"; textSize = 26f; typeface = letra("rubik-700.ttf"); setTextColor(Color.rgb(242, 244, 247)); gravity = Gravity.CENTER })
            addView(TextView(context).apply { text = "Só você abre."; textSize = 16f; typeface = letra("rubik-400.ttf"); setTextColor(Color.rgb(169, 175, 186)); gravity = Gravity.CENTER; setPadding(0, px(6), 0, px(32)) })
            addView(Button(context).apply {
                text = "Abrir com a digital"; isAllCaps = false; textSize = 17f; typeface = letra("rubik-700.ttf"); setTextColor(Color.rgb(6, 32, 40)); stateListAnimator = null
                background = RippleDrawable(ColorStateList.valueOf(0x33000000), GradientDrawable().apply { setColor(Color.rgb(92, 225, 255)); cornerRadius = 18 * d }, null)
                setOnClickListener { pedirEntrada() }
            }, LinearLayout.LayoutParams(px(260), px(56)))
        }
    }

    /** Com a porta fechada a página some de verdade: nem o leitor de tela lê, nem toque passa. */
    private fun mostrarPorta() {
        val f = tranca.fechada
        if (f) window.insetsController?.hide(WindowInsets.Type.ime())
        porta.visibility = if (f) View.VISIBLE else View.GONE
        web.visibility = if (f) View.INVISIBLE else View.VISIBLE
        // nos aplicativos recentes também não aparece a conversa
        val esconde = aj.tranca && aj.pareado
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(!esconde)
        else if (esconde) window.addFlags(WindowManager.LayoutParams.FLAG_SECURE) else window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
    }

    private fun pedirEntrada() {
        if (!tranca.fechada || tranca.perguntando) return
        digital("Para abrir o Jarvis", entrada = true) { abriu() }
    }

    private fun abriu() {
        mostrarPorta()
        srv?.esconderAvisos()
        val l = aoAbrir.toList(); aoAbrir.clear(); l.forEach { it() }
        if (pediuVoz) falarQuandoLigar()
    }

    /** O que chega de fora com a porta fechada espera a digital. */
    private fun comPortaAberta(f: () -> Unit) { if (tranca.fechada) aoAbrir += f else f() }

    override fun onResume() { super.onResume(); mostrarPorta(); if (tranca.devePerguntar()) pedirEntrada() }

    override fun onStart() {
        super.onStart()
        tranca.apareceu(); mostrarPorta()
        Servico.usar(this) { s ->
            srv = s
            s.tela = { m -> runOnUiThread { mandar(m) } }
            s.visivel = true; if (!tranca.fechada) s.esconderAvisos()
            if (pronta) tudo()
            if (pediuVoz) falarQuandoLigar()
        }
    }

    override fun onStop() { tranca.sumiu(); mostrarPorta(); srv?.let { it.con.mandar(JSONObject().put("t", "vivo").put("on", false)); it.visivel = false; it.tela = null }; mandar(JSONObject().put("t", "vivo").put("fim", "")); nivel(false); super.onStop() }
    override fun onNewIntent(i: Intent) { super.onNewIntent(i); setIntent(i); tranca.abriramDeNovo(); mostrarPorta(); receber(i) }

    @Deprecated("o Android 13+ usa o mesmo caminho por baixo")
    override fun onBackPressed() { if (tranca.fechada) { moveTaskToBack(true); return }; web.evaluateJavascript("window.voltar&&voltar()") { if (it != "true") moveTaskToBack(true) } }

    // ── para a página ──
    private fun mandar(m: JSONObject) {
        if (!pronta) { guardadas += m; return }
        web.evaluateJavascript("deNativo(${JSONObject.quote(m.toString())})", null)
        if (m.optString("t") == "voz" && m.optString("e") == "estado") nivel(m.optString("estado") in setOf("ouvindo", "falando"))
    }

    private val laco = object : Runnable { override fun run() { srv?.let { web.evaluateJavascript("nivel(${it.voz.nivelAgora()})", null) }; main.postDelayed(this, 50) } }
    private fun nivel(sim: Boolean) { main.removeCallbacks(laco); if (sim) main.post(laco) }

    private fun tudo() {
        val s = srv ?: return
        mandar(JSONObject().put("t", "ajustes").put("d", s.aj.tudo()))
        if (s.aj.retrato.isNotEmpty()) mandar(JSONObject().put("t", "retrato").put("velho", !s.con.ligado).put("d", JSONObject(s.aj.retrato)))
        mandar(s.estadoLigacao()); s.mostrarFila()
        mandar(JSONObject().put("t", "voz").put("e", "estado").put("estado", s.voz.estado.name.lowercase()))
        if (s.con.ligado) s.atualizar()
        val pm = getSystemService(PowerManager::class.java)
        mandar(s.permissoes().put("t", "permissoes").put("bateria", pm.isIgnoringBatteryOptimizations(packageName))
            .put("avisos", getSystemService(android.app.NotificationManager::class.java).areNotificationsEnabled()))
    }

    // ── da página ──
    private inner class Ponte {
        @JavascriptInterface fun mandar(t: String) { val m = JSONObject(t); runOnUiThread { try { tratar(m) } catch (e: Exception) { avisar("Não deu certo: ${e.message}") } } }
    }

    private fun avisar(t: String) = mandar(JSONObject().put("t", "aviso").put("texto", t))

    private fun tratar(m: JSONObject) {
        val a = m.optString("a")
        if (a == "pronta") { pronta = true; tudo(); val g = guardadas.toList(); guardadas.clear(); g.forEach(::mandar); return }
        val s = srv ?: return
        if (tranca.fechada) return
        when (a) {
            "pedir" -> pedir(s, m.optInt("i"), m.optString("r"), m.optJSONObject("d") ?: JSONObject())
            "voz" -> when (m.optString("v")) {
                "tocar" -> comMic { s.voz.tocar() }
                "segurar" -> comMic { s.voz.comecar(segurar = true) }
                "soltar" -> s.voz.terminarFala()
                "texto" -> s.voz.comecar(texto = m.optString("texto"))
                "parar" -> s.voz.parar()
            }
            // a mão no PC e a imagem ao vivo passam direto: quem confere se a digital vale é o PC
            "mao", "vivo" -> { m.remove("a"); m.put("t", a); if (a == "mao") m.put("a", m.remove("g")); s.con.mandar(m); if (m.has("on")) tela(m.optBoolean("on")) }
            "girar" -> girar(m.optBoolean("deitado"))
            "trabalho" -> s.mandarTrabalho(m.optString("texto"), m.optString("quem"), m.optJSONArray("anexos") ?: JSONArray())
            "fila" -> s.mexerFila(m.optString("unico"), m.optBoolean("tirar"))
            "olhar" -> s.subir(m.getJSONObject("anexo")) { r ->
                if (!r.optBoolean("ok")) mandar(r.put("t", "resp").put("i", m.optInt("i")))
                else pedir(s, m.optInt("i"), "olhar", JSONObject().put("arquivo", r.optString("arquivo")).put("texto", m.optString("texto")))
            }
            "guardar" -> s.subir(m.getJSONObject("anexo")) { r ->
                if (!r.optBoolean("ok")) mandar(r.put("t", "resp").put("i", m.optInt("i")))
                else pedir(s, m.optInt("i"), "guardar", JSONObject().put("arquivo", r.optString("arquivo")))
            }
            "anexar" -> anexar(m.optString("tipo"))
            "largar" -> File(Servico.pasta(this), File(m.optString("arq")).name).delete()
            "ajuste" -> {
                val k = m.optString("k"); val v = m.get("v")
                if (k == "tranca" && v == true && !temSenha) avisar("Coloque uma senha ou digital no celular primeiro. Aí eu consigo trancar o app.")
                else if (k == "tranca" && v != true && temSenha) digital("Abrir o Jarvis sem a digital") { s.mudarAjuste(k, false); tranca.mudouAjuste(); mostrarPorta() }
                else { s.mudarAjuste(k, v); if (k == "tranca") mostrarPorta() }
            }
            "ler_qr" -> lerQr()
            "parear" -> parear(m.optString("link"))
            "esquecer" -> digital("Desligar este celular do PC") { s.esquecer() }
            "abrir_link" -> abrir(m.optString("url"))
            "entrega" -> entrega(s, m.optString("tarefa"), m.optString("o"))
            "vibrar" -> s.vibrar(m.optLong("ms", 15).coerceIn(5, 60))
            "copiar" -> getSystemService(android.content.ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("Jarvis", m.optString("texto")))
            "permissao" -> when (m.optString("qual")) {
                "camera" -> liberar(Manifest.permission.CAMERA)
                "contatos" -> liberar(Manifest.permission.READ_CONTACTS, Manifest.permission.CALL_PHONE)
                "lugar" -> liberar(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)
                "agenda" -> liberar(Manifest.permission.READ_CALENDAR, Manifest.permission.WRITE_CALENDAR)
                "fotos" -> liberar(*Galeria.PERMISSOES)
                "silencio" -> startActivity(Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS))
                "abrir" -> startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
                "recados" -> startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
                "tela" -> startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
                "bateria" -> @SuppressLint("BatteryLife") { startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName"))) }
                "assistente" -> startActivity(Intent(Settings.ACTION_VOICE_INPUT_SETTINGS))
                else -> startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
            }
        }
    }

    /** Vendo o PC, a tela não apaga. */
    private fun tela(acesa: Boolean) = if (acesa) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

    @SuppressLint("SourceLockedOrientationActivity")
    private fun girar(deitado: Boolean) {
        requestedOrientation = if (deitado) ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE else ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        window.insetsController?.run {
            systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            if (deitado) hide(WindowInsets.Type.systemBars()) else show(WindowInsets.Type.systemBars())
        }
    }

    /** A página pede; quem decide se precisa da digital é aqui, pelo que o PC mandou. */
    private fun pedir(s: Servico, i: Int, r: String, d: JSONObject) {
        d.remove("digital")
        val volta = { x: JSONObject -> mandar(x.put("t", "resp").put("i", i)) }
        val p = s.pedidos[d.optString("id")]
        val precisa = r == "liberar" || (r == "aprovar" && d.optBoolean("sim") && p?.optString("tipo") in setOf("senha", "pagar")) ||
            (r == "cofre" && d.optString("acao") == "nivel" && d.optString("nivel") != "perguntar")
        if (!precisa) return s.con.pedir(r, d, volta)
        digital(if (r == "liberar") "Mexer no PC e ver a webcam por 30 minutos" else p?.optString("titulo") ?: "Mudar quando o Jarvis pode usar esta senha", { volta(JSONObject().put("ok", false).put("erro", "Sem a digital eu não libero.")) }) {
            s.con.pedir(r, d.put("digital", true), volta)
        }
    }

    private fun digital(titulo: String, nao: () -> Unit = {}, entrada: Boolean = false, sim: () -> Unit) {
        tranca.perguntou()
        BiometricPrompt.Builder(this).setTitle(if (entrada) "Jarvis trancado" else "Confirmar que é você").setSubtitle(titulo.take(120))
            .setAllowedAuthenticators(BIOMETRIC_STRONG or DEVICE_CREDENTIAL).build()
            .authenticate(CancellationSignal(), mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
                override fun onAuthenticationSucceeded(r: BiometricPrompt.AuthenticationResult?) { tranca.respondeu(true, entrada); mostrarPorta(); sim() }
                override fun onAuthenticationError(c: Int, t: CharSequence?) {
                    tranca.respondeu(false, entrada); mostrarPorta()
                    if (c == BiometricPrompt.BIOMETRIC_ERROR_NO_DEVICE_CREDENTIAL) avisar("Coloque uma senha ou digital no celular para liberar isso.")
                    nao()
                }
            })
    }

    private fun abrir(u: String) {
        val x = Uri.parse(u)
        if (x.scheme != "https" && x.scheme != "http") return avisar("Esse endereço não abre no celular.")
        try { startActivity(Intent(Intent.ACTION_VIEW, x)) } catch (_: Exception) { avisar("Não achei um navegador.") }
    }

    private fun entrega(s: Servico, tarefa: String, o: String) = s.con.pedir("arquivo", JSONObject().put("tarefa", tarefa).put("o", o)) { r ->
        val d = r.optJSONObject("d") ?: return@pedir avisar(r.optString("erro"))
        val u = s.aj.url + d.optString("caminho")
        if (o == "previa") return@pedir abrir(u)
        val nome = d.optString("nome")
        s.baixar(d.optString("caminho"), nome)
        avisar("Baixando para a pasta Downloads, em Jarvis.")
    }

    // ── entrar no app: atalhos, compartilhar, QR, assistente ──
    private fun receber(i: Intent) {
        when (i.action) {
            "app.jarvis.ilha.FALAR", Intent.ACTION_ASSIST, Intent.ACTION_VOICE_COMMAND -> { pediuVoz = true; if (srv != null) falarQuandoLigar() }
            "app.jarvis.ilha.NOVO" -> ir("novo", "")
            "app.jarvis.ilha.PC" -> ir("pc", "")
            "app.jarvis.ilha.IR" -> ir(i.getStringExtra("aba") ?: "", i.getStringExtra("tarefa") ?: "")
            Intent.ACTION_VIEW -> i.dataString?.let { l -> comPortaAberta { Servico.usar(this) { parear(l) } } }
            Intent.ACTION_SEND, Intent.ACTION_SEND_MULTIPLE -> compartilhou(i)
            Intent.ACTION_MAIN -> if (Ajustes(this).abreOuvindo) { pediuVoz = true; if (srv != null) falarQuandoLigar() }
        }
        i.action = "visto"      // girar ou voltar não repete a ação
    }

    private fun ir(aba: String, tarefa: String) = mandar(JSONObject().put("t", "ir").put("aba", aba).put("tarefa", tarefa))

    /** Se ainda não ligou no PC, a própria voz espera a ligação e começa. */
    private fun falarQuandoLigar() {
        val s = srv ?: return
        if (tranca.fechada) return          // começa sozinho assim que a digital abrir
        pediuVoz = false
        if (s.aj.pareado && !s.voz.ativa) comMic { s.voz.comecar() }
    }

    @Suppress("DEPRECATION")
    private fun compartilhou(i: Intent) {
        val texto = listOfNotNull(i.getStringExtra(Intent.EXTRA_SUBJECT), i.getStringExtra(Intent.EXTRA_TEXT)).distinct().joinToString("\n")
        val us = if (i.action == Intent.ACTION_SEND_MULTIPLE) i.getParcelableArrayListExtra<Uri>(Intent.EXTRA_STREAM).orEmpty() else listOfNotNull(i.getParcelableExtra<Uri>(Intent.EXTRA_STREAM))
        mandar(JSONObject().put("t", "compartilhou").put("texto", texto))
        guardar(us.take(6))
    }

    private fun parear(link: String) {
        // o QR do PC é o endereço da página que baixa o app, com o código depois do #; lido por aqui, vira o mesmo link de parear
        val lido = Uri.parse(link.trim())
        val u = if (lido.scheme == "https" && lido.path == "/baixar") Uri.parse("jarvisilha://parear?${lido.encodedFragment.orEmpty()}&u=${lido.host}") else lido
        val id = u.getQueryParameter("i").orEmpty()
        val chave = try { Cripto.deB64(u.getQueryParameter("k").orEmpty()) } catch (_: Exception) { ByteArray(0) }
        val url = u.getQueryParameter("u")?.let { "https://$it" }?.takeIf(Cripto::enderecoCerto).orEmpty()
        if (u.scheme != "jarvisilha" || !Regex("[0-9a-f]{12}").matches(id) || chave.size != 32) return avisar("Esse código não é do Jarvis. Leia o QR da página Celular, no Jarvis do PC.")
        val s = srv ?: Servico.vivo ?: return
        // um link de fora poderia trocar o PC deste celular: só depois da digital
        if (s.aj.pareado) digital("Trocar o PC deste celular") { s.parear(id, chave, url) } else s.parear(id, chave, url)
    }

    private fun lerQr() {
        tranca.passear()
        GmsBarcodeScanning.getClient(this, GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).enableAutoZoom().build())
            .startScan().addOnCompleteListener { tranca.voltou() }.addOnSuccessListener { parear(it.rawValue.orEmpty()) }
            .addOnFailureListener { avisar("O leitor não abriu. Copie o código no PC e cole aqui.") }
    }

    // ── fotos e arquivos ──
    private fun anexar(tipo: String) {
        when (tipo) {
            "camera" -> if (srv?.tem(Manifest.permission.CAMERA) != true) liberar(Manifest.permission.CAMERA) else {
                fotoCamera = UUID.randomUUID().toString().take(8) + "-foto.jpg"
                val u = Uri.parse("content://app.jarvis.ilha.fotos/$fotoCamera")
                val i = Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, u).addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION)
                i.clipData = ClipData.newRawUri("", u)
                try { tranca.passear(); startActivityForResult(i, 2) } catch (_: Exception) { tranca.voltou(); avisar("Não achei a câmera.") }
            }
            "foto" -> escolher(if (Build.VERSION.SDK_INT >= 33) Intent(MediaStore.ACTION_PICK_IMAGES).putExtra(MediaStore.EXTRA_PICK_IMAGES_MAX, 6)
                else Intent(Intent.ACTION_GET_CONTENT).setType("image/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true), 3)
            else -> escolher(Intent(Intent.ACTION_GET_CONTENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true), 3)
        }
    }

    private fun escolher(i: Intent, cod: Int) = try { tranca.passear(); startActivityForResult(i, cod) } catch (_: Exception) { tranca.voltou(); avisar("Não achei onde escolher o arquivo.") }

    @Deprecated("simples e sem biblioteca")
    override fun onActivityResult(cod: Int, r: Int, d: Intent?) {
        tranca.voltou()
        if (r != RESULT_OK) return
        if (cod == 2) { val f = File(Servico.pasta(this), fotoCamera); if (f.length() > 0) anexou(f, "foto.jpg") }
        if (cod == 3) guardar(d?.clipData?.let { c -> (0 until c.itemCount).map { c.getItemAt(it).uri } } ?: listOfNotNull(d?.data))
    }

    /** Copia para dentro do app na hora: a permissão do arquivo compartilhado vale pouco tempo. */
    private fun guardar(us: List<Uri>) {
        for (u in us) if (u.scheme == "content") Thread {
            try {
                var nome = "arquivo"; 
                contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) nome = it.getString(0) ?: nome }
                nome = File(nome).name.takeLast(80)
                val f = File(Servico.pasta(this), UUID.randomUUID().toString().take(8) + "-" + nome)
                var n = 0L
                contentResolver.openInputStream(u)!!.use { e -> f.outputStream().use { s -> val b = ByteArray(65536); while (true) { val k = e.read(b); if (k < 0) break; n += k; if (n > 60L shl 20) throw IllegalArgumentException("O arquivo passa de 60 MB."); s.write(b, 0, k) } } }
                runOnUiThread { anexou(f, nome) }
            } catch (e: Exception) { runOnUiThread { avisar(if (e is IllegalArgumentException) e.message!! else "Não consegui ler esse arquivo.") } }
        }.start()
    }

    private fun anexou(f: File, nome: String) = Thread {
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }; BitmapFactory.decodeFile(f.path, o)
        var mini = ""
        if (o.outWidth > 0) {
            val b = BitmapFactory.decodeFile(f.path, BitmapFactory.Options().apply { inSampleSize = maxOf(1, minOf(o.outWidth, o.outHeight) / 180) })
            if (b != null) mini = "data:image/jpeg;base64," + java.util.Base64.getEncoder().encodeToString(ByteArrayOutputStream().also { b.compress(Bitmap.CompressFormat.JPEG, 70, it) }.toByteArray())
        }
        runOnUiThread { mandar(JSONObject().put("t", "anexou").put("anexo", JSONObject().put("arq", f.name).put("nome", nome).put("mini", mini))) }
    }.start()

    // ── permissões ──
    private fun temMic() = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
    private var depoisDoMic: (() -> Unit)? = null

    private fun comMic(f: () -> Unit) {
        if (temMic()) { srv?.visivel = true; return f() }
        depoisDoMic = f; requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 5)
    }

    /** Pede na hora; se o Android não mostra mais a pergunta, abre a página do app. */
    private fun liberar(vararg p: String) {
        val falta = p.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (falta.isEmpty()) return tudo()
        val ja = getSharedPreferences("pedidas", MODE_PRIVATE)
        if (ja.getBoolean(falta[0], false) && !shouldShowRequestPermissionRationale(falta[0]))
            startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
        else { ja.edit().putBoolean(falta[0], true).apply(); requestPermissions(falta.toTypedArray(), 6) }
    }

    private fun pedirPermissoes() {
        val l = buildList {
            add(Manifest.permission.RECORD_AUDIO)
            if (Build.VERSION.SDK_INT >= 31) add(Manifest.permission.BLUETOOTH_CONNECT)
            if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
        }.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (l.isNotEmpty()) requestPermissions(l.toTypedArray(), 4)
    }

    override fun onRequestPermissionsResult(c: Int, p: Array<out String>, r: IntArray) {
        srv?.visivel = true; if (pronta) tudo()
        srv?.contarSobre()
        val f = depoisDoMic; depoisDoMic = null
        if (c == 5) { if (temMic()) f?.invoke() else avisar("Sem o microfone eu não ouço. Libere nas permissões do app.") }
    }

    private companion object { const val CASA = "app.ilha.local" }
}

package app.jarvis.ilha

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.Image
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Bundle
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.os.SystemClock
import org.json.JSONObject
import java.io.ByteArrayOutputStream

/** Quanto apertar a imagem: internet ruim perde nitidez, nunca junta atraso. Sem nada do Android, para dar para testar. */
class Ritmo {
    var q = 60; private set
    var escala = 1f; private set
    fun chegou(ms: Long) {
        if (ms > 450) { q = maxOf(34, q - 8); if (q <= 42) escala = maxOf(.5f, escala - .1f) }
        else if (ms < 160) { if (escala < 1f) escala = minOf(1f, escala + .05f) else q = minOf(72, q + 2) }
    }
    companion object {
        /** O tamanho da imagem: o lado menor vira "largura", sempre par. */
        fun tamanho(w: Int, h: Int, largura: Int): Pair<Int, Int> {
            val f = minOf(1f, largura.coerceIn(360, 1440) / minOf(w, h).toFloat())
            return (w * f).toInt() / 2 * 2 to (h * f).toInt() / 2 * 2
        }
    }
}

/**
 * A tela deste celular ao vivo no PC, pela projeção de tela do Android. O Android pergunta antes (Mostrar.kt) e mostra o aviso
 * de tela compartilhada o tempo todo. O próximo quadro só sai quando o PC confirma o anterior; tela parada não gasta internet.
 */
class Espelho(private val srv: Servico, private val con: Conexao) {
    private val main = Handler(Looper.getMainLooper())
    private var fio: HandlerThread? = null
    private var mao: Handler? = null
    private var proj: MediaProjection? = null
    private var visor: VirtualDisplay? = null
    private var leitor: ImageReader? = null
    private var guardada: Image? = null
    private var largura = 720
    private var w = 0; private var h = 0
    private var n = 0; private var saiu = 0L; private var esperando = false
    private var ritmo = Ritmo()
    val ligado get() = proj != null

    /** Na thread principal. */
    fun recado(m: JSONObject) {
        if (m.has("ok")) { mao?.post { if (m.optInt("ok") == n && esperando) { esperando = false; ritmo.chegou(SystemClock.elapsedRealtime() - saiu); mandar() } }; return }
        if (!m.optBoolean("on")) return parar()
        largura = m.optInt("largura", 720)
        main.removeCallbacks(cansou)
        if (ligado) { contar("aovivo"); mao?.post { esperando = false; mandar() }; return }      // a ligação caiu e voltou: não pergunta de novo
        contar("pedindo"); srv.pedirTela()
    }

    /** A ligação caiu: espera um minuto ela voltar antes de parar de mostrar. */
    fun caiu() { if (ligado) { main.removeCallbacks(cansou); main.postDelayed(cansou, 60_000) } }
    private val cansou = Runnable { parar() }

    fun negou() = contar("negou")

    fun comecar(codigo: Int, dado: Intent) {
        if (ligado) return
        val p = try { srv.getSystemService(MediaProjectionManager::class.java).getMediaProjection(codigo, dado) } catch (_: Exception) { null } ?: return negou()
        proj = p; ritmo = Ritmo(); esperando = false
        val f = HandlerThread("espelho").also { it.start() }; fio = f
        val m = Handler(f.looper); mao = m
        p.registerCallback(object : MediaProjection.Callback() {
            override fun onStop() { if (proj === p) { parar(); contar("parou") } }
            override fun onCapturedContentResize(larg: Int, alt: Int) { m.post { if (proj === p) medir(larg, alt) } }
        }, main)
        m.post {
            try { val b = tela(srv); medir(b.first, b.second) } catch (_: Exception) { main.post { parar(); contar("parou") } }
        }
        srv.getSystemService(DisplayManager::class.java).registerDisplayListener(giros, m)
    }

    private val giros = object : DisplayManager.DisplayListener {
        override fun onDisplayAdded(id: Int) {}
        override fun onDisplayRemoved(id: Int) {}
        override fun onDisplayChanged(id: Int) { if (id == 0 && ligado) try { tela(srv).let { medir(it.first, it.second) } } catch (_: Exception) {} }
    }

    /** Começa, ou acerta o tamanho quando o celular vira. O visor é um só: o Android 14 não deixa criar outro com o mesmo sim. */
    private fun medir(tw: Int, th: Int) {
        val (nw, nh) = Ritmo.tamanho(tw, th, largura)
        if (nw < 2 || nh < 2 || (nw == w && nh == h && visor != null)) return
        w = nw; h = nh
        guardada?.close(); guardada = null
        val velho = leitor
        val l = ImageReader.newInstance(w, h, PixelFormat.RGBA_8888, 3); leitor = l
        l.setOnImageAvailableListener({ r ->
            if (r === leitor) { val i = try { r.acquireLatestImage() } catch (_: Exception) { null }; if (i != null) { guardada?.close(); guardada = i; mandar() } }
        }, mao)
        val dpi = srv.resources.displayMetrics.densityDpi
        val v = visor
        if (v == null) visor = proj?.createVirtualDisplay("Jarvis no PC", w, h, dpi, DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, l.surface, null, null)
        else { v.resize(w, h, dpi); v.surface = l.surface }
        velho?.close()
        contar("aovivo", JSONObject().put("w", tw).put("h", th))
    }

    private var ultimo = 0L
    private fun mandar() {
        val i = guardada ?: return
        if (esperando && SystemClock.elapsedRealtime() - saiu < 4000) return
        val falta = 66 - (SystemClock.elapsedRealtime() - ultimo)
        if (falta > 0) { mao?.removeCallbacks(logo); mao?.postDelayed(logo, falta); return }
        guardada = null; ultimo = SystemClock.elapsedRealtime()
        val b = try { jpeg(i) } catch (_: Exception) { null } finally { i.close() }
        if (b == null) return
        n = (n + 1) and 255; saiu = SystemClock.elapsedRealtime()
        esperando = con.bytes(byteArrayOf(6, n.toByte()) + b)
    }
    private val logo = Runnable { mandar() }

    private fun jpeg(i: Image): ByteArray {
        val p = i.planes[0]; val largo = p.rowStride / p.pixelStride
        var b = Bitmap.createBitmap(largo, i.height, Bitmap.Config.ARGB_8888).apply { copyPixelsFromBuffer(p.buffer) }
        if (largo != i.width || ritmo.escala < 1f) {
            val c = Bitmap.createBitmap(b, 0, 0, i.width, i.height, android.graphics.Matrix().apply { setScale(ritmo.escala, ritmo.escala) }, true)
            if (c !== b) { b.recycle(); b = c }
        }
        return ByteArrayOutputStream(120_000).also { b.compress(Bitmap.CompressFormat.JPEG, ritmo.q, it); b.recycle() }.toByteArray()
    }

    /** Pararam aqui no celular: sem contar, a janela do PC ficava com o último quadro parado. */
    fun pararDaqui() { if (ligado) { parar(); contar("parou") } }

    fun parar() {
        main.removeCallbacks(cansou)
        val p = proj ?: return
        proj = null
        srv.getSystemService(DisplayManager::class.java).unregisterDisplayListener(giros)
        val m = mao; val f = fio; mao = null; fio = null
        m?.post { visor?.release(); visor = null; guardada?.close(); guardada = null; leitor?.close(); leitor = null; w = 0; h = 0; f?.quitSafely() }
        try { p.stop() } catch (_: Exception) {}
        srv.mudouEspelho()
    }

    private fun contar(e: String, d: JSONObject = JSONObject()) { con.mandar(d.put("t", "espelho").put("e", e)) }

    companion object {
        /** O tamanho da tela inteira, do jeito que ela está virada agora. */
        fun tela(ctx: Context): Pair<Int, Int> {
            val d = ctx.getSystemService(DisplayManager::class.java).getDisplay(0)
            val p = android.graphics.Point(); @Suppress("DEPRECATION") d.getRealSize(p)
            return p.x to p.y
        }
    }
}

/** Uma janela invisível que só faz a pergunta do Android: "deixar mostrar a tela?". */
class Mostrar : Activity() {
    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        if (b != null) return
        // no Android 14+ dá para escolher um app só; aqui o PC mexe no celular todo, então já pede a tela inteira
        val g = getSystemService(MediaProjectionManager::class.java)
        val i = if (android.os.Build.VERSION.SDK_INT >= 34) g.createScreenCaptureIntent(android.media.projection.MediaProjectionConfig.createConfigForDefaultDisplay()) else g.createScreenCaptureIntent()
        try { startActivityForResult(i, 9) } catch (_: Exception) { Servico.vivo?.respondeuTela(RESULT_CANCELED, null); finish() }
    }

    @Deprecated("simples e sem biblioteca")
    override fun onActivityResult(c: Int, r: Int, d: Intent?) { Servico.vivo?.respondeuTela(r, d); finish() }
}

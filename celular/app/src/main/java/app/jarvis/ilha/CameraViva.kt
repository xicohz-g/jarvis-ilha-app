package app.jarvis.ilha

import android.annotation.SuppressLint
import android.graphics.ImageFormat
import android.graphics.Rect
import android.graphics.YuvImage
import android.hardware.camera2.CameraCaptureSession
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraDevice
import android.hardware.camera2.CameraManager
import android.hardware.camera2.CaptureRequest
import android.media.Image
import android.media.ImageReader
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.view.OrientationEventListener
import android.view.Surface
import org.json.JSONObject
import java.io.ByteArrayOutputStream

/** Contas da imagem, sem nada do Android, para dar para testar. */
object Giro {
    /** Para que lado o celular está virado (0, 90, 180, 270). Só muda quando passa bem da metade: não fica pulando na diagonal. */
    fun lado(atual: Int, graus: Int): Int {
        val longe = Math.abs(((graus - atual + 540) % 360) - 180)
        return if (longe < 60) atual else ((graus + 45) / 90 * 90) % 360
    }

    fun total(sensor: Int, lado: Int, frente: Boolean): Int = (sensor + (if (frente) -lado else lado) + 360) % 360

    fun tamanho(w: Int, h: Int, graus: Int, passo: Int): Pair<Int, Int> {
        val a = w / passo / 2 * 2; val b = h / passo / 2 * 2
        return if (graus % 180 == 0) a to b else b to a
    }

    /** Da câmera (YUV em três planos) para NV21 já em pé; passo 2 = metade do tamanho. */
    fun nv21(y: ByteArray, yLinha: Int, u: ByteArray, v: ByteArray, uvLinha: Int, uvPasso: Int, w: Int, h: Int, graus: Int, passo: Int, out: ByteArray) {
        val (ow, oh) = tamanho(w, h, graus, passo)
        girar(ow, oh, graus, passo, yLinha * passo) { de, anda, linha -> var s = de; var o = linha * ow; repeat(ow) { out[o++] = y[s]; s += anda } }
        val base = ow * oh
        girar(ow / 2, oh / 2, graus, uvPasso * passo, uvLinha * passo) { de, anda, linha -> var s = de; var o = base + linha * ow; repeat(ow / 2) { out[o++] = v[s]; out[o++] = u[s]; s += anda } }
    }

    /** Para cada linha da saída: onde começa na entrada e quanto anda a cada ponto. */
    private inline fun girar(ow: Int, oh: Int, graus: Int, dx: Int, dy: Int, linha: (Int, Int, Int) -> Unit) {
        val sw = if (graus % 180 == 0) ow else oh; val sh = if (graus % 180 == 0) oh else ow
        for (r in 0 until oh) when (graus) {
            90 -> linha((sh - 1) * dy + r * dx, -dy, r)
            180 -> linha((sh - 1 - r) * dy + (sw - 1) * dx, -dx, r)
            270 -> linha((sw - 1 - r) * dx, dy, r)
            else -> linha(r * dy, dx, r)
        }
    }
}

/** Quantos quadros podem estar no caminho: até três na internet boa (movimento liso), um só na ruim (nunca junta atraso). */
class Fluxo {
    private val saiu = LinkedHashMap<Int, Long>()
    private var ultimo = -1000L
    var max = 2; private set
    fun pode(t: Long): Boolean { saiu.values.removeAll { t - it > 4000 }; return saiu.size < max && t - ultimo >= 45 }
    fun foi(n: Int, t: Long) { saiu[n] = t; ultimo = t }
    /** Quanto demorou; os que saíram antes dele também já chegaram. */
    fun chegou(n: Int, t: Long): Long? {
        val ms = t - (saiu[n] ?: return null)
        for (k in saiu.keys.toList()) { saiu.remove(k); if (k == n) break }
        max = if (ms > 600) 1 else if (ms < 300) 3 else max
        return ms
    }
    fun zerar() { saiu.clear(); max = 2 }
}

/**
 * A câmera deste celular ao vivo no PC, de trás ou da frente. A imagem sai sempre em pé, mesmo virando o celular, e segue com a tela
 * apagada. O aviso fixo diz que está mostrando e tem o botão de parar. Tudo da câmera acontece na thread dela ("camera-viva").
 */
class CameraViva(private val srv: Servico, private val con: Conexao) {
    private val cm = srv.getSystemService(CameraManager::class.java)
    private val main = Handler(Looper.getMainLooper())
    private var fio: HandlerThread? = null
    @Volatile private var mao: Handler? = null
    private var trava: PowerManager.WakeLock? = null
    @Volatile var ligada = false; private set
    @Volatile var frente = false; private set
    @Volatile private var luz = false
    @Volatile private var lado = 0

    // daqui para baixo, só na thread da câmera
    private var vez = 0
    private var cam: CameraDevice? = null
    private var sessao: CameraCaptureSession? = null
    private var pedido: CaptureRequest.Builder? = null
    private var leitor: ImageReader? = null
    private var sensor = 90
    private var temLuz = false
    private var contou = false
    private var n = 0
    private val fluxo = Fluxo()
    private var ritmo = Ritmo()
    private var foto: ((ByteArray?) -> Unit)? = null
    private var y = ByteArray(0); private var u = ByteArray(0); private var v = ByteArray(0); private var nv = ByteArray(0)

    private val gira = object : OrientationEventListener(srv) {
        override fun onOrientationChanged(g: Int) { if (g != ORIENTATION_UNKNOWN) lado = Giro.lado(lado, g) }      // deitado na mesa: fica como estava
    }

    /** Na thread principal. */
    fun recado(m: JSONObject) {
        if (m.has("ok")) { mao?.post { fluxo.chegou(m.optInt("ok"), SystemClock.elapsedRealtime())?.let { ritmo.chegou(it) } }; return }
        if (!m.optBoolean("on")) return parar()
        main.removeCallbacks(cansou)
        val f = m.optBoolean("frente")
        luz = m.optBoolean("luz") && !f
        if (ligada) {
            if (f != frente) { frente = f; mao?.post { abrir() } }
            else mao?.post { fluxo.zerar(); contou = false; acender() }        // a ligação voltou, ou mudou só a luz
            return
        }
        frente = f; ligada = true; lado = 0
        val t = HandlerThread("camera-viva").also { it.start() }; fio = t
        val h = Handler(t.looper); mao = h
        if (gira.canDetectOrientation()) gira.enable()
        trava = srv.getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "ilha:camera").also { it.acquire(2 * 3600_000L) }
        srv.vibrar(40); srv.mudouCamera()
        h.post { ritmo = Ritmo(); fluxo.zerar(); abrir() }
    }

    /** A ligação caiu: espera um minuto ela voltar antes de fechar a câmera. */
    fun caiu() { if (ligada) { main.removeCallbacks(cansou); main.postDelayed(cansou, 60_000) } }
    private val cansou = Runnable { parar() }

    /** Pararam aqui no celular: o PC precisa saber. */
    fun pararDaqui() { if (ligada) { parar(); contar("parou") } }

    fun parar() {
        main.removeCallbacks(cansou)
        if (!ligada) return
        ligada = false; luz = false; gira.disable()
        val f = fio; mao?.post { fechar(); foto?.invoke(null); foto = null; f?.quitSafely() }
        mao = null; fio = null
        trava?.let { if (it.isHeld) it.release() }; trava = null
        srv.mudouCamera()
    }

    fun iluminar(sim: Boolean): Boolean { if (!ligada || frente) return false; luz = sim; mao?.post { acender() }; return true }

    /** "Olha isso" com a câmera já aberta: o próximo quadro sai caprichado, sem fechar nada. */
    fun fotografar(pronto: (ByteArray?) -> Unit) {
        val h = mao ?: return pronto(null)
        h.post { foto?.invoke(null); foto = pronto; h.postDelayed({ if (foto === pronto) { foto = null; pronto(null) } }, 2500) }
    }

    /** Solta a câmera um instante para a foto do outro lado, e volta. */
    fun emprestar(usar: (volta: () -> Unit) -> Unit) {
        val h = mao ?: return usar {}
        h.post { fechar(); usar { h.post { if (ligada) abrir() } } }
    }

    private fun falhou(texto: String) { main.post { if (ligada) { parar(); contar("naodeu", JSONObject().put("texto", texto)) } } }

    private fun fechar() {
        vez++
        try { cam?.close() } catch (_: Exception) {}
        try { leitor?.close() } catch (_: Exception) {}
        cam = null; sessao = null; pedido = null; leitor = null
    }

    @SuppressLint("MissingPermission")
    private fun abrir() {
        fechar(); contou = false; fluxo.zerar()
        val h = mao ?: return; val g = vez
        try {
            val face = if (frente) CameraCharacteristics.LENS_FACING_FRONT else CameraCharacteristics.LENS_FACING_BACK
            val id = cm.cameraIdList.firstOrNull { cm.getCameraCharacteristics(it).get(CameraCharacteristics.LENS_FACING) == face } ?: return falhou("Este celular não tem essa câmera.")
            val car = cm.getCameraCharacteristics(id)
            sensor = car.get(CameraCharacteristics.SENSOR_ORIENTATION) ?: 90
            temLuz = car.get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true
            val tams = car.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP)!!.getOutputSizes(ImageFormat.YUV_420_888)
            val t = tams.filter { maxOf(it.width, it.height) <= 1280 }.maxByOrNull { it.width * it.height } ?: tams.minByOrNull { it.width * it.height }!!
            val focos = car.get(CameraCharacteristics.CONTROL_AF_AVAILABLE_MODES) ?: IntArray(0)
            val l = ImageReader.newInstance(t.width, t.height, ImageFormat.YUV_420_888, 3); leitor = l
            l.setOnImageAvailableListener({ r -> val i = try { r.acquireLatestImage() } catch (_: Exception) { null }; if (i != null) try { if (g == vez) quadro(i) } catch (_: Exception) {} finally { i.close() } }, h)
            h.postDelayed({ if (g == vez && !contou) falhou("A câmera não mandou imagem.") }, 7000)
            cm.openCamera(id, object : CameraDevice.StateCallback() {
                override fun onOpened(c: CameraDevice) {
                    if (g != vez) return c.close()
                    cam = c
                    try {
                        @Suppress("DEPRECATION")
                        c.createCaptureSession(listOf<Surface>(l.surface), object : CameraCaptureSession.StateCallback() {
                            override fun onConfigured(s: CameraCaptureSession) {
                                if (g != vez) return
                                try {
                                    sessao = s
                                    pedido = c.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW).apply {
                                        addTarget(l.surface)
                                        if (CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_VIDEO in focos) set(CaptureRequest.CONTROL_AF_MODE, CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_VIDEO)
                                    }
                                    acender()
                                } catch (_: Exception) { falhou("A câmera não abriu.") }
                            }
                            override fun onConfigureFailed(s: CameraCaptureSession) { if (g == vez) falhou("A câmera não abriu.") }
                        }, h)
                    } catch (_: Exception) { falhou("A câmera não abriu.") }
                }
                override fun onDisconnected(c: CameraDevice) { c.close(); if (g == vez) falhou("Outro app do celular abriu a câmera.") }
                override fun onError(c: CameraDevice, e: Int) { c.close(); if (g == vez) falhou("A câmera não abriu. Outro app pode estar usando.") }
            }, h)
        } catch (_: Exception) { falhou("A câmera não abriu. Abra o app do Jarvis no celular e tente de novo.") }
    }

    private fun acender() {
        val p = pedido ?: return
        p.set(CaptureRequest.FLASH_MODE, if (luz && temLuz) CaptureRequest.FLASH_MODE_TORCH else CaptureRequest.FLASH_MODE_OFF)
        try { sessao?.setRepeatingRequest(p.build(), null, mao) } catch (_: Exception) {}
    }

    private fun quadro(i: Image) {
        val agora = SystemClock.elapsedRealtime()
        val querem = foto
        if (querem == null && !fluxo.pode(agora)) return
        val graus = Giro.total(sensor, lado, frente)
        if (!contou) { contou = true; contar("aovivo", JSONObject().put("frente", frente).put("luz", luz && temLuz).put("temluz", temLuz)) }
        if (querem != null) { foto = null; querem(jpeg(i, graus, 1, 90)) }
        if (!fluxo.pode(agora)) return
        val b = jpeg(i, graus, if (ritmo.escala < .75f) 2 else 1, ritmo.q)
        n = (n + 1) and 255
        if (con.bytes(byteArrayOf(7, n.toByte()) + b)) fluxo.foi(n, agora)
    }

    private fun jpeg(i: Image, graus: Int, passo: Int, q: Int): ByteArray {
        y = plano(i, 0, y); u = plano(i, 1, u); v = plano(i, 2, v)
        val (w, h) = Giro.tamanho(i.width, i.height, graus, passo)
        if (nv.size != w * h * 3 / 2) nv = ByteArray(w * h * 3 / 2)
        Giro.nv21(y, i.planes[0].rowStride, u, v, i.planes[1].rowStride, i.planes[1].pixelStride, i.width, i.height, graus, passo, nv)
        return ByteArrayOutputStream(120_000).also { YuvImage(nv, ImageFormat.NV21, w, h, null).compressToJpeg(Rect(0, 0, w, h), q, it) }.toByteArray()
    }

    private fun plano(i: Image, k: Int, velho: ByteArray): ByteArray {
        val b = i.planes[k].buffer.duplicate(); b.rewind()
        val a = if (velho.size == b.remaining()) velho else ByteArray(b.remaining())
        b.get(a); return a
    }

    private fun contar(e: String, d: JSONObject = JSONObject()) { con.mandar(d.put("t", "camera").put("e", e)) }
}

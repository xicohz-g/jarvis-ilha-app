package app.jarvis.ilha

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageFormat
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.hardware.camera2.CameraCaptureSession
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraDevice
import android.hardware.camera2.CameraManager
import android.hardware.camera2.CaptureRequest
import android.hardware.camera2.CaptureResult
import android.hardware.camera2.TotalCaptureResult
import android.media.ExifInterface
import android.media.ImageReader
import android.os.Handler
import android.os.HandlerThread
import android.os.SystemClock
import android.util.Log
import android.util.Size
import android.view.Surface
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream

/**
 * Uma foto sem tela, da câmera de trás ou da frente: abre, espera a luz e o foco acertarem
 * (no máximo 1,7 s), tira e fecha. Devolve um JPEG de até 1280 px (cabe no 4G e dá para ler texto).
 * Funciona com a tela apagada porque roda dentro do serviço de primeiro plano.
 */
class Olho(private val ctx: Context) {
    private val cm = ctx.getSystemService(CameraManager::class.java)
    @Volatile private var ocupado = false

    @SuppressLint("MissingPermission")
    fun foto(frente: Boolean = false, pronto: (ByteArray?) -> Unit) {
        if (ocupado) { pronto(null); return }
        ocupado = true
        val th = HandlerThread("olho").apply { start() }
        val h = Handler(th.looper)
        var cam: CameraDevice? = null
        var leitor: ImageReader? = null
        var tex: SurfaceTexture? = null
        var terminou = false

        fun fim(jpg: ByteArray?) {
            if (terminou) return
            terminou = true
            try { cam?.close() } catch (_: Exception) {}
            try { leitor?.close() } catch (_: Exception) {}
            try { tex?.release() } catch (_: Exception) {}
            th.quitSafely()
            ocupado = false
            pronto(jpg?.let { reduzir(it) })
        }
        h.postDelayed({ Log.w(TAG, "câmera demorou demais"); fim(null) }, 6000)

        try {
            val lado = if (frente) CameraCharacteristics.LENS_FACING_FRONT else CameraCharacteristics.LENS_FACING_BACK
            val id = cm.cameraIdList.firstOrNull {
                cm.getCameraCharacteristics(it).get(CameraCharacteristics.LENS_FACING) == lado
            } ?: cm.cameraIdList.firstOrNull() ?: run { fim(null); return }
            val car = cm.getCameraCharacteristics(id)
            val mapa = car.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP)!!
            val tamanho = escolher(mapa.getOutputSizes(ImageFormat.JPEG))
            val giro = car.get(CameraCharacteristics.SENSOR_ORIENTATION) ?: 90
            // sem isto, "foco parado" no comecinho contava como pronto e a foto saía borrada
            val focaSozinha = car.get(CameraCharacteristics.CONTROL_AF_AVAILABLE_MODES)?.contains(CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE) == true
            val previa = escolher(mapa.getOutputSizes(SurfaceTexture::class.java), 640)

            leitor = ImageReader.newInstance(tamanho.width, tamanho.height, ImageFormat.JPEG, 2)
            tex = SurfaceTexture(10).apply { setDefaultBufferSize(previa.width, previa.height) }
            val sup = Surface(tex)

            cm.openCamera(id, object : CameraDevice.StateCallback() {
                override fun onOpened(c: CameraDevice) {
                    cam = c
                    @Suppress("DEPRECATION")
                    c.createCaptureSession(listOf(sup, leitor!!.surface), object : CameraCaptureSession.StateCallback() {
                        override fun onConfigured(s: CameraCaptureSession) {
                            val prev = c.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW).apply {
                                addTarget(sup)
                                set(CaptureRequest.CONTROL_MODE, CaptureRequest.CONTROL_MODE_AUTO)
                                set(CaptureRequest.CONTROL_AF_MODE, CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE)
                            }.build()
                            var tirou = false
                            fun tirar() {
                                if (terminou || tirou) return
                                tirou = true
                                leitor!!.setOnImageAvailableListener({ r ->
                                    val img = r.acquireLatestImage() ?: return@setOnImageAvailableListener
                                    val b = img.planes[0].buffer
                                    val bytes = ByteArray(b.remaining()).also { b.get(it) }
                                    img.close()
                                    fim(bytes)
                                }, h)
                                val foto = c.createCaptureRequest(CameraDevice.TEMPLATE_STILL_CAPTURE).apply {
                                    addTarget(leitor!!.surface)
                                    set(CaptureRequest.JPEG_ORIENTATION, giro)
                                    set(CaptureRequest.JPEG_QUALITY, 85.toByte())
                                    set(CaptureRequest.CONTROL_AF_MODE, CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE)
                                }.build()
                                s.capture(foto, null, h)
                            }
                            // tira assim que a luz e o foco acertaram; no máximo em 1,7 s
                            val t0 = SystemClock.elapsedRealtime()
                            s.setRepeatingRequest(prev, object : CameraCaptureSession.CaptureCallback() {
                                override fun onCaptureCompleted(x: CameraCaptureSession, q: CaptureRequest, r: TotalCaptureResult) {
                                    val luz = r.get(CaptureResult.CONTROL_AE_STATE); val foco = r.get(CaptureResult.CONTROL_AF_STATE)
                                    val pronto = (luz == CaptureResult.CONTROL_AE_STATE_CONVERGED || luz == CaptureResult.CONTROL_AE_STATE_FLASH_REQUIRED) &&
                                        (!focaSozinha || foco == CaptureResult.CONTROL_AF_STATE_PASSIVE_FOCUSED)
                                    if (pronto && SystemClock.elapsedRealtime() - t0 > 250) tirar()
                                }
                            }, h)
                            h.postDelayed({ tirar() }, 1700)
                        }

                        override fun onConfigureFailed(s: CameraCaptureSession) = fim(null)
                    }, h)
                }

                override fun onDisconnected(c: CameraDevice) { cam = c; fim(null) }
                override fun onError(c: CameraDevice, e: Int) { cam = c; Log.w(TAG, "erro câmera $e"); fim(null) }
            }, h)
        } catch (e: Exception) {
            Log.e(TAG, "foto: $e")
            fim(null)
        }
    }

    private fun escolher(op: Array<Size>, alvo: Int = 1600): Size =
        op.filter { maxOf(it.width, it.height) <= alvo }.maxByOrNull { it.width * it.height }
            ?: op.minByOrNull { it.width * it.height }!!

    /** Endireita (EXIF) e reduz para no máximo 1280 px, qualidade 75. */
    private fun reduzir(jpg: ByteArray): ByteArray = try {
        val graus = when (ExifInterface(ByteArrayInputStream(jpg))
            .getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)) {
            ExifInterface.ORIENTATION_ROTATE_90 -> 90f
            ExifInterface.ORIENTATION_ROTATE_180 -> 180f
            ExifInterface.ORIENTATION_ROTATE_270 -> 270f
            else -> 0f
        }
        var bmp = BitmapFactory.decodeByteArray(jpg, 0, jpg.size)
        val k = minOf(1f, 1280f / maxOf(bmp.width, bmp.height))
        if (k < 1f || graus != 0f) {
            val m = Matrix().apply { postScale(k, k); postRotate(graus) }
            val novo = Bitmap.createBitmap(bmp, 0, 0, bmp.width, bmp.height, m, true)
            if (novo !== bmp) bmp.recycle()
            bmp = novo
        }
        ByteArrayOutputStream().also { bmp.compress(Bitmap.CompressFormat.JPEG, 75, it); bmp.recycle() }.toByteArray()
    } catch (e: Exception) { jpg }

    companion object { private const val TAG = "JarvisOlho" }
}

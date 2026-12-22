package app.jarvis.ilha

import android.accessibilityservice.AccessibilityService
import android.content.ComponentName
import android.content.Context
import android.graphics.Rect
import android.os.Bundle
import android.provider.Settings
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import java.text.Normalizer

/**
 * Os dedos do Jarvis: serviço de ACESSIBILIDADE. Lê o que está na tela de qualquer app e
 * toca, escreve, rola e volta — como uma pessoa faria. Só age quando o PC manda (ação "tela").
 *
 * Precisa ser ligado em Configurações, Acessibilidade, Jarvis. Em app instalado fora da
 * loja, o Android 13+ pede antes "Permitir configurações restritas" nas informações do app.
 * Com o celular BLOQUEADO a tela que ele vê é a de bloqueio: para mexer em apps, desbloqueie.
 */
class Dedos : AccessibilityService() {
    override fun onServiceConnected() { instancia = this; Servico.vivo?.contarSobre() }
    override fun onUnbind(intent: android.content.Intent?): Boolean { instancia = null; return super.onUnbind(intent) }
    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}
    override fun onInterrupt() {}

    /** 2.6: print da tela (Android 11+), em JPEG. Chama `fim(jpg, null)` ou `fim(null, motivo)`. */
    fun print(fim: (ByteArray?, String?) -> Unit) {
        if (android.os.Build.VERSION.SDK_INT < 30) { fim(null, "o print da tela precisa do Android 11 ou mais novo"); return }
        val pm = getSystemService(android.os.PowerManager::class.java)
        if (!pm.isInteractive) { fim(null, "a tela do celular está apagada"); return }
        try {
            takeScreenshot(android.view.Display.DEFAULT_DISPLAY, mainExecutor, object : TakeScreenshotCallback {
                override fun onSuccess(r: ScreenshotResult) {
                    Thread {
                        try {
                            val hb = r.hardwareBuffer
                            val hw = android.graphics.Bitmap.wrapHardwareBuffer(hb, r.colorSpace)
                            val bmp = hw?.copy(android.graphics.Bitmap.Config.ARGB_8888, false)
                            hb.close(); hw?.recycle()
                            if (bmp == null) { fim(null, "o print veio vazio"); return@Thread }
                            val maior = maxOf(bmp.width, bmp.height)
                            val f = if (maior > 1600) 1600f / maior else 1f
                            val esc = if (f < 1f) android.graphics.Bitmap.createScaledBitmap(bmp,
                                (bmp.width * f).toInt(), (bmp.height * f).toInt(), true) else bmp
                            val out = java.io.ByteArrayOutputStream()
                            esc.compress(android.graphics.Bitmap.CompressFormat.JPEG, 80, out)
                            if (esc !== bmp) esc.recycle()
                            bmp.recycle()
                            fim(out.toByteArray(), null)
                        } catch (e: Exception) { fim(null, "erro no print: ${e.message}") }
                    }.start()
                }
                override fun onFailure(codigo: Int) { fim(null, "o Android recusou o print (código $codigo)") }
            })
        } catch (e: Exception) { fim(null, "erro no print: ${e.message}") }
    }

    companion object {
        @Volatile var instancia: Dedos? = null

        fun ligado(ctx: Context): Boolean {
            val s = Settings.Secure.getString(ctx.contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES) ?: return false
            return s.split(':').any { it.equals(ComponentName(ctx, Dedos::class.java).flattenToString(), true) }
        }

        private const val SEM = BuildConfig.SEM_TELA

        private fun semAcento(s: String) =
            Normalizer.normalize(s, Normalizer.Form.NFD).replace(Regex("\\p{M}"), "").lowercase().trim()

        /** Executa um comando de tela vindo do PC. */
        fun comando(ctx: Context, cmd: String, alvo: String, texto: String): Pair<Boolean, String> {
            val d = instancia ?: return false to SEM
            return when (cmd) {
                "ler" -> true to d.lerTela()
                "tocar" -> d.tocar(alvo)
                "escrever" -> d.escrever(texto.ifBlank { alvo })
                "rolar" -> d.rolar(alvo != "cima")
                "voltar" -> global(d, GLOBAL_ACTION_BACK, "Voltei.")
                "inicio" -> global(d, GLOBAL_ACTION_HOME, "Fui para a tela inicial.")
                "recentes" -> global(d, GLOBAL_ACTION_RECENTS, "Abri os apps recentes.")
                "notificacoes" -> global(d, GLOBAL_ACTION_NOTIFICATIONS, "Abri a cortina de notificações.")
                else -> false to "Comando de tela desconhecido: $cmd (use ler, tocar, escrever, rolar, voltar, inicio)."
            }
        }

        private fun global(d: Dedos, a: Int, txt: String) =
            if (d.performGlobalAction(a)) true to txt else false to "O Android não deixou."

        /** Acha e toca um botão pelo id da tela (ex.: o "enviar" do WhatsApp). */
        fun tocarId(ids: List<String>, descricoes: List<String>, esperaMs: Long): Boolean {
            val fim = System.currentTimeMillis() + esperaMs
            while (System.currentTimeMillis() < fim) {
                val d = instancia ?: return false
                val raiz = d.rootInActiveWindow
                if (raiz != null) {
                    for (id in ids) raiz.findAccessibilityNodeInfosByViewId(id).firstOrNull { it.isVisibleToUser }
                        ?.let { if (d.clicar(it)) return true }
                    d.todos(raiz).firstOrNull { n ->
                        val c = semAcento(n.contentDescription?.toString() ?: "")
                        n.isVisibleToUser && descricoes.any { c == it }
                    }?.let { if (d.clicar(it)) return true }
                }
                Thread.sleep(300)
            }
            return false
        }
    }

    private fun todos(raiz: AccessibilityNodeInfo): List<AccessibilityNodeInfo> {
        val out = ArrayList<AccessibilityNodeInfo>()
        val fila = ArrayDeque<AccessibilityNodeInfo>().apply { add(raiz) }
        while (fila.isNotEmpty() && out.size < 1500) {
            val n = fila.removeFirst()
            out += n
            for (i in 0 until n.childCount) n.getChild(i)?.let { fila.add(it) }
        }
        return out
    }

    fun lerTela(): String {
        val raiz = rootInActiveWindow ?: return "Não consegui ver a tela agora."
        val app = raiz.packageName?.toString() ?: "?"
        val vistos = LinkedHashSet<String>()
        for (n in todos(raiz)) {
            if (!n.isVisibleToUser) continue
            val t = (n.text ?: n.contentDescription)?.toString()?.trim() ?: continue
            if (t.isEmpty() || t.length > 400) continue
            val tipo = when {
                n.isEditable -> " [campo]"
                n.isClickable -> " [botão]"
                else -> ""
            }
            vistos += t.replace('\n', ' ') + tipo
            if (vistos.sumOf { it.length } > 3500) break
        }
        if (vistos.isEmpty()) return "Tela do $app sem texto que eu consiga ler."
        return "Tela agora (app $app):\n" + vistos.joinToString("\n")
    }

    fun clicar(n0: AccessibilityNodeInfo): Boolean {
        var n: AccessibilityNodeInfo? = n0
        while (n != null && !n.isClickable) n = n.parent
        if (n != null && n.performAction(AccessibilityNodeInfo.ACTION_CLICK)) return true
        // sem nada clicável: toca no meio do item
        val r = Rect().also { n0.getBoundsInScreen(it) }
        if (r.isEmpty) return false
        val caminho = android.graphics.Path().apply { moveTo(r.exactCenterX(), r.exactCenterY()) }
        return dispatchGesture(android.accessibilityservice.GestureDescription.Builder()
            .addStroke(android.accessibilityservice.GestureDescription.StrokeDescription(caminho, 0, 60)).build(), null, null)
    }

    fun tocar(alvo: String): Pair<Boolean, String> {
        if (alvo.isBlank()) return false to "Tocar em quê?"
        val raiz = rootInActiveWindow ?: return false to "Não consegui ver a tela agora."
        val nos = todos(raiz).filter { it.isVisibleToUser && !((it.text ?: it.contentDescription).isNullOrBlank()) }
        val textos = nos.map { (it.text ?: it.contentDescription).toString() }
        val n = nos.getOrNull(Alvo.melhor(alvo, textos))
            ?: return false to "Não achei \"$alvo\". Na tela tem: ${textos.map { it.replace('\n', ' ').take(70) }.distinct().take(14).joinToString(" · ")}. Se algum for o que ele quer, toque com o texto dele; senão role."
        return if (clicar(n)) true to "Toquei em \"${(n.text ?: n.contentDescription)}\"." else false to "Achei mas não consegui tocar."
    }

    fun escrever(texto: String): Pair<Boolean, String> {
        val raiz = rootInActiveWindow ?: return false to "Não consegui ver a tela agora."
        val campo = raiz.findFocus(AccessibilityNodeInfo.FOCUS_INPUT)?.takeIf { it.isEditable }
            ?: todos(raiz).firstOrNull { it.isEditable && it.isVisibleToUser }
            ?: return false to "Não achei um campo de texto na tela."
        val ok = campo.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, texto)
        })
        return if (ok) true to "Escrevi \"$texto\"." else false to "O campo não aceitou o texto."
    }

    /** Dentro do app aberto: acha a lupa, escreve e confirma. */
    fun buscar(texto: String): Pair<Boolean, String> {
        val lupa = listOf("pesquisar", "buscar", "procurar", "search", "pesquisa", "busca", "explorar")
        val fim = System.currentTimeMillis() + 9000
        var tocou = 0
        while (System.currentTimeMillis() < fim) {
            Thread.sleep(500)
            val nos = todos(rootInActiveWindow ?: continue).filter { it.isVisibleToUser }
            val campo = nos.firstOrNull { it.isEditable }
            if (campo != null) {
                campo.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
                val ok = campo.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, Bundle().apply { putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, texto) })
                if (!ok) return false to "Achei a busca, mas o app não deixou escrever."
                Thread.sleep(400); campo.refresh()
                if (android.os.Build.VERSION.SDK_INT >= 30) campo.performAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_IME_ENTER.id)
                return true to "Busquei \"$texto\"."
            }
            if (tocou < 3) nos.firstOrNull { n -> listOf(n.contentDescription, n.text, n.viewIdResourceName?.substringAfter(":id/")).any { t -> t != null && Alvo.limpo(t.toString()).let { s -> lupa.any { l -> s.startsWith(l) } } } }
                ?.let { tocou++; clicar(it) }
        }
        return false to "Não achei onde buscar dentro dele."
    }

    fun rolar(paraBaixo: Boolean): Pair<Boolean, String> {
        val raiz = rootInActiveWindow ?: return false to "Não consegui ver a tela agora."
        val n = todos(raiz).firstOrNull { it.isScrollable && it.isVisibleToUser }
            ?: return false to "Nada para rolar nesta tela."
        val ok = n.performAction(if (paraBaixo) AccessibilityNodeInfo.ACTION_SCROLL_FORWARD else AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD)
        return if (ok) true to (if (paraBaixo) "Rolei para baixo." else "Rolei para cima.") else false to "Chegou no fim."
    }
}

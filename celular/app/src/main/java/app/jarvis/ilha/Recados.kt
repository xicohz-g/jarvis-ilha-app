package app.jarvis.ilha

import android.app.Notification
import android.app.RemoteInput
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import java.text.Normalizer

/**
 * Os recados que chegam no celular (WhatsApp, Instagram, SMS…), lidos das NOTIFICAÇÕES.
 * Melhor que abrir o WhatsApp: funciona com a tela apagada, não mexe em nada e já vem com
 * quem mandou e o texto. Fica só na memória do app (some se o celular reiniciar).
 *
 * Precisa de "Acesso a notificações" (em Celular, no app). Em app instalado fora da loja, o Android 13+
 * pede antes "Permitir configurações restritas" nas informações do app.
 */
class Ouvidos : NotificationListenerService() {
    override fun onListenerConnected() { Recados.ligado = true; instancia = this; Servico.vivo?.contarSobre() }
    override fun onListenerDisconnected() { Recados.ligado = false; instancia = null }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        try { Recados.guardar(this, sbn) } catch (_: Exception) {}
    }

    companion object {
        /** Também serve para ligar o "Não perturbe" sem outra permissão. */
        @Volatile var instancia: Ouvidos? = null
    }
}

object Recados {
    data class Recado(val hora: Long, val app: String, val de: String, val texto: String)

    /** O "Responder" da notificação de uma conversa: dá para responder sem abrir o app. */
    data class Resposta(val app: String, val conversa: String, val acao: Notification.Action, val hora: Long)

    @Volatile var ligado = false
    private val lista = ArrayDeque<Recado>()
    private val respostas = LinkedHashMap<String, Resposta>()
    private const val MAX = 300

    private fun guardarResposta(app: String, conversa: String, n: Notification, hora: Long) {
        val acao = n.actions?.firstOrNull { a ->
            !a.remoteInputs.isNullOrEmpty() &&
                (a.semanticAction == Notification.Action.SEMANTIC_ACTION_REPLY || a.remoteInputs.any { it.allowFreeFormInput })
        } ?: return
        synchronized(respostas) {
            respostas.remove("$app|$conversa")
            respostas["$app|$conversa"] = Resposta(app, conversa, acao, hora)
            while (respostas.size > 60) respostas.remove(respostas.keys.first())
        }
    }

    /**
     * Responde uma conversa pela própria notificação (como o "Responder" da cortina do Android).
     * conferir=true só diz qual conversa achou (para o Jarvis confirmar com ele antes).
     */
    fun responder(ctx: Context, de: String, texto: String, app: String, conferir: Boolean): Pair<Boolean, String> {
        if (!permitido(ctx)) return false to
            "Falta ligar \"Ler mensagens\" no app do Jarvis, em Celular."
        val d = semAcento(de); val a = semAcento(app)
        val r = synchronized(respostas) {
            respostas.values.filter { (a.isEmpty() || semAcento(it.app).contains(a)) && semAcento(it.conversa).contains(d) }
                .maxByOrNull { it.hora }
        } ?: return false to "Não tenho uma notificação aberta da conversa com \"$de\" para responder. " +
            "Posso mandar pelo WhatsApp abrindo a conversa (ação whatsapp)."
        if (conferir) return true to "Achei a conversa com ${r.conversa} no ${r.app}."
        if (texto.isBlank()) return false to "Responder o quê?"
        val intent = Intent()
        val dados = Bundle().apply { r.acao.remoteInputs.forEach { putCharSequence(it.resultKey, texto) } }
        RemoteInput.addResultsToIntent(r.acao.remoteInputs, intent, dados)
        r.acao.actionIntent.send(ctx, 0, intent)
        synchronized(lista) { lista.addLast(Recado(System.currentTimeMillis(), r.app, "Eu → ${r.conversa}", texto)) }
        return true to "Respondi \"$texto\" para ${r.conversa} no ${r.app}."
    }

    fun permitido(ctx: Context): Boolean {
        val s = Settings.Secure.getString(ctx.contentResolver, "enabled_notification_listeners") ?: return false
        return s.contains(ComponentName(ctx, Ouvidos::class.java).flattenToString())
    }

    private fun nomeApp(ctx: Context, pkg: String): String = when (pkg) {
        "com.whatsapp" -> "WhatsApp"
        "com.whatsapp.w4b" -> "WhatsApp Business"
        "com.instagram.android" -> "Instagram"
        "org.telegram.messenger" -> "Telegram"
        else -> try {
            ctx.packageManager.getApplicationLabel(ctx.packageManager.getApplicationInfo(pkg, 0)).toString()
        } catch (_: Exception) { pkg }
    }

    fun guardar(ctx: Context, sbn: StatusBarNotification) {
        val n = sbn.notification ?: return
        if (sbn.packageName == ctx.packageName) return
        if (sbn.isOngoing || n.flags and Notification.FLAG_GROUP_SUMMARY != 0) return   // música tocando, "5 mensagens de 2 conversas"
        val ex = n.extras ?: return
        val app = nomeApp(ctx, sbn.packageName)
        val titulo = ex.getCharSequence(Notification.EXTRA_CONVERSATION_TITLE)?.toString()
            ?: ex.getCharSequence(Notification.EXTRA_TITLE)?.toString() ?: ""
        if (titulo.isNotEmpty()) guardarResposta(app, titulo, n, sbn.postTime)

        // apps de conversa (WhatsApp…) mandam várias mensagens numa notificação só
        @Suppress("DEPRECATION")
        val msgs = ex.getParcelableArray(Notification.EXTRA_MESSAGES)
        val novos = mutableListOf<Recado>()
        if (!msgs.isNullOrEmpty()) {
            for (m in msgs) {
                val b = m as? Bundle ?: continue
                val txt = b.getCharSequence("text")?.toString() ?: continue
                val quem = b.getCharSequence("sender")?.toString()
                val hora = b.getLong("time", sbn.postTime)
                val de = if (quem != null && quem != titulo && titulo.isNotEmpty()) "$quem (em $titulo)" else quem ?: titulo
                novos += Recado(hora, app, de, txt)
            }
        } else {
            val txt = (ex.getCharSequence(Notification.EXTRA_BIG_TEXT) ?: ex.getCharSequence(Notification.EXTRA_TEXT))
                ?.toString() ?: return
            if (txt.isBlank()) return
            novos += Recado(sbn.postTime, app, titulo, txt)
        }
        synchronized(lista) {
            for (r in novos) {
                // a mesma mensagem volta em toda notificação nova da conversa: não repetir
                if (lista.any { it.app == r.app && it.de == r.de && it.texto == r.texto && kotlin.math.abs(it.hora - r.hora) < 120_000 }) continue
                lista.addLast(r)
                if (!msgs.isNullOrEmpty()) Servico.vivo?.chegouRecado(r)
            }
            while (lista.size > MAX) lista.removeFirst()
        }
    }

    private fun semAcento(s: String) =
        Normalizer.normalize(s, Normalizer.Form.NFD).replace(Regex("\\p{M}"), "").lowercase()

    /** Texto para o Jarvis ler: os recados dos últimos [minutos], filtrando app e pessoa. */
    fun resumo(ctx: Context, minutos: Int, app: String, de: String): Pair<Boolean, String> {
        if (!permitido(ctx)) return false to
            "Falta ligar \"Ler mensagens\" no app do Jarvis, em Celular."
        val desde = System.currentTimeMillis() - minutos * 60_000L
        val a = semAcento(app); val d = semAcento(de)
        val achados = synchronized(lista) {
            lista.filter { it.hora >= desde && (a.isEmpty() || semAcento(it.app).contains(a)) &&
                (d.isEmpty() || semAcento(it.de).contains(d)) }
        }
        if (achados.isEmpty()) {
            val onde = listOfNotNull(app.takeIf { it.isNotBlank() }, de.takeIf { it.isNotBlank() }?.let { "de $it" })
                .joinToString(" ")
            return true to "Nenhuma mensagem ${if (onde.isNotEmpty()) "$onde " else ""}nos últimos $minutos minutos " +
                "(só vejo o que chegou como notificação desde que o app ligou)."
        }
        val fmt = java.text.SimpleDateFormat("HH:mm", java.util.Locale("pt", "BR"))
        val linhas = achados.takeLast(25).joinToString("\n") {
            "${fmt.format(java.util.Date(it.hora))} ${it.app} — ${it.de}: ${it.texto.take(300)}"
        }
        return true to "${achados.size} mensagem(ns) nos últimos $minutos min:\n$linhas"
    }
}

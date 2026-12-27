package app.jarvis.ilha

import android.app.*
import android.content.Context
import android.content.Intent
import android.os.Build
import org.json.JSONObject

/** Notificações: a fixa da ligação, os pedidos com Sim/Não, as perguntas com resposta escrita e as entregas. */
class Avisos(private val ctx: Context) {
    private val nm = ctx.getSystemService(NotificationManager::class.java)

    init {
        fun canal(id: String, nome: String, imp: Int, d: String) = nm.createNotificationChannel(NotificationChannel(id, nome, imp).apply { description = d; setShowBadge(imp > 2) })
        canal("ligacao", "Ligação com o PC", NotificationManager.IMPORTANCE_LOW, "Fica na barra enquanto o Jarvis está ligado ao PC")
        canal("sim", "Precisa do seu sim", NotificationManager.IMPORTANCE_HIGH, "Aprovações e perguntas")
        canal("pronto", "Trabalhos prontos", NotificationManager.IMPORTANCE_DEFAULT, "Entregas e trabalhos que pararam")
    }

    fun abrir(aba: String = "", tarefa: String = ""): PendingIntent = PendingIntent.getActivity(ctx, (aba + tarefa).hashCode(),
        Intent(ctx, Tela::class.java).setAction("app.jarvis.ilha.IR").putExtra("aba", aba).putExtra("tarefa", tarefa).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)

    private fun botao(o: String, id: String, muda: Boolean = false): PendingIntent = PendingIntent.getBroadcast(ctx, (o + id).hashCode(),
        Intent(ctx, Botoes::class.java).setAction(o).putExtra("id", id),
        PendingIntent.FLAG_UPDATE_CURRENT or if (muda) PendingIntent.FLAG_MUTABLE else PendingIntent.FLAG_IMMUTABLE)

    private fun acao(t: String, p: PendingIntent) = Notification.Action.Builder(null, t, p)

    fun fixa(titulo: String, texto: String, falando: Boolean, mostrando: Boolean = false): Notification = Notification.Builder(ctx, "ligacao")
        .setSmallIcon(R.drawable.ic_olhos).setContentTitle(titulo).setContentText(texto).setOngoing(true).setShowWhen(false)
        .setContentIntent(abrir()).setColor(0xFF5CE1FF.toInt()).setCategory(Notification.CATEGORY_SERVICE)
        .apply { if (Build.VERSION.SDK_INT >= 31) setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE) }
        .addAction(acao(if (falando) "Encerrar conversa" else "Falar", botao(if (falando) "calar" else "falar", "")).build())
        .apply { if (mostrando) addAction(acao("Parar de mostrar", botao("parar_tela", "")).build()) }.build()

    fun pedido(a: JSONObject) {
        val id = a.optString("id"); val tipo = a.optString("tipo")
        val digital = tipo == "senha" || tipo == "pagar"
        val b = base("sim", a.optString("titulo"), a.optString("detalhe").ifBlank { a.optString("titulo_tarefa") }).setContentIntent(abrir("pedido", id))
            .setCategory(Notification.CATEGORY_CALL).setVisibility(Notification.VISIBILITY_PRIVATE)
        if (digital) b.addAction(acao("Confirmar com a digital", abrir("pedido", id)).build())
        else b.addAction(acao(a.optString("sim").ifBlank { "Sim" }, botao("sim", id)).travado().build())
        b.addAction(acao(a.optString("nao").ifBlank { "Não" }, botao("nao", id)).build())
        nm.notify(id, 2, b.build())
    }

    fun pergunta(tarefa: String, titulo: String, texto: String) {
        val r = RemoteInput.Builder("resposta").setLabel("Sua resposta").build()
        nm.notify(tarefa, 3, base("sim", titulo.ifBlank { "O Jarvis perguntou" }, texto).setContentIntent(abrir("trabalho", tarefa)).setCategory(Notification.CATEGORY_MESSAGE)
            .addAction(acao("Responder", botao("responder", tarefa, true)).addRemoteInput(r).travado().build()).build())
    }

    fun pronto(tarefa: String, titulo: String, texto: String) {
        nm.notify(tarefa, 4, base("pronto", titulo, texto).setContentIntent(abrir("trabalho", tarefa)).build())
    }

    /** O Android só deixa abrir o microfone com o app na tela: um toque aqui abre já ouvindo. */
    fun tocarParaFalar(x: String) {
        val p = PendingIntent.getActivity(ctx, 77, Intent(ctx, Tela::class.java).setAction("app.jarvis.ilha.FALAR").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        nm.notify("falar", 5, base("sim", "Toque para falar", x).setContentIntent(p).setTimeoutAfter(20_000).build())
    }

    /** O PC quer ver a tela: o toque abre a pergunta do próprio Android. */
    fun pedirTela() {
        val p = PendingIntent.getActivity(ctx, 78, Intent(ctx, Mostrar::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        nm.notify("tela", 8, base("sim", "Mostrar a tela no PC?", "Toque para ver a pergunta do Android.").setContentIntent(p).setTimeoutAfter(60_000).build())
    }

    /** Lembrete marcado no PC (ou de uma função) chega aqui também. */
    fun lembrete(t: String, x: String) = nm.notify(x, 7, base("sim", t, x).setContentIntent(abrir()).setCategory(Notification.CATEGORY_REMINDER).build())

    /** Com o app fechado, mostra o que ele ouviu e respondeu. */
    fun conversa(titulo: String, x: String) = nm.notify("conversa", 6, base("pronto", titulo, x).setContentIntent(abrir()).setOnlyAlertOnce(true).setTimeoutAfter(60_000).build())

    fun tirar(id: String, qual: Int) = nm.cancel(id, qual)
    fun fixar(n: Notification) = nm.notify(1, n)

    private fun base(canal: String, t: String, x: String) = Notification.Builder(ctx, canal).setSmallIcon(R.drawable.ic_olhos).setColor(0xFF5CE1FF.toInt())
        .setContentTitle(t.take(120)).setContentText(x.take(200)).setStyle(Notification.BigTextStyle().bigText(x.take(900))).setAutoCancel(true)

    private fun Notification.Action.Builder.travado() = apply { if (Build.VERSION.SDK_INT >= 31) setAuthenticationRequired(true) }
}

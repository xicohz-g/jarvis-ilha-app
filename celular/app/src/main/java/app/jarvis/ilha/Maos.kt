package app.jarvis.ilha

import android.Manifest
import android.app.SearchManager
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.MediaPlayer
import android.media.RingtoneManager
import android.net.Uri
import android.os.BatteryManager
import android.os.SystemClock
import android.provider.AlarmClock
import android.provider.ContactsContract
import android.provider.MediaStore
import android.provider.Settings
import android.telecom.TelecomManager
import android.view.KeyEvent
import org.json.JSONObject
import java.text.Normalizer

/**
 * As mãos do Jarvis no celular: o PC manda {"t":"comando","acao":…} e aqui executa.
 * Cada ação devolve (ok, texto curto em português) — o texto é o que o Jarvis fala.
 *
 * Abrir app/música/despertador com a tela apagada precisa da permissão
 * "Aparecer sobre outros apps" (o Android bloqueia abrir telas por trás sem ela).
 */
class Maos(private val ctx: Context) {
    private val am = ctx.getSystemService(AudioManager::class.java)
    private var lanternaId: String? = null
    private val lugar = Lugar(ctx)
    private val agenda = Agenda(ctx)
    private val principal = android.os.Handler(android.os.Looper.getMainLooper())

    // ── WhatsApp: mandar para qualquer contato ───────────────────────────────
    /**
     * Abre a conversa no WhatsApp com o texto pronto e toca em "enviar" pela acessibilidade.
     * Precisa do celular DESBLOQUEADO (o WhatsApp abre atrás da tela de bloqueio).
     * conferir=true só acha o contato (o Jarvis confirma com ele antes de mandar).
     */
    private fun mandarWhatsapp(contato: String, numero: String, texto: String, conferir: Boolean): Pair<Boolean, String> {
        val alvo: Contato = if (numero.isNotBlank()) Contato(numero, numero) else {
            val l = procurar(contato)
            when {
                l.isEmpty() -> return false to "Não achei \"$contato\" nos contatos do celular."
                l.size > 1 && semAcento(l[0].nome) != semAcento(contato) ->
                    return false to "Achei vários: ${l.take(5).joinToString { it.nome }}. Qual deles?"
                else -> l[0]
            }
        }
        var digitos = alvo.numero.filter { it.isDigit() }
        if (digitos.startsWith("0")) digitos = digitos.trimStart('0')
        if (digitos.length in 10..11) digitos = "55$digitos"          // número do Brasil sem o +55
        if (conferir) return true to "Achei ${alvo.nome} (+$digitos)."
        if (texto.isBlank()) return false to "Mandar o quê?"
        if (!podeAbrir()) return false to semAbrir
        val pkg = when { instalado("com.whatsapp") -> "com.whatsapp"; instalado("com.whatsapp.w4b") -> "com.whatsapp.w4b"; else -> null }
            ?: return false to "O WhatsApp não está instalado neste celular."
        abrir(Intent(Intent.ACTION_VIEW, Uri.parse("https://api.whatsapp.com/send?phone=$digitos&text=" + Uri.encode(texto)))
            .setPackage(pkg))
        if (Dedos.instancia == null)
            return true to "Abri a conversa com ${alvo.nome} com o texto pronto — é só tocar em enviar."
        val km = ctx.getSystemService(android.app.KeyguardManager::class.java)
        if (km.isKeyguardLocked) return true to "Deixei a mensagem pronta para ${alvo.nome}, mas o celular está bloqueado: desbloqueie e toque em enviar."
        val enviou = Dedos.tocarId(listOf("$pkg:id/send"), listOf("enviar", "send"), 7000)
        return if (enviou) true to "Mandei \"$texto\" para ${alvo.nome} no WhatsApp."
               else true to "Abri a conversa com ${alvo.nome} com o texto pronto, mas não achei o botão enviar. Toque nele."
    }

    // ── não perturbe ─────────────────────────────────────────────────────────
    private fun naoPerturbe(ligar: Boolean, ate: Long): Pair<Boolean, String> {
        val nm = ctx.getSystemService(android.app.NotificationManager::class.java)
        val filtro = if (ligar) android.app.NotificationManager.INTERRUPTION_FILTER_PRIORITY
                     else android.app.NotificationManager.INTERRUPTION_FILTER_ALL
        fun aplicar(f: Int): Boolean = when {
            nm.isNotificationPolicyAccessGranted -> { nm.setInterruptionFilter(f); true }
            Ouvidos.instancia != null -> {
                Ouvidos.instancia!!.requestInterruptionFilter(
                    if (f == android.app.NotificationManager.INTERRUPTION_FILTER_ALL)
                        android.service.notification.NotificationListenerService.INTERRUPTION_FILTER_ALL
                    else android.service.notification.NotificationListenerService.INTERRUPTION_FILTER_PRIORITY); true
            }
            else -> false
        }
        if (!aplicar(filtro)) return false to "Falta liberar \"Não perturbe\" no app do Jarvis, em Celular."
        principal.removeCallbacksAndMessages("silencio")
        if (!ligar) return true to "Não perturbe desligado."
        if (ate > System.currentTimeMillis()) {
            principal.postAtTime({ aplicar(android.app.NotificationManager.INTERRUPTION_FILTER_ALL) }, "silencio",
                SystemClock.uptimeMillis() + (ate - System.currentTimeMillis()))
            return true to "Não perturbe ligado até ${java.text.SimpleDateFormat("HH:mm", java.util.Locale("pt", "BR")).format(java.util.Date(ate))}."
        }
        return true to "Não perturbe ligado."
    }

    /** Sempre fora da thread da tela: contato, GPS e WhatsApp demoram. */
    fun executar(m: JSONObject): Pair<Boolean, String> = try {
        val alvo = m.optString("alvo"); val texto = m.optString("texto")
        when (m.optString("acao")) {
            "musica" -> musica(alvo, "")
            "midia" -> midia(m.optString("comando"))
            "ligar" -> ligar(alvo, "", m.optBoolean("conferir"))
            "whatsapp" -> mandarWhatsapp(alvo, "", texto, m.optBoolean("conferir"))
            "responder" -> Recados.responder(ctx, alvo, texto, "", m.optBoolean("conferir"))
            "mensagens" -> mensagens(m.optInt("minutos", 60), alvo)
            "despertador" -> despertador(m.optInt("hora"), m.optInt("minuto"), texto)
            "timer" -> timer(m.optInt("segundos"), texto)
            "lanterna" -> lanterna(m.optBoolean("ligar", true))
            "abrir_app" -> abrirApp(alvo)
            "bateria" -> bateria()
            "info" -> info()
            "pacote" -> achar(alvo)?.let { true to it.second } ?: (false to "Não achei o app \"$alvo\" no celular.")
            "fechar_app" -> fecharApp(alvo)
            "itens" -> Dedos.instancia?.let { true to it.itens() } ?: (false to BuildConfig.SEM_TELA)
            "volume" -> volume(m.optInt("porcento"))
            "achar" -> achar()
            "onde" -> lugar.onde()
            "casa" -> lugar.casa()
            "definir_casa" -> lugar.definirCasa()
            "navegar" -> if (!podeAbrir()) false to semAbrir else lugar.navegar(alvo) { abrir(it) }
            "agenda" -> agenda.ver(m.optLong("inicio"), m.optLong("fim"))
            "criar_evento" -> agenda.criar(texto, m.optLong("inicio"), m.optLong("fim"), m.optString("local"))
            "nao_perturbe" -> naoPerturbe(m.optBoolean("ligar", true), m.optLong("ate"))
            "ler_tela" -> Dedos.comando(ctx, "ler", "", "")
            "tocar" -> Dedos.comando(ctx, "tocar", alvo, "")
            "escrever" -> Dedos.comando(ctx, "escrever", "", texto)
            "rolar" -> Dedos.comando(ctx, "rolar", alvo, "")
            "buscar" -> buscar(alvo, texto)
            "voltar", "inicio", "recentes" -> Dedos.comando(ctx, m.optString("acao"), "", "")
            "mandar_texto" -> {
                principal.post { ctx.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("Jarvis", texto)) }
                true to "Copiei no celular. É só colar."
            }
            "mandar_link" -> if (!podeAbrir()) false to semAbrir else { abrir(Intent(Intent.ACTION_VIEW, Uri.parse(alvo))); true to "Abri o link no celular." }
            else -> false to "Não sei fazer isso no celular."
        }
    } catch (e: SecurityException) {
        false to "O celular não deixou. Abra o Jarvis nele, em Celular, e libere o que falta."
    } catch (e: Exception) {
        false to "Deu erro no celular: ${e.message?.take(100)}"
    }

    /** O nome pode ser de uma pessoa ou de um app: tenta os dois. */
    private fun mensagens(min: Int, alvo: String): Pair<Boolean, String> {
        val porPessoa = Recados.resumo(ctx, min, "", alvo)
        if (alvo.isBlank() || !porPessoa.first || !porPessoa.second.startsWith("Nenhuma")) return porPessoa
        return Recados.resumo(ctx, min, alvo, "").let { if (it.second.startsWith("Nenhuma")) porPessoa else it }
    }

    // ── achar o celular ──────────────────────────────────────────────────────
    private var toque: MediaPlayer? = null
    private var volumeAntes = -1

    /** Alarme no máximo por 30 s, mesmo no silencioso. Abrir o app para na hora. */
    private fun achar(): Pair<Boolean, String> {
        principal.post {
            pararToque()
            volumeAntes = am.getStreamVolume(AudioManager.STREAM_ALARM)
            am.setStreamVolume(AudioManager.STREAM_ALARM, am.getStreamMaxVolume(AudioManager.STREAM_ALARM), 0)
            val som = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM) ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
            toque = try {
                MediaPlayer().apply {
                    setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build())
                    setDataSource(ctx, som); isLooping = true; prepare(); start()
                }
            } catch (_: Exception) { null }
            Servico.vivo?.vibrar(1500)
            principal.postAtTime({ pararToque() }, "toque", SystemClock.uptimeMillis() + 30_000)
        }
        return true to "O celular está tocando alto por 30 segundos."
    }

    fun pararToque() {
        principal.removeCallbacksAndMessages("toque")
        toque?.let { try { it.stop() } catch (_: Exception) {}; it.release() }; toque = null
        if (volumeAntes >= 0) { am.setStreamVolume(AudioManager.STREAM_ALARM, volumeAntes, 0); volumeAntes = -1 }
    }

    // ── abrir telas por trás ─────────────────────────────────────────────────
    private fun podeAbrir() = Settings.canDrawOverlays(ctx)

    private fun abrir(i: Intent): Boolean {
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        ctx.startActivity(i)
        return true
    }

    private val semAbrir = "Para eu abrir apps no celular, ligue \"Aparecer sobre outros apps\" no app do Jarvis, em Celular."

    private fun instalado(pkg: String) = try { ctx.packageManager.getPackageInfo(pkg, 0); true } catch (_: Exception) { false }

    // ── música ───────────────────────────────────────────────────────────────
    private fun musica(busca: String, app: String): Pair<Boolean, String> {
        if (busca.isBlank()) return false to "Qual música?"
        if (!podeAbrir()) return false to semAbrir
        val pkg = when {
            app.contains("youtube") && instalado(YT_MUSIC) -> YT_MUSIC
            app.contains("spotify") && instalado(SPOTIFY) -> SPOTIFY
            instalado(SPOTIFY) -> SPOTIFY
            instalado(YT_MUSIC) -> YT_MUSIC
            else -> null
        }
        val i = Intent(MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH).apply {
            putExtra(SearchManager.QUERY, busca)
            putExtra(MediaStore.EXTRA_MEDIA_FOCUS, "vnd.android.cursor.item/*")
            if (pkg != null) setPackage(pkg)
        }
        if (i.resolveActivity(ctx.packageManager) == null && pkg == null)
            return false to "Não achei um app de música que toque por voz (instale o Spotify ou o YouTube Music)."
        abrir(i)
        val nome = when (pkg) { SPOTIFY -> "Spotify"; YT_MUSIC -> "YouTube Music"; else -> "app de música" }
        return true to "Pedi \"$busca\" no $nome."
    }

    private fun midia(cmd: String): Pair<Boolean, String> {
        val (k, txt) = when (cmd) {
            "continuar", "tocar", "play" -> KeyEvent.KEYCODE_MEDIA_PLAY to "Continuando."
            "proxima", "próxima", "pular" -> KeyEvent.KEYCODE_MEDIA_NEXT to "Próxima."
            "anterior", "voltar" -> KeyEvent.KEYCODE_MEDIA_PREVIOUS to "Voltei a anterior."
            else -> KeyEvent.KEYCODE_MEDIA_PAUSE to "Pausei."
        }
        val t = SystemClock.uptimeMillis()
        am.dispatchMediaKeyEvent(KeyEvent(t, t, KeyEvent.ACTION_DOWN, k, 0))
        am.dispatchMediaKeyEvent(KeyEvent(t, t, KeyEvent.ACTION_UP, k, 0))
        return true to txt
    }

    private fun volume(p: Int): Pair<Boolean, String> {
        val max = am.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
        am.setStreamVolume(AudioManager.STREAM_MUSIC, (max * p.coerceIn(0, 100) + 50) / 100, 0)
        return true to "Volume do celular em $p%."
    }

    // ── ligação ──────────────────────────────────────────────────────────────
    private data class Contato(val nome: String, val numero: String)

    private fun semAcento(s: String) =
        Normalizer.normalize(s, Normalizer.Form.NFD).replace(Regex("\\p{M}"), "").lowercase().trim()

    private fun procurar(nome: String): List<Contato> {
        if (ctx.checkSelfPermission(Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED)
            throw SecurityException("contatos")
        val alvo = semAcento(nome)
        val achados = linkedMapOf<String, Contato>()
        ctx.contentResolver.query(
            ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
            arrayOf(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME, ContactsContract.CommonDataKinds.Phone.NUMBER),
            null, null, null,
        )?.use { c ->
            while (c.moveToNext()) {
                val n = c.getString(0) ?: continue
                val num = c.getString(1) ?: continue
                if (semAcento(n).contains(alvo)) achados.putIfAbsent(n, Contato(n, num))
            }
        }
        // nome exato primeiro ("Mãe" antes de "Mãe da Ana")
        return achados.values.sortedBy { if (semAcento(it.nome) == alvo) 0 else 1 }
    }

    private fun ligar(contato: String, numero: String, conferir: Boolean): Pair<Boolean, String> {
        val alvo: Contato = if (numero.isNotBlank()) Contato(numero, numero) else {
            val l = procurar(contato)
            when {
                l.isEmpty() -> return false to "Não achei \"$contato\" nos contatos do celular."
                l.size > 1 && semAcento(l[0].nome) != semAcento(contato) ->
                    return false to "Achei vários: ${l.take(5).joinToString { it.nome }}. Qual deles?"
                else -> l[0]
            }
        }
        if (conferir) return true to "Achei ${alvo.nome} (${alvo.numero})."
        if (ctx.checkSelfPermission(Manifest.permission.CALL_PHONE) != PackageManager.PERMISSION_GRANTED)
            throw SecurityException("ligações")
        val tm = ctx.getSystemService(TelecomManager::class.java)
        tm.placeCall(Uri.fromParts("tel", alvo.numero, null), null)
        return true to "Ligando para ${alvo.nome}."
    }

    // ── relógio ──────────────────────────────────────────────────────────────
    private fun despertador(h: Int, m: Int, rotulo: String): Pair<Boolean, String> {
        if (!podeAbrir()) return false to semAbrir
        abrir(Intent(AlarmClock.ACTION_SET_ALARM).apply {
            putExtra(AlarmClock.EXTRA_HOUR, h)
            putExtra(AlarmClock.EXTRA_MINUTES, m)
            if (rotulo.isNotBlank()) putExtra(AlarmClock.EXTRA_MESSAGE, rotulo)
            putExtra(AlarmClock.EXTRA_SKIP_UI, true)
        })
        return true to "Despertador para %02d:%02d.".format(h, m)
    }

    private fun timer(s: Int, rotulo: String): Pair<Boolean, String> {
        if (!podeAbrir()) return false to semAbrir
        abrir(Intent(AlarmClock.ACTION_SET_TIMER).apply {
            putExtra(AlarmClock.EXTRA_LENGTH, s)
            if (rotulo.isNotBlank()) putExtra(AlarmClock.EXTRA_MESSAGE, rotulo)
            putExtra(AlarmClock.EXTRA_SKIP_UI, true)
        })
        val txt = if (s >= 60) "${s / 60} min" + (if (s % 60 > 0) " e ${s % 60} s" else "") else "$s s"
        return true to "Timer de $txt."
    }

    // ── lanterna, apps, bateria ──────────────────────────────────────────────
    private fun lanterna(ligar: Boolean): Pair<Boolean, String> {
        val cm = ctx.getSystemService(CameraManager::class.java)
        val id = lanternaId ?: cm.cameraIdList.firstOrNull {
            cm.getCameraCharacteristics(it).get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true
        }?.also { lanternaId = it } ?: return false to "Este celular não tem lanterna."
        cm.setTorchMode(id, ligar)
        return true to if (ligar) "Lanterna ligada." else "Lanterna desligada."
    }

    /** (nome que aparece, nome técnico) do app instalado. */
    private fun achar(nome: String): Pair<String, String>? {
        val pm = ctx.packageManager
        val alvo = semAcento(nome)
        if (alvo.isBlank()) return null
        val apps = pm.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0)
            .map { it.loadLabel(pm).toString() to it.activityInfo.packageName }
        return apps.firstOrNull { semAcento(it.first) == alvo } ?: apps.firstOrNull { semAcento(it.first).contains(alvo) }
    }

    /** O Android não deixa um app fechar outro: abro as informações dele e aperto "Forçar parada", como a pessoa faria. */
    private fun fecharApp(nome: String): Pair<Boolean, String> {
        val (rotulo, pkg) = achar(nome) ?: return false to "Não achei o app \"$nome\" no celular."
        if (pkg == ctx.packageName) return false to "Esse sou eu. Para me desligar, use Ajustes no app."
        val d = Dedos.instancia ?: return false to BuildConfig.SEM_TELA
        if (!podeAbrir()) return false to semAbrir
        if (ctx.getSystemService(android.app.KeyguardManager::class.java).isKeyguardLocked) return false to "O celular está bloqueado: desbloqueie e peça de novo."
        abrir(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$pkg")).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TASK or Intent.FLAG_ACTIVITY_NO_HISTORY))
        val r = d.forcarParada()
        d.performGlobalAction(android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_HOME)
        return when (r) { 1 -> true to "Fechei o $rotulo no celular."; 0 -> true to "O $rotulo já estava fechado."; else -> false to "Não achei o botão de fechar o $rotulo neste celular." }
    }

    /** O que dá para saber sem pedir nada a ele. */
    private fun info(): Pair<Boolean, String> {
        val st = android.os.StatFs(android.os.Environment.getDataDirectory().path); val g = 1073741824.0
        val mem = android.app.ActivityManager.MemoryInfo().also { ctx.getSystemService(android.app.ActivityManager::class.java).getMemoryInfo(it) }
        val cm = ctx.getSystemService(android.net.ConnectivityManager::class.java); val c = cm.getNetworkCapabilities(cm.activeNetwork)
        val rede = when { c == null -> "sem internet"; c.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI) -> "no Wi-Fi"; c.hasTransport(android.net.NetworkCapabilities.TRANSPORT_CELLULAR) -> "nos dados móveis"; else -> "com internet" }
        val f = { x: Double -> String.format(java.util.Locale("pt", "BR"), "%.1f", x) }
        return true to "${android.os.Build.MANUFACTURER.replaceFirstChar { it.uppercase() }} ${android.os.Build.MODEL}, Android ${android.os.Build.VERSION.RELEASE}, $rede. ${bateria().second} " +
            "Espaço: ${f(st.availableBytes / g)} GB livres de ${f(st.totalBytes / g)}. Memória: ${f(mem.availMem / g)} GB livres de ${f(mem.totalMem / g)}."
    }

    private fun abrirApp(nome: String): Pair<Boolean, String> {
        if (!podeAbrir()) return false to semAbrir
        val (rotulo, pkg) = achar(nome) ?: return false to "Não achei o app \"$nome\" no celular."
        val i = ctx.packageManager.getLaunchIntentForPackage(pkg) ?: return false to "O $rotulo não abre direto."
        abrir(i)
        return true to "Abri o $rotulo."
    }

    /** Abre o app já na busca. YouTube, Spotify, loja e mapa têm link próprio; nos outros eu acho a lupa e digito. */
    private fun buscar(app: String, texto: String): Pair<Boolean, String> {
        if (!podeAbrir()) return false to semAbrir
        Alvo.link(app, texto) { Uri.encode(it) }?.let { (link, pkg) ->
            val i = Intent(Intent.ACTION_VIEW, Uri.parse(link))
            if (pkg.isNotEmpty() && instalado(pkg)) i.setPackage(pkg)
            try { abrir(i); return true to "Busquei \"$texto\" no ${app.trim()}." } catch (_: android.content.ActivityNotFoundException) {}
        }
        val (ok, t) = abrirApp(app)
        if (!ok) return false to t
        val d = Dedos.instancia ?: return false to "$t Para eu buscar dentro dele, ligue Mexer na tela em Celular."
        return d.buscar(texto).let { (b, r) -> b to "$t $r" }
    }

    private fun bateria(): Pair<Boolean, String> {
        val bm = ctx.getSystemService(BatteryManager::class.java)
        val nivel = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        val carregando = bm.isCharging
        return true to "Bateria do celular em $nivel%" + (if (carregando) ", carregando." else ".")
    }

    companion object {
        const val SPOTIFY = "com.spotify.music"
        const val YT_MUSIC = "com.google.android.apps.youtube.music"
    }
}

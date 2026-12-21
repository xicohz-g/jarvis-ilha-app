package app.jarvis.ilha

import android.content.Context
import android.content.Intent
import android.media.AudioManager
import android.media.VolumeProvider
import android.media.session.MediaSession
import android.media.session.PlaybackState
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent

/**
 * Botões de volume e botão do fone, até com a tela apagada. O app se apresenta como "som tocando em outro aparelho",
 * e aí o Android entrega os cliques para ele. O que não for gesto volta a ser volume.
 */
class Gestos(ctx: Context, private val aj: Ajustes, private val acao: (String) -> Unit) {
    private val am = ctx.getSystemService(AudioManager::class.java)
    private val h = Handler(Looper.getMainLooper())
    private var seq = ""

    private val sessao = MediaSession(ctx, "Jarvis Ilha").apply {
        setPlaybackToRemote(object : VolumeProvider(VOLUME_CONTROL_RELATIVE, 100, 50) {
            override fun onAdjustVolume(d: Int) { if (d != 0) h.post { clique(if (d > 0) '+' else '-') } }
        })
        setPlaybackState(PlaybackState.Builder().setActions(PlaybackState.ACTION_PLAY_PAUSE or PlaybackState.ACTION_PLAY or PlaybackState.ACTION_PAUSE)
            .setState(PlaybackState.STATE_PLAYING, 0, 1f).build())
        setCallback(object : MediaSession.Callback() {
            override fun onMediaButtonEvent(i: Intent): Boolean {
                @Suppress("DEPRECATION") val ev = i.getParcelableExtra<KeyEvent>(Intent.EXTRA_KEY_EVENT) ?: return false
                val meu = ev.keyCode in setOf(KeyEvent.KEYCODE_HEADSETHOOK, KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE, KeyEvent.KEYCODE_MEDIA_PLAY, KeyEvent.KEYCODE_MEDIA_PAUSE)
                if (meu && ev.action == KeyEvent.ACTION_DOWN && ev.repeatCount == 0) h.post { acao("falar") }
                return meu
            }
        })
    }

    /** Desligado com o app na tela (volume normal) e quando ele não quer. */
    fun ligar(sim: Boolean) {
        if (sessao.isActive != sim) sessao.isActive = sim
        if (!sim) { h.removeCallbacksAndMessages(null); seq = "" }
    }

    fun soltar() { h.removeCallbacksAndMessages(null); sessao.isActive = false; sessao.release() }

    private fun clique(c: Char) {
        h.removeCallbacksAndMessages(null)
        seq += c
        when (val d = Cliques.decidir(seq, Cliques.ler(aj.gestos))) {
            is Cliques.D.Ja -> { seq = ""; acao(d.acao) }
            is Cliques.D.Esperar -> h.postDelayed({ seq = ""; acao(d.acao) }, JANELA)
            Cliques.D.Talvez -> h.postDelayed(::volume, JANELA)
            Cliques.D.Volume -> volume()
        }
    }

    private fun volume() {
        val s = if (am.mode == AudioManager.MODE_IN_COMMUNICATION) AudioManager.STREAM_VOICE_CALL else AudioManager.STREAM_MUSIC
        for (c in seq) am.adjustStreamVolume(s, if (c == '+') AudioManager.ADJUST_RAISE else AudioManager.ADJUST_LOWER, AudioManager.FLAG_SHOW_UI)
        seq = ""
    }

    private companion object { const val JANELA = 450L }
}

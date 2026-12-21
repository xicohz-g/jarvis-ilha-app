package app.jarvis.ilha

import android.app.PendingIntent
import android.app.RemoteInput
import android.content.BroadcastReceiver
import android.content.ContentProvider
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.database.MatrixCursor
import android.net.Uri
import android.os.Build
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import java.io.File

/** Botões das notificações. */
class Botoes : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        val id = i.getStringExtra("id") ?: ""
        val texto = RemoteInput.getResultsFromIntent(i)?.getCharSequence("resposta")?.toString() ?: ""
        Servico.usar(ctx) { it.botao(i.action ?: "", id, texto) }
    }
}

/** Liga junto com o celular (sem microfone: o Android só libera depois que o app abre uma vez). */
class AoLigar : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) { if (Ajustes(ctx).pareado) Servico.ligar(ctx) }
}

/** Bloco dos Ajustes rápidos: puxa a barra e toca. */
class Bloco : TileService() {
    override fun onStartListening() { qsTile?.apply { state = if (Servico.vivo?.voz?.ativa == true) Tile.STATE_ACTIVE else Tile.STATE_INACTIVE; updateTile() } }

    @Suppress("DEPRECATION", "StartActivityAndCollapseDeprecated")
    override fun onClick() {
        val i = Intent(this, Tela::class.java).setAction("app.jarvis.ilha.FALAR").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (Build.VERSION.SDK_INT >= 34) startActivityAndCollapse(PendingIntent.getActivity(this, 9, i, PendingIntent.FLAG_IMMUTABLE))
        else startActivityAndCollapse(i)
    }
}

/** Só para a câmera gravar a foto dentro da pasta do app. */
class Fotos : ContentProvider() {
    private fun arq(u: Uri) = File(context!!.filesDir, "anexos/" + File(u.lastPathSegment ?: "x").name)
    override fun onCreate() = true
    override fun openFile(uri: Uri, mode: String): ParcelFileDescriptor {
        val f = arq(uri); f.parentFile?.mkdirs()
        return ParcelFileDescriptor.open(f, ParcelFileDescriptor.parseMode(mode))
    }
    override fun getType(uri: Uri) = "image/jpeg"
    override fun query(uri: Uri, p: Array<String>?, s: String?, a: Array<String>?, o: String?) =
        MatrixCursor(arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE)).apply { arq(uri).let { addRow(arrayOf<Any>(it.name, it.length())) } }
    override fun insert(uri: Uri, v: ContentValues?): Uri? = null
    override fun delete(uri: Uri, s: String?, a: Array<String>?) = 0
    override fun update(uri: Uri, v: ContentValues?, s: String?, a: Array<String>?) = 0
}

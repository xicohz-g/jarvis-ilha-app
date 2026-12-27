package app.jarvis.ilha

import android.Manifest
import android.content.ContentUris
import android.content.Context
import android.net.Uri
import android.os.Build
import android.provider.MediaStore

/** A última foto, vídeo ou print, ou um pelo nome, para mandar ao PC. Só procura quando ele pede; nada sobe sozinho. */
object Galeria {
    class Achado(val uri: Uri, val nome: String, val tamanho: Long)

    val PERMISSOES: Array<String> = if (Build.VERSION.SDK_INT >= 33) arrayOf(Manifest.permission.READ_MEDIA_IMAGES, Manifest.permission.READ_MEDIA_VIDEO)
        else arrayOf(Manifest.permission.READ_EXTERNAL_STORAGE)

    fun achar(ctx: Context, tipo: String, nome: String): Achado? {
        val c = MediaStore.Files.FileColumns.MEDIA_TYPE; val base = MediaStore.Files.getContentUri("external")
        val onde = ArrayList<String>(); val v = ArrayList<String>()
        when (tipo) {
            "foto" -> { onde += "$c=1"; onde += "relative_path NOT LIKE '%Screenshots%'" }
            "print" -> { onde += "$c=1"; onde += "relative_path LIKE '%Screenshots%'" }
            "video" -> onde += "$c=3"
            else -> if (nome.isBlank()) return null
        }
        for (p in nome.split(' ').filter { it.isNotBlank() }) { onde += "_display_name LIKE ? ESCAPE '\\'"; v += "%" + p.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%" }
        ctx.contentResolver.query(base, arrayOf("_id", "_display_name", "_size"), onde.joinToString(" AND "), v.toTypedArray(), "date_added DESC")?.use {
            while (it.moveToNext()) if (it.getLong(2) > 0) return Achado(ContentUris.withAppendedId(base, it.getLong(0)), it.getString(1) ?: "arquivo", it.getLong(2))
        }
        return null
    }
}

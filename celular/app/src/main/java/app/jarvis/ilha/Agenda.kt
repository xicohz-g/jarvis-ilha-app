package app.jarvis.ilha

import android.Manifest
import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.content.pm.PackageManager
import android.provider.CalendarContract
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

/** A agenda do celular (Google Agenda e outras contas): ver os compromissos e marcar novos. */
class Agenda(private val ctx: Context) {
    private fun tem(p: String) = ctx.checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED
    private val hora = SimpleDateFormat("HH:mm", Locale("pt", "BR"))
    private val dia = SimpleDateFormat("EEE dd/MM", Locale("pt", "BR"))

    fun ver(inicio: Long, fim: Long): Pair<Boolean, String> {
        if (!tem(Manifest.permission.READ_CALENDAR)) return false to "Não tenho permissão da agenda. Abra o Jarvis no celular, em Celular, e libere a agenda."
        val uri = CalendarContract.Instances.CONTENT_URI.buildUpon().also {
            ContentUris.appendId(it, inicio); ContentUris.appendId(it, fim)
        }.build()
        val linhas = mutableListOf<String>()
        ctx.contentResolver.query(uri, arrayOf(
            CalendarContract.Instances.TITLE, CalendarContract.Instances.BEGIN, CalendarContract.Instances.END,
            CalendarContract.Instances.ALL_DAY, CalendarContract.Instances.EVENT_LOCATION,
        ), null, null, CalendarContract.Instances.BEGIN + " ASC")?.use { c ->
            val variosDias = fim - inicio > 26 * 3600_000L
            while (c.moveToNext() && linhas.size < 30) {
                val titulo = c.getString(0) ?: "(sem título)"
                val b = c.getLong(1); val e = c.getLong(2)
                val todoDia = c.getInt(3) == 1
                val local = c.getString(4)?.takeIf { it.isNotBlank() }
                val quando = when {
                    todoDia -> "dia todo"
                    else -> "${hora.format(Date(b))}–${hora.format(Date(e))}"
                }
                val d = if (variosDias) {
                    // dia todo vem em UTC: lê a data em UTC para não cair no dia anterior
                    val f = SimpleDateFormat("EEE dd/MM", Locale("pt", "BR")).apply { if (todoDia) timeZone = TimeZone.getTimeZone("UTC") }
                    f.format(Date(b)) + " "
                } else ""
                linhas += "$d$quando $titulo" + (local?.let { " ($it)" } ?: "")
            }
        }
        val periodo = if (fim - inicio > 26 * 3600_000L) "de ${dia.format(Date(inicio))} a ${dia.format(Date(fim - 1))}"
                      else dia.format(Date(inicio))
        return true to if (linhas.isEmpty()) "Nada na agenda $periodo." else "Agenda $periodo:\n" + linhas.joinToString("\n")
    }

    fun criar(titulo: String, inicio: Long, fim: Long, local: String): Pair<Boolean, String> {
        if (!tem(Manifest.permission.WRITE_CALENDAR) || !tem(Manifest.permission.READ_CALENDAR))
            return false to "Não tenho permissão da agenda. Abra o Jarvis no celular, em Celular, e libere a agenda."
        if (titulo.isBlank()) return false to "Qual o nome do compromisso?"
        // a agenda principal (a do Google, de preferência) em que dá para escrever
        var calId = -1L
        ctx.contentResolver.query(CalendarContract.Calendars.CONTENT_URI, arrayOf(
            CalendarContract.Calendars._ID, CalendarContract.Calendars.IS_PRIMARY,
            CalendarContract.Calendars.CALENDAR_ACCESS_LEVEL, CalendarContract.Calendars.VISIBLE,
            CalendarContract.Calendars.ACCOUNT_TYPE,
        ), null, null, null)?.use { c ->
            var melhor = -1
            while (c.moveToNext()) {
                if (c.getInt(3) != 1 || c.getInt(2) < CalendarContract.Calendars.CAL_ACCESS_CONTRIBUTOR) continue
                val nota = (if (c.getInt(1) == 1) 2 else 0) + (if (c.getString(4) == "com.google") 1 else 0)
                if (nota > melhor) { melhor = nota; calId = c.getLong(0) }
            }
        }
        if (calId < 0) return false to "Não achei uma agenda no celular em que eu possa escrever."
        val v = ContentValues().apply {
            put(CalendarContract.Events.CALENDAR_ID, calId)
            put(CalendarContract.Events.TITLE, titulo)
            put(CalendarContract.Events.DTSTART, inicio)
            put(CalendarContract.Events.DTEND, fim)
            put(CalendarContract.Events.EVENT_TIMEZONE, TimeZone.getDefault().id)
            if (local.isNotBlank()) put(CalendarContract.Events.EVENT_LOCATION, local)
        }
        ctx.contentResolver.insert(CalendarContract.Events.CONTENT_URI, v)
            ?: return false to "A agenda não aceitou o compromisso."
        return true to "Marquei \"$titulo\" ${dia.format(Date(inicio))} às ${hora.format(Date(inicio))}."
    }
}

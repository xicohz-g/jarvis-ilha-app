package app.jarvis.ilha

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.location.Geocoder
import android.location.Location
import android.location.LocationManager
import android.net.Uri
import android.os.Build
import android.os.CancellationSignal
import java.util.Locale
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/**
 * Onde ele está: endereço aproximado, distância até casa (em linha reta) e navegação no Maps.
 * Funciona com a tela apagada porque o plantão roda como serviço de "localização" também.
 */
class Lugar(private val ctx: Context) {
    private val lm = ctx.getSystemService(LocationManager::class.java)
    private val p = ctx.getSharedPreferences("lugar", Context.MODE_PRIVATE)

    private fun tem() = ctx.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED ||
        ctx.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED

    private val sem = "Não tenho permissão de localização. Abra o Jarvis no celular, em Celular, e libere a localização."

    @SuppressLint("MissingPermission")
    fun agora(): Location? {
        if (!tem()) return null
        val provedores = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
            .filter { runCatching { lm.isProviderEnabled(it) }.getOrDefault(false) }
        if (Build.VERSION.SDK_INT >= 30) {
            for (prov in (if (Build.VERSION.SDK_INT >= 31) listOf(LocationManager.FUSED_PROVIDER) else emptyList()) + provedores) {
                if (!runCatching { lm.isProviderEnabled(prov) }.getOrDefault(false) && prov != LocationManager.FUSED_PROVIDER) continue
                val trava = CountDownLatch(1)
                var achou: Location? = null
                val exe = Executors.newSingleThreadExecutor()
                try {
                    lm.getCurrentLocation(prov, CancellationSignal(), exe) { achou = it; trava.countDown() }
                    trava.await(8, TimeUnit.SECONDS)
                } catch (_: Exception) {
                } finally { exe.shutdown() }
                if (achou != null) return achou
            }
        }
        return provedores.mapNotNull { runCatching { lm.getLastKnownLocation(it) }.getOrNull() }.maxByOrNull { it.time }
    }

    @Suppress("DEPRECATION")
    fun endereco(l: Location): String? = try {
        Geocoder(ctx, Locale("pt", "BR")).getFromLocation(l.latitude, l.longitude, 1)?.firstOrNull()?.let { a ->
            listOfNotNull(
                listOfNotNull(a.thoroughfare, a.subThoroughfare).joinToString(", ").ifBlank { null },
                a.subLocality, a.locality ?: a.subAdminArea,
            ).distinct().joinToString(" — ")
        }
    } catch (_: Exception) { null }

    fun onde(): Pair<Boolean, String> {
        if (!tem()) return false to sem
        val l = agora() ?: return false to "Não consegui a localização (GPS desligado?)."
        val end = endereco(l) ?: "%.5f, %.5f".format(Locale.US, l.latitude, l.longitude)
        val casa = distanciaCasa(l)
        return true to "Você está perto de $end (precisão ~${l.accuracy.toInt()} m)." + (casa?.let { " $it" } ?: "")
    }

    /** Para o PC (lugares, marcas): {"lat","lng","precisao","endereco"}. */
    fun coordenadas(): Pair<Boolean, String> {
        if (!tem()) return false to sem
        val l = agora() ?: return false to "Não consegui a localização (GPS desligado?)."
        return true to org.json.JSONObject().put("lat", l.latitude).put("lng", l.longitude)
            .put("precisao", l.accuracy.toInt()).put("endereco", endereco(l) ?: "").toString()
    }

    fun definirCasa(): Pair<Boolean, String> {
        if (!tem()) return false to sem
        val l = agora() ?: return false to "Não consegui a localização agora."
        p.edit().putString("casa", "${l.latitude},${l.longitude}").apply()
        return true to "Guardei este lugar como sua casa${endereco(l)?.let { " ($it)" } ?: ""}."
    }

    private fun distanciaCasa(l: Location): String? {
        val c = p.getString("casa", null)?.split(",")?.mapNotNull { it.toDoubleOrNull() } ?: return null
        if (c.size != 2) return null
        val r = FloatArray(1)
        Location.distanceBetween(l.latitude, l.longitude, c[0], c[1], r)
        val m = r[0]
        return if (m < 150) "Você está em casa."
        else "Casa fica a ${if (m < 1000) "${m.toInt()} m" else "%.1f km".format(Locale("pt", "BR"), m / 1000)} em linha reta."
    }

    fun casa(): Pair<Boolean, String> {
        if (!tem()) return false to sem
        if (p.getString("casa", null) == null) return false to "Ainda não sei onde é sua casa. Quando estiver lá, diga \"Jarvis, aqui é minha casa\"."
        val l = agora() ?: return false to "Não consegui a localização agora."
        return true to (distanciaCasa(l) ?: "Não consegui calcular.")
    }

    /** Abre o Google Maps já navegando até o destino (endereço, lugar, ou "casa"). */
    fun navegar(destino: String, abrir: (Intent) -> Unit): Pair<Boolean, String> {
        val alvo = if (destino.trim().lowercase() in setOf("casa", "minha casa", "pra casa", "para casa"))
            p.getString("casa", null) ?: return false to "Ainda não sei onde é sua casa." else destino
        val i = Intent(Intent.ACTION_VIEW, Uri.parse("google.navigation:q=" + Uri.encode(alvo)))
            .setPackage("com.google.android.apps.maps")
        if (i.resolveActivity(ctx.packageManager) == null) {
            abrir(Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=" + Uri.encode(alvo))))
            return true to "Abri o mapa para \"$destino\"."
        }
        abrir(i)
        return true to "Navegação para \"$destino\" aberta no Google Maps."
    }
}

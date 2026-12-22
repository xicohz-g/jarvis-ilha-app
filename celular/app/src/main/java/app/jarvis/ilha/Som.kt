package app.jarvis.ilha

import kotlin.math.sqrt

/** µ-law: metade do tamanho do som cru, sem atraso. Igual ao PC. */
object MuLaw {
    private val DEC = ShortArray(256) { i ->
        val u = i.inv() and 0xff
        val v = ((((u and 0x0f) shl 3) + 0x84) shl ((u shr 4) and 7)) - 0x84
        (if (u and 0x80 != 0) -v else v).toShort()
    }

    fun ler(b: ByteArray, de: Int = 0): ShortArray = ShortArray(b.size - de) { DEC[b[it + de].toInt() and 0xff] }

    /** Escreve em [saida] a partir de [em]. */
    fun escrever(pcm: ShortArray, n: Int, saida: ByteArray, em: Int) {
        for (i in 0 until n) {
            var s = pcm[i].toInt()
            val sinal = if (s < 0) { s = -s; 0x80 } else 0
            s = minOf(s, 32635) + 0x84
            val exp = 31 - Integer.numberOfLeadingZeros(s) - 7
            saida[em + i] = (sinal or (exp shl 4) or ((s shr (exp + 3)) and 0x0f)).inv().toByte()
        }
    }
}

/**
 * Percebe quando ele começou e quando terminou de falar. Recebe pedaços de [passoMs] ms.
 * Os primeiros [surdoMs] não contam como fala: é o bipe do próprio celular voltando pelo microfone. O som deles é mandado
 * do mesmo jeito, então quem fala junto com o bipe não perde o começo.
 */
class Vad(private val passoMs: Int, private val fimMs: Int = 1000, private val vazioMs: Int = 8000, private val surdoMs: Int = 600) {
    enum class R { SEGUE, ACABOU, NADA }

    private var base = 0.0
    private var vistos = 0
    private var voz = 0          // ms de som alto juntados há pouco
    private var calado = 0
    private var total = 0
    var falou = false; private set
    var limiar = 500.0; private set

    fun passo(rms: Double): R {
        total += passoMs
        // o ruído do lugar desce rápido e sobe devagar: barulho constante não vira fala
        base = when {
            vistos == 0 -> minOf(rms, 600.0)
            rms < base -> base * 0.6 + rms * 0.4
            !falou -> base * 0.98 + minOf(rms, base * 3 + 50) * 0.02
            else -> base * 0.997 + minOf(rms, base * 3 + 50) * 0.003
        }
        vistos++
        limiar = (base * 2.6).coerceIn(180.0, 2600.0)
        if (rms > limiar) {
            calado = 0
            if (total > surdoMs) voz += passoMs
            if (voz >= 240) falou = true      // um estalo ou um toque na mesa não é fala
        } else {
            voz = maxOf(0, voz - passoMs / 2); calado += passoMs
        }
        return when {
            falou && calado >= fimMs -> R.ACABOU
            !falou && total >= vazioMs -> R.NADA
            total >= 85_000 -> R.ACABOU
            else -> R.SEGUE
        }
    }

    companion object {
        fun rms(b: ShortArray, n: Int): Double {
            var s = 0.0
            for (i in 0 until n) s += b[i] * b[i].toDouble()
            return if (n == 0) 0.0 else sqrt(s / n)
        }
    }
}

/** Cliques do volume com a tela apagada: a sequência vira ação, o resto continua sendo volume. */
object Cliques {
    /** "--" = dois para baixo. */
    data class Gesto(val seq: String, val acao: String)
    sealed class D {
        data class Ja(val acao: String) : D()
        data class Esperar(val acao: String) : D()
        object Talvez : D()
        object Volume : D()
    }

    fun decidir(seq: String, gestos: List<Gesto>): D {
        val exato = gestos.firstOrNull { it.seq == seq }
        val maior = gestos.any { it.seq.length > seq.length && it.seq.startsWith(seq) }
        return when {
            exato != null -> if (maior) D.Esperar(exato.acao) else D.Ja(exato.acao)
            maior -> D.Talvez
            else -> D.Volume
        }
    }

    /** "--=falar;-+-=parar_tudo" */
    fun ler(t: String): List<Gesto> = t.split(';').mapNotNull {
        val p = it.split('=')
        if (p.size == 2 && Regex("[+-]{2,5}").matches(p[0]) && p[1].isNotBlank()) Gesto(p[0], p[1]) else null
    }.distinctBy { it.seq }
}

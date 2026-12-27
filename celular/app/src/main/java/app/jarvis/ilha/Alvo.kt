package app.jarvis.ilha

import java.text.Normalizer

/**
 * Qual texto da tela é o que ele falou. "clica no vídeo ele foi acusado por hack" acha
 * "ELE FOI ACUSADO POR HACK E OLHA NO QUE DEU! - 12 min": conta as palavras, não a frase igual.
 */
object Alvo {
    private val FORA = setOf("o", "a", "os", "as", "no", "na", "em", "de", "do", "da", "um", "uma", "que", "e", "botao", "video", "esse", "essa",
        "aquele", "primeiro", "clica", "clique", "toca", "abre", "app", "opcao", "escrito")

    /** Põe "novo" no lugar do trecho i..f. Devolve o texto e onde fica o cursor. */
    fun troca(x: String, i: Int, f: Int, novo: String): Pair<String, Int> = (x.substring(0, i) + novo + x.substring(f)) to (i + novo.length)

    fun limpo(s: String) = Normalizer.normalize(s, Normalizer.Form.NFD).replace(Regex("\\p{M}"), "").lowercase().trim()

    private fun palavras(s: String): List<String> {
        val t = limpo(s).split(Regex("[^a-z0-9]+")).filter { it.isNotEmpty() }
        return t.filter { it !in FORA }.ifEmpty { t }
    }

    /** Índice do melhor texto, ou -1 se nada parece o bastante. */
    fun melhor(alvo: String, textos: List<String>): Int {
        val a = limpo(alvo)
        if (a.isEmpty()) return -1
        val limpos = textos.map { limpo(it) }
        limpos.indexOf(a).let { if (it >= 0) return it }
        // contém a frase: o mais curto é o mais certo ("Enviar" antes de "Enviar para todos os contatos")
        limpos.indices.filter { limpos[it].contains(a) }.minByOrNull { limpos[it].length }?.let { return it }
        val quero = palavras(alvo)
        var ganhou = -1; var maior = 0.0
        for ((i, t) in limpos.withIndex()) {
            val tem = palavras(t)
            if (tem.isEmpty()) continue
            val bate = quero.count { q -> tem.any { it == q || (q.length > 4 && it.length > 4 && (it.startsWith(q.dropLast(1)) || q.startsWith(it.dropLast(1)))) } }
            val nota = bate.toDouble() / quero.size - tem.size * 0.002
            if (nota > maior) { maior = nota; ganhou = i }
        }
        return if (maior >= 0.58) ganhou else -1
    }

    /** O link que já abre o app com a busca pronta; nulo = procurar pela lupa do próprio app. */
    fun link(app: String, texto: String, cod: (String) -> String): Pair<String, String>? {
        val a = limpo(app); val q = cod(texto)
        return when {
            "music" in a -> null
            "youtube" in a -> "https://www.youtube.com/results?search_query=$q" to "com.google.android.youtube"
            "spotify" in a -> "spotify:search:$q" to "com.spotify.music"
            "play store" in a || a == "loja" || a == "play" -> "market://search?q=$q" to "com.android.vending"
            "map" in a -> "geo:0,0?q=$q" to "com.google.android.apps.maps"
            a in setOf("google", "chrome", "internet", "navegador") -> "https://www.google.com/search?q=$q" to ""
            else -> null
        }
    }
}

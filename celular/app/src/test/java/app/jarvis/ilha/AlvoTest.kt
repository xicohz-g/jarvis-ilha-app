package app.jarvis.ilha

import org.junit.Assert.*
import org.junit.Test

class AlvoTest {
    private val tela = listOf("Início", "Pesquisar no YouTube", "ELE FOI ACUSADO POR HACK E OLHA NO QUE DEU! - 12 minutos", "Facada RP: o começo de tudo", "Enviar para todos os contatos", "Enviar")
    private fun acha(s: String) = Alvo.melhor(s, tela).let { if (it < 0) "" else tela[it] }

    @Test fun achaPeloJeitoQueElePediu() {      // 22/12: "clica no vídeo ele foi acusado por hack" não achava
        assertEquals(tela[2], acha("ele foi acusado por hack"))
        assertEquals(tela[2], acha("o vídeo acusado de hack"))
        assertEquals(tela[3], acha("facada rp começo"))
        assertEquals("Enviar", acha("enviar"))
        assertEquals("Início", acha("inicio"))
    }

    @Test fun naoTocaNoQueNaoParece() {
        assertEquals("", acha("configurações")); assertEquals("", acha("")); assertEquals("", acha("pagar boleto agora"))
    }

    @Test fun buscaPronta() {
        val cod = { s: String -> s.replace(" ", "+") }
        assertEquals("https://www.youtube.com/results?search_query=facada+rp" to "com.google.android.youtube", Alvo.link("YouTube", "facada rp", cod))
        assertNull(Alvo.link("Instagram", "loja", cod)); assertNull(Alvo.link("YouTube Music", "matue", cod))
    }
}

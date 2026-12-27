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

    @Test fun escreveNoCursor() {
        assertEquals("oi mãe, tudo bem?" to 6, Alvo.troca("oi, tudo bem?", 2, 2, " mãe"))
        assertEquals("oi" to 2, Alvo.troca("oii", 2, 3, ""))
    }

    @Test fun espelhoAjustaAoCaminho() {
        assertEquals(720 to 1560, Ritmo.tamanho(1080, 2340, 720)); assertEquals(1560 to 720, Ritmo.tamanho(2340, 1080, 720))
        assertEquals(480 to 800, Ritmo.tamanho(480, 800, 720))      // nunca aumenta
        val r = Ritmo(); repeat(20) { r.chegou(900) }
        assertEquals(34, r.q); assertEquals(.5f, r.escala, .01f)
        repeat(60) { r.chegou(80) }; assertEquals(72, r.q); assertEquals(1f, r.escala, .001f)
    }

    /** Câmera deitada 6x4 com um canto marcado: em cada giro, o canto tem que cair no lugar certo, na luz e na cor. */
    @Test fun cameraSempreEmPe() {
        val w = 6; val h = 4; val linha = 8
        val y = ByteArray(linha * h) { 99 }; for (r in 0 until h) for (c in 0 until w) y[r * linha + c] = (r * 10 + c).toByte()
        val uv = ByteArray(linha * 2) { 99 }; for (r in 0 until 2) for (c in 0 until 3) { uv[r * linha + c * 2] = (r * 10 + c).toByte(); uv[r * linha + c * 2 + 1] = (50 + r * 10 + c).toByte() }
        val u = uv.copyOfRange(0, uv.size - 1); val v = uv.copyOfRange(1, uv.size)
        fun giro(g: Int, p: Int = 1): Pair<Pair<Int, Int>, ByteArray> { val t = Giro.tamanho(w, h, g, p); return t to ByteArray(t.first * t.second * 3 / 2).also { Giro.nv21(y, linha, u, v, linha, 2, w, h, g, p, it) } }
        val (t0, a) = giro(0); assertEquals(6 to 4, t0); assertEquals(listOf<Byte>(0, 1, 2, 3, 4, 5, 10), a.take(7)); assertEquals(listOf<Byte>(50, 0, 51, 1), a.drop(24).take(4))
        val (t9, b) = giro(90); assertEquals(4 to 6, t9); assertEquals(listOf<Byte>(30, 20, 10, 0, 31), b.take(5)); assertEquals(listOf<Byte>(60, 10, 50, 0, 61, 11), b.drop(24).take(6))
        val (_, c) = giro(180); assertEquals(listOf<Byte>(35, 34), c.take(2)); assertEquals(listOf<Byte>(62, 12), c.drop(24).take(2))
        val (t27, d) = giro(270); assertEquals(4 to 6, t27); assertEquals(listOf<Byte>(5, 15, 25, 35, 4), d.take(5)); assertEquals(listOf<Byte>(52, 2, 62, 12), d.drop(24).take(4))
        val (tm, m) = giro(0, 2); assertEquals(2 to 2, tm); assertEquals(listOf<Byte>(0, 2, 20, 22, 50, 0), m.toList())
        assertEquals(90, Giro.total(90, 0, false)); assertEquals(180, Giro.total(90, 90, false)); assertEquals(180, Giro.total(270, 90, true))
        assertEquals(0, Giro.lado(0, 50)); assertEquals(90, Giro.lado(0, 70)); assertEquals(90, Giro.lado(90, 45)); assertEquals(0, Giro.lado(0, 330)); assertEquals(0, Giro.lado(270, 350))
    }

    @Test fun cameraNaoJuntaAtraso() {
        val f = Fluxo(); var t = 0L
        fun manda(n: Int) = f.pode(t).also { if (it) f.foi(n, t); t += 50 }
        assertTrue(manda(1)); assertTrue(manda(2)); assertFalse(manda(3))        // dois no caminho: espera
        assertEquals(150L, f.chegou(1, t)); assertEquals(3, f.max); assertTrue(manda(3)); assertTrue(manda(4)); assertFalse(manda(5))
        t += 900; assertNotNull(f.chegou(4, t)); assertEquals(1, f.max); assertNull(f.chegou(3, t)); assertTrue(manda(6)); assertFalse(manda(7))
        t += 5000; assertTrue(manda(8))         // a confirmação se perdeu: não trava para sempre
    }

    @Test fun buscaPronta() {
        val cod = { s: String -> s.replace(" ", "+") }
        assertEquals("https://www.youtube.com/results?search_query=facada+rp" to "com.google.android.youtube", Alvo.link("YouTube", "facada rp", cod))
        assertNull(Alvo.link("Instagram", "loja", cod)); assertNull(Alvo.link("YouTube Music", "matue", cod))
    }
}

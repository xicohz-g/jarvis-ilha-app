package app.jarvis.ilha

import org.junit.Assert.*
import org.junit.Test

class TrancaTest {
    private var vale = true
    private var hora = 1_000L
    private fun nova() = Tranca({ vale }, { hora })
    private fun aberta() = nova().apply { apareceu(); perguntou(); respondeu(sim = true, abre = true) }

    @Test fun abrePedindo() {
        val t = nova(); assertTrue(t.fechada); assertFalse(t.devePerguntar())
        t.apareceu(); assertTrue(t.devePerguntar())
        t.perguntou(); assertFalse("não pergunta duas vezes", t.devePerguntar())
        t.respondeu(sim = true, abre = true); assertFalse(t.fechada)
    }

    @Test fun todaVezQueVolta() {
        val t = aberta(); t.sumiu(); assertTrue(t.fechada)
        t.apareceu(); assertTrue(t.devePerguntar())
    }

    @Test fun cancelarNaoInsisteNemAbre() {
        val t = nova(); t.apareceu(); t.perguntou(); t.respondeu(sim = false, abre = true)
        assertTrue(t.fechada); assertFalse(t.devePerguntar())
        t.sumiu(); t.apareceu(); assertTrue(t.devePerguntar())
    }

    @Test fun telaDaSenhaPorCimaNaoViraLaco() {      // em alguns Androids o PIN é outra janela: a do app some e volta
        val t = nova(); t.apareceu(); t.perguntou(); t.sumiu(); t.apareceu()
        assertFalse(t.devePerguntar()); t.respondeu(sim = true, abre = true); assertFalse(t.fechada)
    }

    @Test fun sairComAPerguntaDeOutraCoisaTranca() {
        val t = aberta(); t.perguntou(); t.sumiu(); t.respondeu(sim = false, abre = false)
        assertTrue(t.fechada); t.apareceu(); assertTrue(t.devePerguntar())
    }

    @Test fun outraDigitalNaoAbreATranca() {
        val t = nova(); t.apareceu(); t.perguntou(); t.respondeu(sim = true, abre = false); assertTrue(t.fechada)
    }

    @Test fun fotoNaoPedeDeNovo() {
        val t = aberta(); t.passear(); t.sumiu(); t.apareceu(); assertFalse(t.fechada)
        t.sumiu(); assertTrue("o passeio vale uma vez só", t.fechada)
    }

    @Test fun fotoDemoradaOuAppAbertoDeNovoPede() {
        val t = aberta(); t.passear(); t.sumiu(); hora += Tranca.PASSEIO + 1; t.apareceu(); assertTrue(t.fechada)
        val u = aberta(); u.passear(); u.sumiu(); u.abriramDeNovo(); u.apareceu(); assertTrue(u.devePerguntar())
    }

    @Test fun desligadaOuSemPcNaoPede() {
        vale = false; val t = nova(); t.apareceu(); assertFalse(t.fechada); t.sumiu(); assertFalse(t.fechada)
        vale = true; val u = nova(); vale = false; u.mudouAjuste(); assertFalse(u.fechada)
    }
}

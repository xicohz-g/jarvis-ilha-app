package app.jarvis.ilha

import org.junit.Assert.*
import org.junit.Test
import kotlin.math.abs
import kotlin.math.sin

class ContasTest {
    private val chave = ByteArray(32) { it.toByte() }

    @Test fun mesmasContasDoPC() {   // vetores de testes/test_celular.py
        assertEquals("jie0214f772ab415d78514d0c1ac4f21eef898e06f", Cripto.canal(chave))
        assertEquals("aa6048c6124c7b248427a1a67293fda308414a21416fe00c8837ef76fadf5633", Cripto.prova(chave, "cel", "aa", "bb"))
        val t = "AAAAAAAAAAAAAAAABdogmgte4dGGHiAdsiS0Kz08H5QAXb4UWVlIH7qFT37107E5bn4a-IAntMjx3oNLsq0b8mcUR7BGjObD5gOr5JnhKv0Gu5em"
        val (u, h) = Cripto.decifrar(chave, t)
        assertEquals("https://um-dois.trycloudflare.com", u); assertEquals(1700000000L, h)
        assertThrows(Exception::class.java) { Cripto.decifrar(ByteArray(32), t) }
    }

    @Test fun enderecoSoDoTunel() {
        assertTrue(Cripto.enderecoCerto("https://um-dois.trycloudflare.com"))
        for (u in listOf("http://um.trycloudflare.com", "https://um.trycloudflare.com.golpe.com", "https://golpe.com/a.trycloudflare.com"))
            assertFalse(u, Cripto.enderecoCerto(u))
    }

    @Test fun somVaiEVolta() {
        val x = ShortArray(4000) { (sin(it / 7.0) * 9000).toInt().toShort() }
        val b = ByteArray(4002); MuLaw.escrever(x, 4000, b, 2)
        val y = MuLaw.ler(b, 2)
        assertTrue(x.indices.all { abs(x[it] - y[it]) <= 260 })
        MuLaw.escrever(shortArrayOf(-32768, 32767, 0), 3, b, 0)
        assertEquals(0xff.toByte(), b[2])
    }

    private fun roda(v: Vad, rms: Double, ms: Int): Vad.R { var r = Vad.R.SEGUE; repeat(ms / 40) { if (r == Vad.R.SEGUE) r = v.passo(rms) }; return r }

    @Test fun percebeOFimDaFala() {
        val v = Vad(40)
        assertEquals(Vad.R.SEGUE, roda(v, 80.0, 600)); assertFalse(v.falou)
        assertEquals(Vad.R.SEGUE, roda(v, 3000.0, 1500)); assertTrue(v.falou)
        assertEquals(Vad.R.SEGUE, roda(v, 90.0, 600))           // respirou no meio da frase
        assertEquals(Vad.R.SEGUE, roda(v, 2500.0, 800))
        assertEquals(Vad.R.ACABOU, roda(v, 90.0, 1200))
    }

    /** O defeito do volume − −: o bipe entrava no microfone, valia como fala e a gravação fechava antes de ele falar. */
    @Test fun bipeNaoEFala() {
        val v = Vad(40)
        roda(v, 60.0, 120); roda(v, 1800.0, 160)                 // bipe do alto-falante
        assertEquals(Vad.R.SEGUE, roda(v, 70.0, 1600)); assertFalse(v.falou)     // ele pensa um pouco antes de falar
        assertEquals(Vad.R.SEGUE, roda(v, 900.0, 1500)); assertTrue(v.falou)
        assertEquals(Vad.R.ACABOU, roda(v, 70.0, 1200))
    }

    @Test fun falaComBuracosDeLongeConta() {
        val v = Vad(40); roda(v, 50.0, 640)
        repeat(6) { roda(v, 260.0, 80); roda(v, 60.0, 40) }      // voz baixa, cortada entre as sílabas
        assertTrue(v.falou)
        val e = Vad(40); roda(e, 50.0, 800); roda(e, 5000.0, 120); roda(e, 50.0, 400); assertFalse("estalo", e.falou)
    }

    @Test fun lugarBarulhentoOuMudo() {
        assertEquals(Vad.R.NADA, roda(Vad(40), 60.0, 9000))
        assertEquals(Vad.R.NADA, roda(Vad(40), 550.0, 9000))    // ventilador constante não é fala
        val v = Vad(40); roda(v, 550.0, 800); roda(v, 4000.0, 1000)
        assertEquals(Vad.R.ACABOU, roda(v, 550.0, 1500))
        val b = Vad(40); roda(b, 60.0, 400); roda(b, 420.0, 800); assertTrue("fala baixinha", b.falou)
    }

    @Test fun cliques() {
        val g = Cliques.ler("--=falar;---=recado;+-+=parar_tudo;x=y;-=nada")
        assertEquals(3, g.size)
        assertEquals(Cliques.D.Talvez, Cliques.decidir("-", g))
        assertEquals(Cliques.D.Esperar("falar"), Cliques.decidir("--", g))
        assertEquals(Cliques.D.Ja("recado"), Cliques.decidir("---", g))
        assertEquals(Cliques.D.Volume, Cliques.decidir("++", g))
    }
}

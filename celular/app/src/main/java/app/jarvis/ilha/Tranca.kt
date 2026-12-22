package app.jarvis.ilha

/**
 * Quando a janela pede a digital: toda vez que o app abre ou volta para a frente.
 * Só regras aqui (sem Android), para dar para testar. Quem mostra e quem lê a digital é a Tela.
 */
class Tranca(private val vale: () -> Boolean, private val agora: () -> Long) {
    var fechada = vale(); private set
    /** A digital está na tela agora. */
    var perguntando = false; private set
    private var visivel = false
    private var recusou = false
    private var passeio = 0L

    /** Abriu a câmera ou a galeria por dentro do app: a volta não pede de novo, se for logo. */
    fun passear() { passeio = agora() }
    fun voltou() { passeio = 0 }

    fun apareceu() {
        visivel = true
        if (passeio > 0 && agora() - passeio > PASSEIO) fechar()
        passeio = 0
    }

    fun sumiu() {
        visivel = false
        if (!perguntando) recusou = false
        if (!perguntando && passeio == 0L) fechar()
    }

    /** Tocaram no ícone de novo enquanto a câmera estava aberta: é uma abertura, não a volta. */
    fun abriramDeNovo() { if (passeio > 0) { passeio = 0; fechar() } }

    private fun fechar() { fechada = vale() }

    /** Cancelou: espera o toque no botão, em vez de ficar insistindo. */
    fun devePerguntar() = fechada && visivel && !perguntando && !recusou
    fun perguntou() { perguntando = true; recusou = false }

    /** Fim de qualquer pergunta da digital. [abre]: era a da entrada. */
    fun respondeu(sim: Boolean, abre: Boolean) {
        perguntando = false
        if (sim && abre) fechada = false
        if (!sim && abre) recusou = true
        if (!visivel) { recusou = false; fechar() }      // saiu do app com a pergunta aberta
    }

    fun mudouAjuste() { if (!vale()) fechada = false }

    companion object { const val PASSEIO = 3 * 60_000L }
}

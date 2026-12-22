"""Ele reclama, o Jarvis oferece e muda; e a primeira vez de quem acabou de instalar."""
import pytest

import ajustar
import cerebro
import cerebros
import dados
import ferramentas
import servidor


@pytest.fixture
def eventos(pasta, monkeypatch):
    ev = []
    monkeypatch.setattr(servidor, "publicar", lambda t, d=None: ev.append((t, d)))
    monkeypatch.setattr(servidor, "_ANTES", [])
    monkeypatch.setattr(servidor, "HOST", None)
    return ev


@pytest.mark.parametrize("nome,valor,sec,campo,v", [
    ("respostas", "mais curtas", "conversar", "tamanho", "curto"), ("respostas", "com mais detalhes", "conversar", "tamanho", "detalhado"),
    ("jeito", "sério", "conversar", "tom", "serio"), ("voz", "Kore", "cerebro", "voz_live", "Kore"), ("tema", "claro", "ajustes", "tema", "claro"),
    ("cor", "Verde", "mascote", "olhos", "#4BE38B"), ("falar_primeiro", "não", "ajustes", "iniciativa", False), ("volume da voz", "40%", "ajustes", "volume", 40),
    ("ilha_em_tela_cheia", "nao", "entalho", "esconder_tela_cheia", True), ("apelido", "", "conversar", "apelido", "")])
def test_muda_o_que_ele_pediu(eventos, nome, valor, sec, campo, v):
    r = servidor.executar({"tipo": "ajuste", "nome": nome, "texto": valor})
    assert dados.ler()[sec][campo] == v and isinstance(r, str) and r
    assert eventos[-1][0] in (sec, "config")


def test_desfaz(eventos):
    antes = dados.ler()["conversar"]["tamanho"]
    servidor.mudar_ajuste("respostas", "detalhado")
    servidor.mudar_ajuste("desfazer", None)
    assert dados.ler()["conversar"]["tamanho"] == antes
    assert "Não mudei nada" in servidor.mudar_ajuste("desfazer", None)


def test_regra_soma_e_apaga(eventos):
    servidor.mudar_ajuste("regra", "Não me chame de senhor")
    servidor.mudar_ajuste("regra", "Sem piada de manhã")
    assert "senhor" in dados.ler()["conversar"]["regras"] and "piada" in dados.ler()["conversar"]["regras"]
    assert "senhor" in ferramentas.SISTEMA.format(**cerebro._contexto(dados.ler(), set()))
    servidor.mudar_ajuste("regra", "")
    assert dados.ler()["conversar"]["regras"] == ""


def test_nao_mexe_no_que_e_seguranca(eventos):
    for n in ("cofre", "rosto", "tranca", "chave", "celular", "conexoes"):
        with pytest.raises(ValueError):
            servidor.mudar_ajuste(n, "nao")
    assert not {s for s, *_ in ajustar.LISTA.values()} - {"entalho", "conversar", "ajustes", "cerebro", "mascote", "perfil"}


def test_a_ia_sabe_oferecer(pasta):
    s = ferramentas.SISTEMA
    assert "Se quiser, eu tiro ela da" in s and "Nunca ofereça duas coisas" in s
    d = next(f for f in ferramentas.lista(set(), []) if f["nome"] == "fazer")["descricao"]
    assert all(n in d for n in ajustar.LISTA)


def test_so_mostra_o_que_tem_uso(pasta):
    u = servidor._em_uso()
    assert u["cofre"] == 0 and u["celular"] == 0


def test_primeira_vez_confere_a_chave(eventos, monkeypatch):
    monkeypatch.setattr(dados, "pasta_agente", lambda: None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert not cerebro.tem_chave()
    assert "não parece" in servidor._comecar({"nome": "Bia", "chave": "abc"})["erro"]
    import io
    import urllib.error
    import urllib.request
    pedidos = []

    def recusa(req, timeout=0):
        pedidos.append(req)
        raise urllib.error.HTTPError(req.full_url, 400, "x", {}, io.BytesIO())
    monkeypatch.setattr(urllib.request, "urlopen", recusa)
    assert "não aceitou" in servidor._comecar({"chave": "x" * 39})["erro"] and not cerebro.tem_chave()
    assert "x" * 39 not in pedidos[0].full_url                     # a chave vai no cabeçalho, nunca no endereço
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"{}"))
    r = servidor._comecar({"nome": "Bia", "chave": " " + "y" * 39 + "\n"})
    assert r == {"ok": True, "tem_chave": True} and cerebro.chaves() == ["y" * 39] and dados.ler()["perfil"]["nome"] == "Bia"
    assert not (dados.PASTA / "estado.json").read_text(encoding="utf-8").count("y" * 39)
    assert next(c for c in cerebros.estado_lista() if c["id"] == "gemini_live")["pronto"]


def test_versao_instalada_acha_o_jarvis_antigo(pasta, tmp_path):
    a = tmp_path / "agente"
    (a / "jarvis-x/motor/config").mkdir(parents=True)
    (a / "jarvis-x/nucleo/.venv").mkdir(parents=True)
    (a / "jarvis-x/motor/config/api_keys.json").write_text('{"gemini_api_key": "k1", "gemini_keys": ["k2", "k1"]}', encoding="utf-8")
    (dados.PASTA / "raiz.txt").write_text(str(a), encoding="utf-8")
    assert dados.pasta_agente() == a and cerebro.chaves()[-2:] == ["k1", "k2"]


def test_celular_busca_e_selfie():
    import celular_mao
    assert celular_mao.montar({"acao": "buscar", "alvo": "YouTube", "texto": "Facada RP"}) == {"acao": "buscar", "alvo": "YouTube", "texto": "Facada RP"}
    with pytest.raises(ValueError):
        celular_mao.montar({"acao": "buscar", "alvo": "YouTube"})
    pedidos = []
    orig, celular_mao._mandar = celular_mao._mandar, lambda d, e=0: pedidos.append(d) or {"texto": "x"}
    try:
        for tela, frente in ((False, True), (False, False), (True, False)):
            with pytest.raises(RuntimeError):
                celular_mao.foto(tela, frente)
    finally:
        celular_mao._mandar = orig
    assert pedidos == [{"acao": "foto", "frente": True}, {"acao": "foto", "frente": False}, {"acao": "print"}]


def test_reclamacao_espera_o_sim():
    ilha, curto = {"tipo": "ilha", "cmd": "desligar"}, {"tipo": "ajuste", "nome": "respostas", "texto": "curto"}
    for f in ("Jarvis, não tô gostando dessa ilha na tela", "essa ilha é muito grande para mim", "essa ilha me atrapalha", "que ilha feia"):
        assert "AINDA NÃO FIZ" in ajustar.so_reclamou(f, ilha), f
    for f in ("você fala demais", "você sempre fala muito"):
        assert "AINDA NÃO FIZ" in ajustar.so_reclamou(f, curto), f
    for f in ("pode", "quero", "tira a ilha", "não gosto dessa ilha, tira ela daí", "desativar ilha", "fala mais baixo", "para de falar demais", ""):
        assert ajustar.so_reclamou(f, ilha) == "" == ajustar.so_reclamou(f, curto), f
    assert ajustar.so_reclamou("não gostei dessa música", {"tipo": "musica"}) == ""       # só segura o que muda o meu jeito

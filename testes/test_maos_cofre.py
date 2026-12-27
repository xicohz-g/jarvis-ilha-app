"""Fase 4: mãos, cofre, operador, qualquer IA."""
import http.server
import json
import threading
import time

import pytest

import cofre
import maos


# ---------------- mãos ----------------
class SisFalso:
    def __init__(self):
        self.log = []

    def tela(self):
        return 0, 0, 1920, 1080

    def mouse(self, x, y):
        self.log.append(("mouse", x, y))

    def botao(self, q, b):
        self.log.append((q, b))

    def roda(self, n):
        self.log.append(("roda", n))

    def teclas(self, e):
        self.log.append(("teclas", e))

    def janelas(self):
        return [{"id": 1, "titulo": "Bloco de Notas", "frente": True, "min": False}, {"id": 2, "titulo": "Música – Spotify", "frente": False, "min": False}]

    def janela(self, h, c):
        self.log.append((c, h))

    def volume(self, valor=None, mudo=None):
        self.v = getattr(self, "v", 40) if valor is None else valor
        return round(self.v), bool(mudo)

    def lixeira(self, p):
        self.log.append(("lixeira", p))
        return True


@pytest.fixture
def sis(monkeypatch):
    s = SisFalso()
    monkeypatch.setattr(maos, "_sis", s)
    return s


def test_ponto_fora_da_tela(sis):
    with pytest.raises(ValueError):
        maos.clicar(5000, 10)
    maos.clicar(100, 200)
    assert ("mouse", 100, 200) in sis.log


def test_digitar_unicode():
    ev = maos.eventos_unicode("ç😀\n")
    assert ev[0] == (0, ord("ç"), 4) and ev[1][2] == 6
    assert len(ev) == 2 + 4 + 2 and ev[-2][0] == 0x0D


def test_atalho():
    assert [e[0] for e in maos.eventos_atalho("ctrl+shift+t")][:3] == [0x11, 0x10, ord("T")]
    for ruim in ("ctrl+alt+del", "shift+delete", "", "ctrl+banana"):
        with pytest.raises(ValueError):
            maos.eventos_atalho(ruim)


def test_janela_e_volume(sis):
    assert "Spotify" in maos.fazer({"acao": "focar", "alvo": "musica"})
    assert ("focar", 2) in sis.log
    assert maos.fazer({"acao": "volume", "valor": "+15"}) == "Volume em 55%."
    assert maos.fazer({"acao": "volume", "valor": "300"}) == "Volume em 100%."



def test_arquivos_mover_ler(tmp_path, sis, monkeypatch):
    monkeypatch.setattr(maos, "_livre", lambda c: __import__("pathlib").Path(c))
    a = tmp_path / "x.csv"
    a.write_text("nome,valor\nana,3\n", encoding="utf-8")
    assert "ana | 3" in maos.ler_arquivo(str(a))
    d = maos.mover_arquivo(str(a), str(tmp_path / "nova"))
    assert d.endswith("x.csv") and not a.exists()
    a.write_text("outro", encoding="utf-8")
    with pytest.raises(FileExistsError):
        maos.mover_arquivo(str(a), str(tmp_path / "nova"))
    with pytest.raises(PermissionError):
        maos.fazer({"acao": "lixeira", "alvo": str(a)})
    assert "Lixeira" in maos.fazer({"acao": "lixeira", "alvo": str(a), "confirmado": True})


@pytest.mark.parametrize("p", ["C:/Windows/System32/x", "~/.ssh/id_rsa", "C:/", str(maos.PASTA_DADOS / "nucleo.token"),
                               "C:/x/api_keys.json"])
def test_lugares_proibidos(p):
    with pytest.raises(PermissionError):
        maos._livre(p)


# ---------------- cofre ----------------
SENHA = "S3nha!muito-secreta"


def test_cofre_nao_grava_senha(pasta):
    l = cofre.guardar("https://www.Google.com/login", "eu@x.com", SENHA)
    assert l["site"] == "google.com" and "senha" not in l
    assert SENHA not in (pasta / "cofre.json").read_text(encoding="utf-8")
    assert SENHA not in json.dumps(cofre.listar())


def test_mesmo_site():
    assert cofre.mesmo_site("google.com", "https://accounts.google.com/x")
    for golpe in ("https://google.com.golpe.net/", "https://meugoogle.com/", "https://golpe.net/google.com", "", "notgoogle.com"):
        assert not cofre.mesmo_site("google.com", golpe)


def test_niveis(pasta):
    l = cofre.guardar("site.com", "eu", SENHA)
    assert not cofre.liberado(l["id"], "t1")
    with pytest.raises(PermissionError):
        cofre.preencher(l["id"], "t1", "senha", lambda t: None)
    cofre.liberar(l["id"], "t1")
    visto = []
    assert cofre.preencher(l["id"], "t1", "senha", visto.append, "entrar") == "preenchido"
    assert visto == [SENHA] and not cofre.liberado(l["id"], "t2")
    assert cofre.usos()[0]["para"] == "entrar" and SENHA not in json.dumps(cofre.usos())
    cofre.mudar_nivel(l["id"], "uma_vez")
    assert cofre.liberado(l["id"], "t3") and cofre.liberado(l["id"], "t3")
    assert not cofre.liberado(l["id"], "t4")            # gastou
    cofre.liberar(l["id"], "t5", sempre=True)
    assert cofre.liberado(l["id"], "t6")
    cofre.revogar()
    assert not cofre.liberado(l["id"], "t5") and not cofre.liberado(l["id"], "t6")


def test_liberacao_vence(pasta, monkeypatch):
    l = cofre.guardar("site.com", "eu", SENHA)
    cofre.liberar(l["id"], "t1")
    agora = time.time()
    monkeypatch.setattr(cofre.time, "time", lambda: agora + 31 * 60)
    assert not cofre.liberado(l["id"], "t1")


def test_pagamento_nunca_vira_regra(pasta):
    l = cofre.guardar("nubank.com.br", "eu", SENHA, categoria="comum", nivel="regra")
    assert l["categoria"] == "pagamento" and l["nivel"] == "perguntar"
    for n in ("regra", "uma_vez"):
        with pytest.raises(PermissionError):
            cofre.mudar_nivel(l["id"], n)
    cofre.liberar(l["id"], "t1", sempre=True)
    cofre.preencher(l["id"], "t1", "usuario", lambda t: None)
    cofre.preencher(l["id"], "t1", "senha", lambda t: None)
    assert not cofre.liberado(l["id"], "t1")            # um uso só
    assert cofre.listar()[0]["nivel"] == "perguntar"


def test_erro_ao_digitar_nao_vaza(pasta):
    l = cofre.guardar("site.com", "eu", SENHA, nivel="regra")

    def quebra(t):
        raise ValueError("falhou com " + t)
    with pytest.raises(RuntimeError) as e:
        cofre.preencher(l["id"], "t", "senha", quebra)
    assert SENHA not in str(e.value) and e.value.__cause__ is None


def test_cofre_windows_de_verdade(pasta, monkeypatch):
    monkeypatch.setattr(cofre, "CHAVEIRO", None)
    monkeypatch.setattr(cofre, "SERVICO", "JarvisIlha/teste-automatico")
    l = cofre.guardar("exemplo-teste.com", "teste", "ção-1", nivel="regra")
    try:
        v = []
        cofre.preencher(l["id"], "t", "senha", v.append)
        assert v == ["ção-1"]
    finally:
        cofre.apagar(l["id"])
    import keyring
    assert keyring.get_password("JarvisIlha/teste-automatico", l["id"]) is None


# ---------------- operador ----------------
class SupFalsa:
    nome = "navegador"

    def __init__(self, nomes=None, foco=None, url="https://site.com/login"):
        self.nomes, self._foco, self.url, self.log = nomes or {}, foco or {}, url, []

    def foto(self): return b"jpg"
    def onde(self): return self.url
    def endereco(self): return self.url
    def nome_em(self, x, y): return self.nomes.get((x, y), "")
    def foco(self): return {"tipo": "", "nome": "", "busca": False, "varias": False, "envia": "", **self._foco}
    def clicar(self, *a): self.log.append(("clicar", *a[:2]))
    def digitar(self, t): self.log.append(("digitar", t))
    def tecla(self, t): self.log.append(("tecla", t))
    def rolar(self, *a): self.log.append(("rolar",))
    def abrir(self, a): self.log.append(("abrir", a))
    def conferir_login(self, l, c): return "" if cofre.mesmo_site(l["site"], self.url) else "endereço errado"
    def campo_login(self, l, c): return lambda t: self.log.append(("cofre", t))
    def senha_visivel(self): return False
    def marcar_senhas(self): pass


class G:
    def __init__(self, sim=True, resp="", para=99):
        self.sim, self.resp, self.pedidos, self.n, self.para = sim, resp, [], 0, para

    def passo(self, t, p): self.n += 1
    def pedir(self, tipo, titulo, detalhe=""): self.pedidos.append((tipo, titulo)); return self.sim, self.resp
    def perguntar(self, t): return "123"
    def parar(self): return self.n >= self.para
    def recados(self): return []


def _rodar(acoes, sup, g, **k):
    import operador
    fila_, vistos = list(acoes), []

    def ia(s, p, i):
        vistos.append(p)
        return json.dumps(fila_.pop(0) if fila_ else {"acao": "esperar", "segundos": 0})
    r = operador.rodar("objetivo", "t1", g, web=sup, tela=sup, modelo=ia, **k)
    return r, vistos


ABRE = {"acao": "abrir_site", "url": "https://site.com"}


def test_operador_chega_no_pronto(pasta):
    s, g = SupFalsa({(10, 10): "Ver mais"}), G()
    r, _ = _rodar([ABRE, {"acao": "clicar", "x": 10, "y": 10}, {"acao": "pronto", "resultado": "42"}], s, g)
    assert r == {"ok": True, "resultado": "42", "passos": "abrir site https://site.com > clicar"} and not g.pedidos


@pytest.mark.parametrize("nome,tipo", [("Enviar", "acao"), ("Finalizar compra", "pagar"), ("Excluir conta", "acao"),
                                       ("Publicar agora", "acao"), ("Pay now", "pagar"), ("Autorizar", "acao")])
def test_operador_pede_sim_mesmo_sem_a_ia_avisar(pasta, nome, tipo):
    s, g = SupFalsa({(10, 10): nome}), G(sim=False)
    r, vistos = _rodar([ABRE, {"acao": "clicar", "x": 10, "y": 10, "alvo": "botão azul", "arriscada": False},
                        {"acao": "desistir", "resultado": "não deu"}], s, g)
    assert g.pedidos[0][0] == tipo and ("clicar", 10, 10) not in s.log
    assert "NÃO" in vistos[-1]


def test_operador_enter_em_chat_pede(pasta):
    s, g = SupFalsa(foco={"tipo": "textarea", "nome": "Mensagem"}), G(sim=False)
    _rodar([ABRE, {"acao": "tecla", "tecla": "enter"}, {"acao": "pronto"}], s, g)
    assert g.pedidos and ("tecla", "enter") not in s.log
    s, g = SupFalsa(foco={"tipo": "search", "nome": "Pesquisar", "busca": True}), G(sim=False)
    _rodar([ABRE, {"acao": "tecla", "tecla": "enter"}, {"acao": "pronto"}], s, g)
    assert not g.pedidos and ("tecla", "enter") in s.log


def test_operador_para_e_limite(pasta):
    assert "Parei" in _rodar([ABRE], SupFalsa(), G(para=1))[0]["resultado"]
    assert "limite" in _rodar([ABRE], SupFalsa(), G(), max_passos=3)[0]["resultado"]


def test_operador_login_sem_ia_ver(pasta):
    cofre.guardar("site.com", "eu@x.com", SENHA)
    s, g = SupFalsa(), G()
    r, vistos = _rodar([ABRE, {"acao": "usar_login", "campo": "usuario"}, {"acao": "usar_login", "campo": "senha"},
                        {"acao": "pronto", "resultado": "entrei"}], s, g)
    assert ("cofre", SENHA) in s.log and len(g.pedidos) == 1 and g.pedidos[0][0] == "senha"
    assert SENHA not in "".join(vistos) + json.dumps(r)
    import registro
    assert SENHA not in json.dumps(registro.ultimos(200))


def test_operador_nao_usa_login_em_site_errado(pasta):
    cofre.guardar("site.com", "eu", SENHA, nivel="regra")
    s = SupFalsa(url="https://site.com.golpe.net/")
    _, vistos = _rodar([ABRE, {"acao": "usar_login", "campo": "senha"}, {"acao": "pronto"}], s, G())
    assert not [x for x in s.log if x[0] == "cofre"] and "não tem login" in vistos[-1]


def test_operador_mostrar_senha_bloqueado(pasta):
    cofre.guardar("site.com", "eu", SENHA, nivel="regra")
    s = SupFalsa({(5, 5): "Mostrar senha"})
    _rodar([ABRE, {"acao": "usar_login", "campo": "senha"}, {"acao": "clicar", "x": 5, "y": 5}, {"acao": "pronto"}], s, G())
    assert ("clicar", 5, 5) not in s.log


# ---------------- navegador de verdade (Chrome, sem janela) ----------------
PAGINA_IA = """<main><div id=c></div><textarea style="width:400px;height:60px" id=t></textarea></main><script>
t.onkeydown=e=>{if(e.key!='Enter')return;e.preventDefault();const p=t.value;t.value='';c.innerHTML+='<p>'+p+'</p>';
const r=document.createElement('p');c.append(r);let i=0;const s='A resposta é quarenta e dois. Fim.';
const k=setInterval(()=>{r.textContent=s.slice(0,i+=4);if(i>s.length)clearInterval(k)},60)}</script>"""
PAGINA_LOGIN = """<form onsubmit="document.title='foi:'+u.value+':'+s.value.length;return false"><input id=u style="position:fixed;left:0;top:0;width:400px;height:80px">
<input id=s type=password style="position:fixed;left:0;top:100px;width:400px;height:80px">
<button style="position:fixed;left:0;top:200px;width:400px;height:80px">Enviar pedido</button></form>"""


@pytest.fixture(scope="module")
def site():
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_GET(self):
            b = (PAGINA_LOGIN if "login" in self.path else PAGINA_IA).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}"
    s.shutdown()


@pytest.fixture(scope="module")
def nav(tmp_path_factory):
    import navegador
    if not navegador._chrome():
        pytest.skip("sem Chrome")
    n = navegador.Navegador(tmp_path_factory.mktemp("perfil"), invisivel=True, local=True)
    yield n
    n.fechar()


def test_ia_pelo_navegador(pasta, site, nav, monkeypatch):
    import ias_web
    monkeypatch.setattr(ias_web, "achar", lambda i: {"id": "falsa", "nome": "IA Falsa", "tipo": "web", "endereco": site, "caixa": ""})
    assert ias_web.perguntar("falsa", "quanto é seis vezes sete?", nav=nav, quieto=1.2) == "A resposta é quarenta e dois. Fim."


def test_web_de_verdade(pasta, site, nav, monkeypatch):
    import superficies
    w = superficies.Web(nav)
    w.abrir(site + "/login")
    assert "Enviar pedido" in w.nome_em(100, 300) and w.foto()[:2] == b"\xff\xd8"
    monkeypatch.setattr(cofre, "dominio", lambda s: "teste.com")
    l = cofre.guardar("teste.com", "ana", SENHA, nivel="regra")
    w.clicar(100, 50)
    assert "não está selecionado" in w.conferir_login(l, "senha")
    with pytest.raises(RuntimeError):         # campo comum: a senha não entra
        cofre.preencher(l["id"], "t", "senha", w.campo_login(l, "senha"))
    cofre.preencher(l["id"], "t", "usuario", w.campo_login(l, "usuario"))
    w.clicar(100, 175)
    assert w.conferir_login(l, "senha") == ""
    w.marcar_senhas()
    cofre.preencher(l["id"], "t", "senha", w.campo_login(l, "senha"))
    assert not w.senha_visivel()
    nav.fazer(lambda n: n.pagina().evaluate("s.type='text'"))
    assert w.senha_visivel()
    w.clicar(100, 300)
    assert w.onde().startswith(f"foi:ana:{len(SENHA)}")


def test_navegador_nao_abre_o_jarvis():
    import navegador
    for u in ("http://127.0.0.1:8790/api", "localhost:8795", "http://[::1]:8790"):
        with pytest.raises(PermissionError):
            navegador.endereco_ok(u)
    with pytest.raises(ValueError):
        navegador.endereco_ok("file:///c:/x")


def test_fichas(pasta):
    import ias_web
    assert {"chatgpt", "gemini"} <= {f["id"] for f in ias_web.fichas()}
    ias_web.aprender("Kimi IA", "www.kimi.com", "textos\nlongos")
    f = ias_web.achar("kimi")
    assert f["tipo"] == "web" and f["endereco"] == "https://www.kimi.com" and f["bom_para"] == "textos longos"


# ---------------- gerente com mãos ----------------
def _espera(fn, s=8):
    fim = time.time() + s
    while time.time() < fim:
        r = fn()
        if r:
            return r
        time.sleep(0.05)
    raise AssertionError("não aconteceu")


def test_tarefa_do_pc_com_sim_e_pergunta(pasta, monkeypatch):
    import executores
    import fila
    import gerente

    def fazer(t):
        g = executores._Ganchos(t["id"])
        sim, r = g.pedir("senha", "Usar o login?")
        return {"ok": sim, "resultado": r + "/" + g.perguntar("qual código?")}
    monkeypatch.setattr(executores, "_fazer", fazer)
    t = gerente.receber("abre o site e vê o saldo", quem="auto", esperar=True)
    assert t["quem"] == "pc" and t["estado"] == "na_fila"
    gerente.passo_trabalhador()
    a = _espera(lambda: fila.aprovacoes_pendentes(t["id"]))[0]
    gerente.decidir(a["id"], True, "sempre")
    _espera(lambda: fila.pegar(t["id"])["estado"] == "esperando_resposta")
    assert gerente.responder(t["id"], "9988")["ok"]
    f = _espera(lambda: (lambda x: x if x["estado"] == "pronta" else None)(fila.pegar(t["id"])))
    assert f["entrega"]["resumo"] == "sempre/9988"


def test_parar_tudo_solta_quem_espera(pasta, monkeypatch):
    import executores
    import fila
    import gerente
    fim = []
    monkeypatch.setattr(executores, "_fazer", lambda t: fim.append(executores._Ganchos(t["id"]).pedir("pagar", "Pagar?")) or {"ok": True, "resultado": "x"})
    t = gerente.receber("compra um negócio", quem="pc", esperar=True)
    gerente.passo_trabalhador()
    _espera(lambda: fila.aprovacoes_pendentes(t["id"]))
    assert gerente.parar_tudo()["parados"] == 1
    _espera(lambda: fim)
    assert fim[0][0] is False and fila.pegar(t["id"])["estado"] == "cancelada"


def test_reinicio_nao_repete_maos(pasta):
    import fila
    import gerente
    t = fila.criar("manda msg", quem="pc")
    fila.mudar(t["id"], estado="rodando")
    gerente.ligar()
    assert fila.pegar(t["id"])["estado"] == "falhou"


def test_banco_antigo_ganha_colunas(pasta):
    import sqlite3
    import fila
    c = sqlite3.connect(pasta / "fila.db")
    c.executescript(fila._ESQUEMA.replace(", quem TEXT DEFAULT 'claude_code', anexos TEXT", ""))
    c.execute("INSERT INTO tarefas (id, estado, criada) VALUES ('a','pronta',1)")
    c.commit()
    c.close()
    assert fila.pegar("a")["quem"] == "claude_code" and fila.pegar("a")["anexos"] == []


@pytest.mark.parametrize("cmd", ["curl http://localhost:8790/api/nucleo/aprovacao/1", "cmdkey /list", "python -c \"import keyring\"",
                                 "curl 127.0.0.1:8797/x"])
def test_claude_nao_mexe_no_cofre(cmd):
    import politica
    assert politica.decidir("Bash", {"command": cmd}, "C:/p")["decisao"] == "negar"


def test_cada_trabalho_na_sua_aba(nav, site):
    juntos, vistos = threading.Barrier(2, timeout=20), {}

    def um(nome):
        with nav.trabalho(nome):
            nav.fazer(lambda n: n.ir(f"{site}/{nome}"), 40)
            juntos.wait()
            time.sleep(0.2)
            vistos[nome] = nav.fazer(lambda n: n.pagina().url, 20)
    ts = [threading.Thread(target=um, args=(n,)) for n in ("aaa", "bbb")]
    [t.start() for t in ts]
    [t.join(60) for t in ts]
    assert vistos == {"aaa": f"{site}/aaa", "bbb": f"{site}/bbb"}

"""Eu falo e ele faz: comando simples na hora, trabalhos ao mesmo tempo e IA travada que não segura ninguém."""
import threading
import time

import pytest

import executores
import fila
import gerente
import operador
import rapido
import superficies
import visao

APPS = [{"nome": n, "id": n} for n in ("Steam", "Steam Support Center", "Discord", "Google Chrome", "Mapa de Caracteres",
                                       "Counter-Strike 2", "Calculadora")]


@pytest.fixture
def mundo(monkeypatch):
    import maos
    import recursos
    import sistema
    feito = []
    monkeypatch.setattr(recursos, "mapear", lambda forcar=False: {"apps": APPS})
    monkeypatch.setattr(sistema, "abrir", lambda a: feito.append(("abrir", a)) or True)
    monkeypatch.setattr(sistema, "tecla_midia", lambda c: feito.append(("musica", c)))
    monkeypatch.setattr(maos, "fazer", lambda a: feito.append((a["acao"], a.get("valor") or a.get("alvo") or "")) or "Feito.")
    return feito


@pytest.mark.parametrize("fala,fez", [
    ("Abra a steam", [("abrir", "Steam")]),
    ("Jarvis, abre a Steam por favor!", [("abrir", "Steam")]),
    ("abre a steam e o discord", [("abrir", "Steam"), ("abrir", "Discord")]),
    ("abre o chrome e coloca o volume em 30%", [("abrir", "Google Chrome"), ("volume", "30")]),
    ("abre o youtube", [("abrir", "https://www.youtube.com")]),
    ("aumenta o volume", [("volume", "+15")]),
    ("abaixa o som para 20", [("volume", "20")]),
    ("fecha o chrome e a steam", [("fechar_janela", "Google Chrome"), ("fechar_janela", "Steam")]),
    ("tira o som", [("mudo", "sim")]),
    ("pausa a música e bloqueia o pc", [("musica", "pausar"), ("bloquear", "")]),
])
def test_faz_na_hora(mundo, fala, fez):
    assert rapido.tentar(fala)
    assert mundo == fez


@pytest.mark.parametrize("fala", [
    "não abre a steam", "abre a steam amanhã às 8", "abre o mapa", "fecha a aba", "fecha o pedido", "faz um site de academia",
    "abre o discord e manda oi pro João", "entra no gmail e vê se chegou algo", "abre a conta do cliente", "apaga a pasta fotos", ""])
def test_na_duvida_nao_mexe(mundo, fala):
    assert rapido.tentar(fala) is None and mundo == []


def test_ia_nao_passa_acao_estranha(mundo):
    assert rapido.da_ia([{"tipo": "abrir", "alvo": "steam"}])[0]["alvo"] == "Steam"
    for ruim in ({"tipo": "abrir", "alvo": "C:/x.bat"}, {"tipo": "abrir", "alvo": "file:///c:/x"}, {"tipo": "pc", "acao": "lixeira", "alvo": "x"},
                 {"tipo": "pc", "acao": "digitar"}, {"tipo": "outra"}, "x"):
        assert rapido.da_ia([{"tipo": "abrir", "alvo": "steam"}, ruim]) == []


def test_portao_nao_cria_trabalho_para_abrir(pasta, mundo):
    t0 = time.time()
    assert gerente.na_hora("abre a steam", "auto") == "Abri Steam."
    assert time.time() - t0 < 1 and fila.listar() == []
    assert gerente.na_hora("abre a steam", "auto", ["foto.jpg"]) is None
    assert gerente.na_hora("abre a steam", "chatgpt") is None


def test_ia_resolve_do_jeito_rapido(pasta, mundo, monkeypatch):
    monkeypatch.setattr(executores, "ROTEADOR", lambda i: [{"tipo": "abrir", "alvo": "Steam", "nome": "Steam"}])
    t = gerente.receber("queria jogar um pouco, liga a loja da valve", quem="auto", esperar=True)
    assert t["estado"] == "pronta" and t["resultado"] == "Abri Steam." and mundo == [("abrir", "Steam")]


def test_trabalhos_ao_mesmo_tempo(pasta, monkeypatch):
    juntos, solta = threading.Barrier(4, timeout=10), threading.Event()

    def fazer(t):
        juntos.wait()            # só passa se os quatro estiverem rodando juntos
        solta.wait(10)
        return {"ok": True, "resultado": "x"}
    monkeypatch.setattr(executores, "_fazer", fazer)
    ts = [gerente.receber(f"entra no site {i}", quem="pc", esperar=True) for i in range(5)]
    gerente.passo_trabalhador()
    time.sleep(0.3)
    assert sorted(fila.pegar(t["id"])["estado"] for t in ts) == ["na_fila"] + ["rodando"] * 4
    solta.set()
    fim = time.time() + 10
    while executores.ativas and time.time() < fim:
        time.sleep(0.05)
    assert not juntos.broken


def test_claude_nao_abre_dois_na_mesma_pasta(pasta, monkeypatch):
    comecou = []
    monkeypatch.setattr(gerente, "_iniciar", lambda t: comecou.append(t["ideia"]))
    for ideia, p in (("a", "C:/p/loja"), ("b", "C:/p/loja/sub"), ("c", "C:/p/outra"), ("d", "C:/p/mais")):
        fila.mudar(fila.criar(ideia, "pc", p, "claude_code")["id"], estado="na_fila")
        time.sleep(0.01)
    gerente.passo_trabalhador()
    assert comecou == ["a", "c", "d"]


def test_mouse_e_um_so():
    a, b = superficies.Tela(), superficies.Tela()
    a.pegar()
    with pytest.raises(InterruptedError):
        b.pegar(lambda: True)
    a.soltar()
    b.pegar()
    b.soltar()
    assert superficies.MESA.acquire(blocking=False)
    superficies.MESA.release()


def test_modelo_travado_nao_segura(monkeypatch):
    import cota

    def chamar(t):
        if t[1] == "lento":
            time.sleep(5)
        if t[1] == "quebrado":
            raise RuntimeError("503 UNAVAILABLE")
        return "ok " + t[1]
    t0 = time.time()
    assert visao._corrida([("chave0", "quebrado"), ("chave0", "lento"), ("chave0", "bom")], chamar, 0.3) == "ok bom"
    assert time.time() - t0 < 2
    assert not cota.livre("chave0", "quebrado") and not cota.livre("chave0", "lento") and cota.livre("chave0", "bom")
    with pytest.raises(RuntimeError, match="503"):
        visao._corrida([("chave0", "quebrado")], chamar, 0.3)


class _Sup:
    nome = "navegador"

    def __init__(self):
        self.fez, self.fotos = [], 0

    def abrir(self, u): self.fez.append(("abrir", u))
    def foto(self): self.fotos += 1; return b""
    def onde(self): return "x"
    def senha_visivel(self): return False
    def foco(self): return {}
    def nome_em(self, x, y): return "Buscar"
    def clicar(self, *a): self.fez.append(("clicar",))
    def digitar(self, t): self.fez.append(("digitar", t))
    def tecla(self, t): self.fez.append(("tecla", t))


def test_digitar_e_enter_sem_olhar_de_novo(pasta):
    s, idas = _Sup(), []
    respostas = iter(['{"acao":"abrir_site","url":"https://x.com"}',
                      '{"acao":"clicar","x":1,"y":1,"alvo":"Buscar","depois":[{"acao":"digitar","texto":"oi"},{"acao":"tecla","tecla":"tab"}]}',
                      '{"acao":"clicar","x":1,"y":1,"alvo":"Buscar","depois":[{"acao":"digitar","texto":"nunca"},{"acao":"clicar","x":2,"y":2}]}',
                      '{"acao":"pronto","resultado":"fim"}'])
    r = operador.rodar("busca", web=s, tela=_Sup(), modelo=lambda *a: idas.append(1) or next(respostas))
    assert r["ok"] and r["resultado"] == "fim" and "digitar" not in r["passos"] and len(idas) == 4
    assert [f[0] for f in s.fez] == ["abrir", "clicar", "digitar", "tecla", "clicar"]     # clique escondido no "depois" não passa


@pytest.mark.parametrize("fala,acao,alvo,tela", [
    ("joga o Chrome para o outro monitor", "mover_janela", "Google Chrome", "outro monitor"),
    ("passa a janela pro monitor 2", "mover_janela", "", "monitor 2"),
    ("leva o discord para a tela da direita", "mover_janela", "Discord", "tela da direita"),
    ("manda isso pra segunda tela", "mover_janela", "", "segunda tela"),
    ("coloca a steam no monitor principal", "mover_janela", "Steam", "monitor principal"),
    ("tira um print do segundo monitor", "print", None, "segundo monitor"),
    ("quantos monitores eu tenho", "telas", None, None),
])
def test_monitores_sem_ia(mundo, fala, acao, alvo, tela):
    a, = rapido.entender(fala)
    assert (a["acao"], a.get("alvo"), a.get("tela")) == (acao, alvo, tela)


@pytest.mark.parametrize("fala", ["manda uma foto para o monitor da escola", "coloca um filme na tela", "manda oi pro monitor 2 do grupo", "troca de tela"])
def test_monitor_na_duvida_nao_mexe(mundo, fala):
    assert rapido.entender(fala) is None

# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""O modo ao vivo na tela: mira, quem manda no mouse, o sim e a conversa com o Gemini (de mentira)."""
import asyncio
import threading
import time
from types import SimpleNamespace as N

import numpy as np
import pytest

import mira
import operador
import piloto
from mira import Alvo


class Relogio:
    t = 100.0

    def __call__(self):
        return self.t


class CasaFalsa(piloto.Casa):
    nome = "Ana"

    def __init__(self, resposta=None):
        self.lousas, self.estados, self.pedidos, self.fim, self.resposta, self.p = [], [], [], None, resposta, None

    def lousa(self, d): self.lousas.append(d)
    def estado(self, t, **e): self.estados.append(t)

    def pedir(self, pid, titulo, detalhe, voz):
        self.pedidos.append(titulo)
        if self.resposta is not None:
            threading.Timer(.02, lambda: self.p.decidir(pid, self.resposta)).start()

    def acabou(self, texto, ok, agiu): self.fim = (texto, ok, agiu)


class TelaFalsa:
    """Uma tela de 1000x1000 com nomes e um diário do que foi feito."""
    nome = "tela"

    def __init__(self, itens=(), foco=None):
        self.itens, self.fez, self.m = list(itens), [], {"x": 0, "y": 0, "w": 1000, "h": 1000, "n": 1, "nome": "A", "id": "a"}
        self._foco = {"tipo": "50004", "nome": "", "busca": False, "varias": False, "envia": "", "terminal": False, "ilegivel": False, **(foco or {})}
        self.janela_dela = 0

    def _espera_dono(self): ...
    def _volta_para_janela(self): ...
    def pegar(self, parar): ...
    def soltar(self): ...
    def assentar(self, *a): ...
    def senha_visivel(self): return False
    def imagem(self): return np.zeros((54, 96, 3), "uint8")
    mini = staticmethod(lambda img: img[:, :, 0].astype("int16"))
    jpg = staticmethod(lambda img: b"jpg")
    def foto(self): return b"jpg"
    def onde(self): return "janela na frente: Teste"
    def foco(self): return self._foco
    def pixel(self, x, y): return int(x), int(y)
    def mil(self, x, y): return x, y

    def mirar(self, a, suf=""):
        return mira.escolher(a.get("alvo" + suf, ""), a.get("x" + suf, 0), a.get("y" + suf, 0), self.itens) or Alvo("", int(a.get("x" + suf, 0)), int(a.get("y" + suf, 0)), 2, 2)

    def nome_em(self, x, y):
        return next((i.nome for i in self.itens if i.x <= x <= i.x + i.w and i.y <= y <= i.y + i.h), "")

    def ir(self, x, y, t=""): ...
    def clicar(self, x, y, botao="esq", vezes=1): self.fez.append(("clicar", self.nome_em(x, y), botao, vezes))
    def digitar(self, t): self.fez.append(("digitar", t))
    def tecla(self, t): self.fez.append(("tecla", t))
    def rolar(self, p, x, y): self.fez.append(("rolar", p))
    def abrir(self, n): self.fez.append(("abrir", n))
    def arrastar(self, a, b): self.fez.append(("arrastar", a, b))
    def _dono_da_janela(self, h): return ""


def novo(itens=(), resposta=None, foco=None, pedido="faz isso", **cfg):
    casa = CasaFalsa(resposta)
    dono = mira.Dono(lambda: (5, 5), lambda: set())
    p = casa.p = piloto.Piloto(pedido, casa, {"voz": False, "microfone": False, **cfg}, tela=TelaFalsa(itens, foco), dono=dono)
    return p, casa, p.sup


@pytest.fixture(autouse=True)
def _nada_de_verdade(monkeypatch, tmp_path):
    import registro
    monkeypatch.setattr(registro, "PASTA", tmp_path)
    monkeypatch.setattr(mira, "JANELAS", lambda: [])
    monkeypatch.setattr(mira, "da_frente", lambda: 0)


# ---------------- mira ----------------
def test_a_mira_acha_pelo_nome_mesmo_com_o_ponto_torto():
    itens = [Alvo("Salvar", 800, 20, 60, 20), Alvo("Salvar como", 800, 60, 90, 20), Alvo("Cancelar", 500, 500, 60, 20)]
    assert mira.escolher("Salvar", 505, 505, itens).x == 800
    assert mira.escolher("botão Salvar", 0, 0, itens).nome == "Salvar"
    assert mira.escolher("Salvar como", 0, 0, itens).nome == "Salvar como"
    assert mira.escolher("Imprimir", 505, 505, itens) is None


def test_dois_iguais_vale_o_mais_perto():
    itens = [Alvo("Excluir", 10, 10, 50, 20), Alvo("Excluir", 10, 400, 50, 20)]
    assert mira.escolher("Excluir", 30, 390, itens).y == 400


def test_janela_escondida_vira_preto_e_tampada_por_outra_nao(monkeypatch):
    m = {"x": 100, "y": 0}
    img = np.full((50, 50, 3), 255, "uint8")
    js = [(1, "Bitwarden | bitwarden.exe", (110, 10, 120, 20), True), (2, "Meu Banco | chrome.exe", (130, 30, 140, 40), True)]
    monkeypatch.setattr(mira, "JANELAS", lambda: js)
    assert mira.escondidas() == [js[0][2]]
    assert mira.escondidas(["banco"]) == [js[0][2], js[1][2]]
    v = mira.tampar(img, m, mira.escondidas(["banco"]))
    assert v[15, 15].sum() == 0 and v[35, 35].sum() == 0 and v[5, 5].sum() == 765 and img.min() == 255
    monkeypatch.setattr(mira, "JANELAS", lambda: [(3, "Bloco de notas", (0, 0, 500, 500), True), *js])
    assert mira.escondidas(["banco"]) == []
    monkeypatch.setattr(mira, "JANELAS", lambda: [(3, "Lousa do Jarvis", (0, 0, 500, 500), False), *js])      # transparente não tampa
    assert len(mira.escondidas(["banco"])) == 2


# ---------------- quem manda é ela ----------------
def test_mexeu_no_mouse_eu_espero_e_depois_volto():
    r, onde = Relogio(), [0, 0]
    d = mira.Dono(lambda: tuple(onde), lambda: set(), r)
    d.ver()
    assert not d.mexendo()
    onde[0] = 50
    d.ver()
    assert d.mexendo()
    r.t += 1.2
    d.ver()
    assert not d.mexendo() and d.usando_mouse()


def test_o_que_eu_mesmo_mexo_nao_conta_como_ela():
    r, onde, tk = Relogio(), [0, 0], set()
    d = mira.Dono(lambda: tuple(onde), lambda: tk, r)
    d.meu(.5)
    onde[0] = 700
    tk.add(0x41)
    d.ver()
    tk.clear()
    r.t += .6
    d.ver()
    assert not d.mexendo()


def test_esc_duas_vezes_em_um_segundo_para_e_devagar_nao():
    r, tk = Relogio(), set()
    d = mira.Dono(lambda: (0, 0), lambda: tk, r)

    def esc(depois):
        r.t += depois
        tk.add(0x1B); d.ver(); d.ver(); tk.clear(); d.ver()
    esc(0); esc(1.5)
    assert not d.quer_parar
    esc(.4)
    assert d.quer_parar


# ---------------- agir ----------------
def test_clica_no_nome_certo_e_conta():
    p, casa, t = novo([Alvo("Tema escuro", 300, 300, 80, 20)])
    r, foto = p.agir("clicar", {"alvo": "Tema escuro", "x": 900, "y": 10})
    assert t.fez == [("clicar", "Tema escuro", "esq", 1)] and "Tema escuro" in r and foto


@pytest.mark.parametrize("nome,resposta,fez", [("Enviar mensagem", True, 1), ("Enviar mensagem", False, 0), ("Excluir conta", False, 0), ("Publicar", False, 0)])
def test_o_que_importa_pede_o_sim(nome, resposta, fez):
    p, casa, t = novo([Alvo(nome, 100, 100, 80, 20)], resposta)
    r, _ = p.agir("clicar", {"alvo": nome, "x": 120, "y": 110})
    assert len(casa.pedidos) == 1 and len(t.fez) == fez
    assert fez or "NÃO" in r


def test_vale_o_nome_de_verdade_do_botao_e_nao_o_que_a_ia_disse():
    p, casa, t = novo([Alvo("Excluir tudo", 100, 100, 80, 20)], False)
    p.agir("clicar", {"alvo": "botão azul", "x": 120, "y": 110})
    assert casa.pedidos and not t.fez


def test_pagar_nunca_sou_eu():
    p, casa, t = novo([Alvo("Finalizar compra", 100, 100, 80, 20)], True)
    r, _ = p.agir("clicar", {"alvo": "Finalizar compra", "x": 120, "y": 110})
    assert not t.fez and not casa.pedidos and "ele que aperta" in r
    assert any(d["faz"] == "marca" and d["tipo"] == "seta" for d in casa.lousas)


def test_salvar_o_que_ela_mandou_salvar_nao_pergunta():
    b = [Alvo("Salvar alterações", 100, 100, 80, 20)]
    p, casa, t = novo(b, False, pedido="põe o nome Padaria e salva")
    p.agir("clicar", {"alvo": "Salvar alterações", "x": 120, "y": 110})
    assert t.fez and not casa.pedidos
    p, casa, t = novo(b, False, pedido="o que é isso?")
    p.agir("clicar", {"alvo": "Salvar alterações", "x": 120, "y": 110})
    assert casa.pedidos and not t.fez
    p, casa, t = novo(b, False, pedido="põe o nome Padaria e salva")
    casa.cauteloso = True
    p.agir("clicar", {"alvo": "Salvar alterações", "x": 120, "y": 110})
    assert casa.pedidos and not t.fez


def test_apagar_que_ela_nao_pediu_avisa_que_e_estranho():
    p, casa, _ = novo([Alvo("Excluir loja", 100, 100, 80, 20)], False, pedido="me diz o total do relatório")
    detalhes = []
    antes = casa.pedir
    casa.pedir = lambda pid, t, d, v: (detalhes.append(d), antes(pid, t, d, v))
    p.agir("clicar", {"alvo": "Excluir loja", "x": 120, "y": 110})
    assert detalhes[0].startswith("Isto não estava no seu pedido")


def test_senha_so_pelo_cofre_e_terminal_pede():
    p, _, t = novo(foco={"tipo": "password"})
    r, _ = p.agir("digitar", {"texto": "abc123"})
    assert r.startswith("erro") and "cofre" in r and not t.fez
    p, casa, t = novo(foco={"terminal": True}, resposta=False)
    p.agir("digitar", {"texto": "del *"})
    assert casa.pedidos and not t.fez


def test_enter_no_chat_pede_mas_na_busca_nao():
    p, casa, t = novo(foco={"nome": "Digite uma mensagem"}, resposta=False)
    r, _ = p.agir("digitar", {"texto": "oi", "enter": True})
    assert t.fez == [("digitar", "oi")] and casa.pedidos and "não apertei Enter" in r
    p, casa, t = novo(foco={"nome": "Pesquisar", "busca": True})
    p.agir("digitar", {"texto": "gatos", "enter": True})
    assert t.fez == [("digitar", "gatos"), ("tecla", "enter")] and not casa.pedidos


def test_so_olhar_nao_mexe_mas_ensina():
    p, casa, t = novo([Alvo("Salvar", 100, 100, 50, 20)])
    casa.olhar = True
    assert p.agir("clicar", {"alvo": "Salvar", "x": 1, "y": 1})[0].startswith("erro") and not t.fez
    assert "desenhei" in p.agir("mostrar", {"tipo": "circulo", "alvo": "Salvar", "x": 1, "y": 1, "texto": "aqui"})[0]
    m = next(d for d in casa.lousas if d["faz"] == "marca")
    assert (m["x"], m["y"], m["w"], m["texto"]) == (100, 100, 50, "aqui")


def test_ensinando_espera_ela_clicar():
    p, casa, t = novo([Alvo("Salvar", 100, 100, 50, 20)])
    onde, tk = [5, 5], set()
    p.dono._cursor, p.dono._teclas = lambda: tuple(onde), lambda: tk

    def ela():
        time.sleep(.15)
        onde[:] = [120, 110]
        tk.add(1)
    threading.Thread(target=ela).start()
    r, _ = p.agir("mostrar", {"tipo": "seta", "alvo": "Salvar", "x": 1, "y": 1, "texto": "clique", "esperar": True})
    assert "clicou no lugar certo" in r and casa.lousas[-2:] == [{"faz": "limpar"}, {"faz": "estado", "vez_dele": False}]


def test_cor_e_limpar():
    p, casa, _ = novo()
    p.agir("cor_das_marcas", {"cor": "vermelho"})
    p.agir("limpar_marcas", {})
    assert casa.lousas == [{"faz": "cor", "cor": "#FF5D62"}, {"faz": "limpar"}]
    assert p.agir("cor_das_marcas", {"cor": "xadrez"})[0].startswith("erro")


# ---------------- o sim falado ----------------
@pytest.mark.parametrize("t,r", [("sim", True), ("pode mandar", True), ("que isso", None), ("vai chover amanha", None), ("nao manda", False), ("espera", False),
                                 ("pode ser que o jogo de amanha seja bom demais", None), ("ta pode", True)])
def test_sim_falado_tem_de_ser_claro(t, r):
    assert piloto.sim_falado(t) is r


def test_para_so_vale_quando_a_frase_acaba():
    p, _, _ = novo()
    p._ouviu("Para")
    p._entender_frase()
    assert not p.fim.is_set()
    p._ouviu(" o outro monitor")
    p._frase_em -= 1
    p._entender_frase()
    assert not p.fim.is_set()
    p._ouviu("Para!")
    p._frase_em -= 1
    p._entender_frase()
    assert p.fim.is_set()


def test_texto_no_meio_e_parar_por_texto():
    p, _, _ = novo()
    p.mandar("não, o outro botão")
    assert p.textos.get_nowait() == "não, o outro botão"
    p.mandar("pode parar")
    assert p.fim.is_set()


# ---------------- a sessão inteira, com um Gemini de mentira ----------------
class GeminiFalso:
    """Segue um roteiro: cada passo é uma ferramenta; guarda o que recebeu."""

    def __init__(self, roteiro, cai_depois=None):
        self.roteiro, self.textos, self.respostas, self.quadros, self.ligou, self.cai = list(roteiro), [], [], 0, 0, cai_depois
        self.fila = None

    def __call__(self, cfg):
        self.cfg = cfg
        return self

    async def __aenter__(self):
        self.ligou += 1
        self.fila = asyncio.Queue()
        return self

    async def __aexit__(self, *a): ...

    def _passo(self):
        if self.cai is not None and len(self.respostas) == self.cai and self.ligou == 1:
            self.fila.put_nowait("cai")
        elif self.roteiro:
            nome, a = self.roteiro.pop(0)
            self.fila.put_nowait(N(tool_call=N(function_calls=[N(id=str(len(self.respostas)), name=nome, args=a)]), usage_metadata=None, data=None, server_content=None))

    async def send_realtime_input(self, text=None, video=None, audio=None, audio_stream_end=None):
        self.quadros += bool(video)
        if text:
            self.textos.append(text)
            self._passo()

    async def send_tool_response(self, function_responses):
        self.respostas += [r.response["resultado"] for r in function_responses]
        self.com_foto = [bool(r.parts) for r in function_responses]
        self._passo()

    async def receive(self):
        x = await self.fila.get()
        if x == "cai":
            raise ConnectionError("caiu")
        yield x


def _rodar(p, g, seg=6):
    p._ligar = g
    t = threading.Thread(target=p.rodar, daemon=True)
    t.start()
    t.join(seg)
    assert not t.is_alive()


def test_sessao_inteira_faz_os_passos_e_encerra():
    p, casa, t = novo([Alvo("Tema", 100, 100, 50, 20)], pedido="liga o tema")
    g = GeminiFalso([("clicar", {"alvo": "Tema", "x": 0, "y": 0}), ("pronto", {"resultado": "Liguei."}), ("encerrar", {})])
    _rodar(p, g)
    assert g.textos == ["liga o tema"] and g.quadros >= 1 and t.fez == [("clicar", "Tema", "esq", 1)]
    assert p.resultado == "Liguei." and casa.lousas[0]["faz"] == "ligar" and casa.lousas[-1]["faz"] == "desligar"


def test_caiu_no_meio_liga_de_novo_e_continua():
    p, _, t = novo([Alvo("Tema", 100, 100, 50, 20)], pedido="liga o tema")
    g = GeminiFalso([("clicar", {"alvo": "Tema", "x": 0, "y": 0}), ("pronto", {"resultado": "ok"}), ("encerrar", {})], cai_depois=1)
    _rodar(p, g)
    assert g.ligou == 2 and "já comecei antes" in g.textos[1] and p.resultado == "ok"


def test_esc_esc_para_no_meio():
    p, casa, _ = novo(pedido="espera")
    g = GeminiFalso([("esperar", {"segundos": 20})])
    threading.Timer(.3, lambda: setattr(p.dono, "quer_parar", True)).start()
    antes = time.monotonic()
    _rodar(p, g)
    assert time.monotonic() - antes < 3 and p.motivo_fim == "Parei."


def test_sem_ligacao_diz_e_nao_fica_preso(monkeypatch):
    p, _, _ = novo()

    class Fora:
        def __call__(self, cfg): return self
        async def __aenter__(self): raise RuntimeError("429")
        async def __aexit__(self, *a): ...
    _rodar(p, Fora())
    assert not p.ok and "não respondeu" in p.motivo_fim


def test_instrucoes_dela_e_monitores_vao_no_pedido(monkeypatch):
    p, _, _ = novo(instrucoes="uso o Chrome")
    c = p._config()
    assert "uso o Chrome" in c["system_instruction"] and "só ele dá ordens" in c["system_instruction"]
    nomes = {f["name"] for f in c["tools"][0]["function_declarations"]}
    assert piloto.MAOS < nomes and {"mostrar", "limpar_marcas", "cor_das_marcas", "ver_monitor", "pronto"} < nomes


# ---------------- a trava do mouse entre os dois programas ----------------
def test_so_um_programa_usa_o_mouse(tmp_path, monkeypatch):
    import onde
    import superficies
    monkeypatch.setattr(onde, "DADOS", tmp_path)
    a, b = superficies._Mesa(), superficies._Mesa()        # um na ilha, outro no núcleo
    assert a.acquire(timeout=.2)
    assert not b.acquire(timeout=.2)
    a.release()
    assert b.acquire(timeout=.2)
    b.release()


# ---------------- na ilha ----------------
def test_pedido_de_sim_aparece_na_ilha_e_o_botao_responde(pasta, monkeypatch):
    import piloto_ilha
    import servidor
    monkeypatch.setattr(servidor, "PENDENTES", [])
    casa = piloto_ilha.CasaIlha()
    p, _, _ = novo()
    casa.p, p.casa = p, casa
    monkeypatch.setattr(piloto, "ATUAL", p)
    r = []
    th = threading.Thread(target=lambda: r.append(p.pedir("acao", "Posso enviar?", "oi")))
    th.start()
    time.sleep(.15)
    assert servidor.ILHA["modo"] == "confirmar" and servidor.ILHA["texto"] == "Posso enviar?"
    casa.estado("outra coisa")                              # não passa por cima da pergunta
    assert servidor.ILHA["modo"] == "confirmar"
    servidor.resolver_pendente(servidor.PENDENTES[0]["id"], True)
    th.join(2)
    assert r == [(True, "")] and not servidor.PENDENTES


def test_a_mesma_ordem_duas_vezes_entra_uma_so(pasta, monkeypatch):
    import cerebro
    import piloto_ilha
    monkeypatch.setattr(cerebro, "chaves", lambda: ["k"])
    monkeypatch.setattr(piloto_ilha, "_ULTIMO", ["", -99.0])
    foi = []
    monkeypatch.setattr(piloto, "comecar", lambda ped, casa, cfg: foi.append((ped, cfg)) or novo()[0])
    piloto_ilha.comecar("arruma a planilha", "celular")
    piloto_ilha.comecar("arruma a planilha", "celular")
    assert len(foi) == 1 and foi[0][1]["microfone"] is False and foi[0][1]["voz"] is False      # do celular não abro o microfone do PC


def test_atalho_vira_microfone_e_texto_vai_para_o_piloto(pasta, monkeypatch):
    import servidor
    p, _, _ = novo()
    monkeypatch.setattr(piloto, "ATUAL", p)
    servidor.apertou()
    assert p.mic is True
    servidor.conversar_texto("agora salva")
    assert p.textos.get_nowait() == "agora salva"
    servidor._parar_aqui()
    assert p.fim.is_set()


@pytest.mark.parametrize("frase", ["fica ao vivo na minha tela", "olha a minha tela comigo", "entra na minha tela", "liga o modo ao vivo", "fica ao vivo", "modo ao vivo"])
def test_frases_para_entrar(frase):
    import rapido
    assert rapido.entender(frase) == [{"tipo": "piloto"}], frase


@pytest.mark.parametrize("frase", ["mostra a tela do celular", "olha a tela", "o que tem na minha tela?", "fica na sala", "vejo ao vivo o jogo"])
def test_frases_que_nao_sao_para_entrar(frase):
    import rapido
    assert rapido.entender(frase) != [{"tipo": "piloto"}], frase


def test_operador_continua_dando_o_mesmo_risco():
    assert operador.risco_texto("Finalizar compra") == "pagar"

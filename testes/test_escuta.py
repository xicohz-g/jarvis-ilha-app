# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Sempre ouvindo: só o que começa pelo nome é com ele."""
import threading
import time

import numpy as np
import pytest

import ajustar
import escuta
import rapido
import voz


@pytest.mark.parametrize("texto,resto", [
    ("Jarvis, abre o YouTube.", "abre o YouTube."), ("Jarvis.", ""), ("Jarvis. Jarvis. Jarvis.", ""), ("Ei, Jarvis, que horas são?", "que horas são?"),
    ("Ô Jarvis, coloca uma música", "coloca uma música"), ("Hoje, Jarvis coloca uma música aí.", "coloca uma música aí."), ("Em Jarvis, que horas?", "que horas?"),
    ("Jervis, para.", "para."), ("O Jarvis, abre o Chrome", "abre o Chrome"), ("Bom dia, Jarvis!", ""), ("jarvis para", "para")])
def test_e_comigo(texto, resto):
    assert escuta.chamou(texto) == resto


@pytest.mark.parametrize("texto", [
    "", "O Jarvis ficou muito bom, né?", "O jardim da casa dela é muito bonito.", "Já vai, mãe. Tô indo.", "O Jair foi no mercado", "Eu tava falando com o Jarvis ontem.",
    "Amanhã eu já vi que vai chover", "Nossa, que jogo difícil, cara.", "Jarbas, vem cá", "Jardim, abre", "Gostei do Jarvis.", "Ô Jarvis ficou muito bom, né?"])
def test_nao_e_comigo(texto):
    assert escuta.chamou(texto) is None


def test_no_meio_de_som_sem_pausa_so_vale_chamando():
    assert escuta.chamou("e aí ele falou isso. Jarvis, para.", no_meio=True) == "para."
    assert escuta.chamou("Jarvis, a casa dela é muito bonita", no_meio=True) is None      # era "o jardim da casa", cortado
    assert escuta.chamou("e aí o Jarvis abriu isso, legal", no_meio=True) is None


def test_usa_o_nome_que_a_pessoa_deu():
    assert escuta.chamou("Nina, abre o Chrome", "Nina") == "abre o Chrome"
    assert escuta.chamou("Jarvis, abre o Chrome", "Nina") is None
    assert escuta.chamou("Sexta feira, que horas são", "Sexta Feira") == "que horas são"


def test_mandar_calar():
    assert all(escuta.so_calar(t) for t in ("para.", "cala a boca", "Chega!", "deixa pra lá"))
    assert not any(escuta.so_calar(t) for t in ("para o vídeo", "abre o YouTube", ""))


# ---------------- cortar o som em frases ----------------
class Falso:
    def __init__(self, *respostas):
        self.r, self.ouvidos = list(respostas), []

    def ler(self, som):
        self.ouvidos.append(len(som))
        return self.r.pop(0) if self.r else ""


QUIETO, FALA = (lambda n: [np.full(800, 3, "int16")] * n), (lambda n: [np.full(800, 900, "int16")] * n)


@pytest.fixture
def chamadas(monkeypatch):
    lista, veio = [], threading.Event()
    monkeypatch.setattr(escuta, "AO_CHAMAR", lambda c: (lista.append(c), veio.set()))
    monkeypatch.setattr(escuta, "ESTADO", lambda: ("livre", ""))
    lista_espera = lambda: (veio.wait(2), veio.clear(), lista)[2]      # noqa: E731
    return lista_espera


def passar(e, *partes):
    for p in partes:
        for b in p:
            e.bloco(b)


def test_silencio_nao_acorda_o_ouvido(chamadas):
    e = escuta.Escuta(Falso())
    passar(e, QUIETO(400))
    assert e.olhadas == 0


def test_frase_com_o_nome_vai_inteira_e_continua(chamadas):
    e = escuta.Escuta(Falso("Jarvis, abre o"))
    passar(e, QUIETO(30), FALA(40))
    c = chamadas()[0]
    assert c.resto == "abre o" and not c.acabou and not c.so_nome
    passar(e, FALA(10), QUIETO(40))
    wav = voz.ouvir(lambda n: None, threading.Event(), chamada=c)
    segundos = (len(wav) - 44) / 32000
    assert 3.7 < segundos < 4.6                 # nada do começo se perde e ele para sozinho no silêncio
    assert not c.aberta


def test_com_barulho_de_fundo_ainda_percebe_que_ele_parou(chamadas):
    r = np.random.default_rng(1)
    ruido = lambda n, v: [r.normal(0, v, 800).astype("int16") for _ in range(n)]      # noqa: E731
    e = escuta.Escuta(Falso("Jarvis, abre o"))
    passar(e, ruido(60, 250), ruido(40, 900))
    c = chamadas()[0]
    passar(e, ruido(300, 250))
    assert (len(voz.ouvir(lambda n: None, threading.Event(), chamada=c)) - 44) / 32000 < 4.5


def test_so_o_nome_espera_o_pedido(chamadas):
    e = escuta.Escuta(Falso("Jarvis."))
    passar(e, QUIETO(30), FALA(12), QUIETO(8))
    c = chamadas()[0]
    assert c.so_nome
    passar(e, QUIETO(130))
    assert voz.ouvir(lambda n: None, threading.Event(), chamada=c) is None      # ficou quieto: volta ao repouso


def test_so_o_nome_e_depois_o_pedido(chamadas):
    e = escuta.Escuta(Falso("Jarvis."))
    passar(e, QUIETO(30), FALA(12), QUIETO(8))
    c = chamadas()[0]
    passar(e, QUIETO(20), FALA(30), QUIETO(40))
    assert voz.ouvir(lambda n: None, threading.Event(), chamada=c)


def test_conversa_dos_outros_e_esquecida(chamadas):
    e = escuta.Escuta(Falso("Nossa, que jogo difícil", "Jarvis, que horas são?"))
    passar(e, QUIETO(30), FALA(20), QUIETO(20))
    assert not e.chamada and not e.frase
    passar(e, FALA(20), QUIETO(8))
    assert len(chamadas()) == 1


def test_som_sem_pausa_olha_de_novo_sem_guardar_tudo(chamadas):
    f = Falso()
    e = escuta.Escuta(f)
    for _ in range(170):
        passar(e, FALA(4), [np.full(800, 150, "int16")] * 2)
    assert e.olhadas > 5 and len(e.frase) <= 460 and max(f.ouvidos) <= escuta.JANELA * 800


def test_ouvindo_pelo_atalho_ou_dizendo_o_proprio_nome_nao_conta(chamadas, monkeypatch):
    e = escuta.Escuta(Falso("Jarvis, para"))
    for est in (("ocupado", ""), ("falando", "Eu sou o Jarvis, seu assistente")):
        monkeypatch.setattr(escuta, "ESTADO", lambda est=est: est)
        passar(e, QUIETO(30), FALA(20), QUIETO(20))
        assert e.olhadas == 0
    monkeypatch.setattr(escuta, "ESTADO", lambda: ("falando", "O tempo hoje está bom"))
    passar(e, QUIETO(30), FALA(20), QUIETO(20))
    assert chamadas()[0].calar


def test_chamada_que_ninguem_pegou_devolve_o_microfone():
    c = escuta.Chamada([], "x", False, 1, 1)
    c._ate = time.time() - 1
    c.poe(np.zeros(800, "int16"))
    assert not c.aberta


# ---------------- ligar e desligar ----------------
def test_liga_e_desliga_por_voz():
    for t in ("fica sempre ouvindo", "Jarvis, fica me ouvindo o tempo todo", "liga o modo sempre ouvindo", "fica ouvindo para sempre"):
        assert rapido.entender(t) == [{"tipo": "ouvir", "cmd": "chamar"}], t
    for t in ("para de ficar me ouvindo", "para de ouvir", "desliga o sempre ouvindo"):
        assert rapido.entender(t) == [{"tipo": "ouvir", "cmd": "apertar"}], t
    assert ajustar.entender("como_me_ouvir", "chamar")[:3] == ("ajustes", "modo_voz", "chamar")
    assert ajustar.entender("como_me_ouvir", "apertar")[:3] == ("ajustes", "modo_voz", "apertar")


def test_so_abre_o_microfone_se_ele_escolheu(monkeypatch):
    import servidor
    d = {"ajustes": {"modo_voz": "apertar", "microfone": "M"}, "perfil": {"assistente": "Nina"}}
    monkeypatch.setattr(servidor.dados, "ler", lambda: d)
    assert servidor._quer_escuta() is None
    d["ajustes"]["modo_voz"] = "chamar"
    assert servidor._quer_escuta() == {"microfone": "M", "nome": "Nina"}


def test_mandar_calar_nao_abre_conversa(monkeypatch):
    import servidor
    feito = []
    monkeypatch.setattr(servidor, "calar", lambda: feito.append("calou"))
    monkeypatch.setattr(servidor, "ouvir_e_responder", lambda **k: feito.append("ouviu"))
    monkeypatch.setitem(servidor.ILHA, "modo", "falando")
    servidor.chamado(escuta.Chamada([], "para.", True, 1, 1))
    monkeypatch.setitem(servidor.ILHA, "modo", "repouso")
    servidor.chamado(escuta.Chamada([], "abre o YouTube", True, 1, 1))
    assert feito == ["calou", "ouviu"]


def test_abrir_com_o_pc_pesado_nao_pergunta_ao_wmi():
    """27/12: o Jarvis caiu ao abrir dentro de platform._wmi_query, do Python 3.12."""
    import platform

    import onde
    assert platform._wmi_query is onde._sem_wmi
    platform._uname_cache = None
    assert platform.system() == "Windows" and platform.machine()

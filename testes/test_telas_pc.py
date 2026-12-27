"""Vários monitores, janelas entre eles e o vigia do PC."""
import threading

import pytest

import maos
import telas
import vigia

AOC = {"id": r"\\?\DISPLAY#AOCB401#5&1#x", "x": 0, "y": 0, "w": 1920, "h": 1080, "principal": True, "util": [0, 0, 1920, 1040]}
LG = {"id": r"\\?\DISPLAY#GSM59CA#5&2#x", "x": 1920, "y": -200, "w": 2560, "h": 1440, "principal": False, "util": [1920, -200, 2560, 1400]}
ESQ = {"id": r"\\?\DISPLAY#ZZZ0001#5&3#x", "x": -1280, "y": 0, "w": 1280, "h": 720, "principal": False, "util": [-1280, 0, 1280, 720]}


@pytest.fixture
def dois(monkeypatch):
    lista = [dict(LG), dict(AOC)]                      # o Windows pode dar fora de ordem
    monkeypatch.setattr(telas, "LER", lambda: [dict(m) for m in lista])
    monkeypatch.setattr(telas, "_cursor", lambda: (2500, 10))
    monkeypatch.setattr(telas, "DA_FRENTE", lambda ms: ms[1])
    return lista


def test_principal_e_o_primeiro_e_tem_marca(dois):
    ms = telas.listar()
    assert [(m["n"], m["nome"], m["principal"]) for m in ms] == [(1, "AOC", True), (2, "LG", False)]
    assert "2 = LG (à direita" in telas.texto()


@pytest.mark.parametrize("fala,nome", [("", "AOC"), ("principal", "AOC"), ("1", "AOC"), ("2", "LG"), ("monitor 2", "LG"), ("segundo monitor", "LG"),
                                       ("da direita", "LG"), ("à esquerda", "AOC"), ("o outro", "LG"), ("o LG", "LG"), ("onde está o mouse", "LG"),
                                       ("o da frente", "LG"), ("todas", "Todas as telas"), ("os dois monitores", "Todas as telas"), ("de cima", "LG")])
def test_acha_como_ele_fala(dois, fala, nome):
    assert telas.achar(fala)["nome"] == nome


def test_monitor_que_nao_existe_diz_o_que_tem(dois):
    with pytest.raises(ValueError, match="AOC"):
        telas.achar("quarto monitor")


def test_o_outro_depende_de_onde_esta(dois):
    ms = telas.listar()
    assert telas.achar("outro", atual=ms[1])["nome"] == "AOC"
    dois.pop(0)
    with pytest.raises(ValueError, match="só tem um"):
        telas.achar("outro")


def test_todas_junta_com_lado_negativo(dois):
    dois.append(dict(ESQ))
    t = telas.achar("todas")
    assert (t["x"], t["y"], t["w"], t["h"]) == (-1280, -200, 1280 + 1920 + 2560, 1440)
    assert telas.achar("esquerda")["nome"] == "Monitor 2"
    assert telas.do_ponto(-5000, 5000)["x"] == -1280


def test_tirou_o_monitor_volta_ao_principal(dois):
    lg = telas.achar("2")["id"]
    assert telas.ou_principal(lg)["nome"] == "LG"
    dois.pop(0)
    assert telas.ou_principal(lg)["nome"] == "AOC"


def test_vigiar_percebe_entrar_sair_e_trocar(dois):
    parar, visto, pronto = threading.Event(), [], threading.Event()
    t = threading.Thread(target=telas.vigiar, args=(lambda ms, q: (visto.append((q, len(ms))), pronto.set()), parar, 0.02))
    t.start()
    for mexer in (lambda: dois.append(dict(ESQ)), lambda: dois.pop(), lambda: dois[0].update(x=1000)):
        import time
        time.sleep(0.05)
        pronto.clear()
        mexer()
        assert pronto.wait(2)
    parar.set()
    t.join(2)
    assert visto == [("entrou", 3), ("saiu", 2), ("mudou", 2)]


class Sis:
    def __init__(self):
        self.foi = None
        self.area = (100, 104, 800, 600)

    def janelas(self):
        return [{"id": 7, "titulo": "Bloco de Notas", "frente": True, "min": False}]

    def area_janela(self, h):
        return self.area

    def mover_janela(self, h, area):
        self.foi = area


def test_leva_a_janela_na_mesma_posicao(dois, monkeypatch):
    s = Sis()
    monkeypatch.setattr(maos, "_sis", s)
    assert "LG" in maos.fazer({"acao": "mover_janela", "alvo": "bloco", "tela": "2"})
    assert s.foi == (1920 + round(100 / 1920 * 2560), -200 + round(104 / 1040 * 1400), 800, 600)
    s.area = (4000, 900, 2400, 1300)                    # maior que o destino: encolhe e fica dentro
    maos.fazer({"acao": "mover_janela", "alvo": "", "tela": "outro"})
    x, y, w, h = s.foi
    assert (x, y, w, h) == (0, 0, 1920, 1040)


def test_nao_da_para_mandar_para_todas(dois, monkeypatch):
    monkeypatch.setattr(maos, "_sis", Sis())
    with pytest.raises(ValueError):
        maos.fazer({"acao": "mover_janela", "alvo": "bloco", "tela": "todas"})


# ---------------- vigia ----------------
BOM = {"memoria": 50, "cpu": 10, "discos": [{"letra": "C:", "cheio": 60, "livre_gb": 200}], "bateria": None, "travados": []}


def test_vigia_espera_durar_e_nao_repete():
    agora, estado, avisos = [0.0], dict(BOM, memoria=96), []
    v = vigia.Vigia(lambda t, d: avisos.append(t), lambda: estado, lambda: agora[0])
    for _ in range(3):
        assert v.conferir() == []
    assert v.conferir() == ["memoria"]
    for _ in range(5):
        v.conferir()
    assert len(avisos) == 1
    agora[0] = 7 * 3600
    v.conferir()
    assert len(avisos) == 2


def test_vigia_zera_quando_melhora():
    estado = dict(BOM, memoria=96)
    v = vigia.Vigia(lambda t, d: None, lambda: dict(estado))
    v.conferir(); v.conferir(); v.conferir()
    estado["memoria"] = 40
    v.conferir()
    estado["memoria"] = 96
    assert v.conferir() == []


def test_vigia_disco_no_fim_na_hora():
    v = vigia.Vigia(lambda t, d: None, lambda: dict(BOM, discos=[{"letra": "C:", "cheio": 99, "livre_gb": 2.5}]))
    assert v.conferir() == ["discoC:"]


def test_encerrar_pede_sim_e_nunca_o_windows(monkeypatch):
    with pytest.raises(PermissionError):
        maos.fazer({"acao": "encerrar_programa", "alvo": "bloco de notas"})
    monkeypatch.setattr(vigia, "programas", lambda *a, **k: [{"nome": "Windows", "exe": "explorer.exe", "pids": [1], "memoria": 1, "cpu": 0}])
    with pytest.raises(PermissionError, match="Windows"):
        maos.fazer({"acao": "encerrar_programa", "alvo": "windows", "confirmado": True})


def test_encerra_de_verdade_um_programa_meu(tmp_path):
    import shutil, subprocess, sys, time
    exe = tmp_path / "jarvisalvoteste.exe"               # um ping com outro nome: some sem estragar nada
    shutil.copy(r"C:\Windows\System32\PING.EXE", exe)
    p = subprocess.Popen([str(exe), "-t", "127.0.0.1"], stdout=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(0.4)
    try:
        assert "Encerrei" in maos.fazer({"acao": "encerrar_programa", "alvo": "jarvisalvoteste", "confirmado": True})
        assert p.wait(5) is not None
    finally:
        p.kill()


def test_nao_encerra_a_si_mesmo(monkeypatch):
    import os
    monkeypatch.setattr(vigia, "programas", lambda *a, **k: [{"nome": "Python", "exe": "python.exe", "pids": [os.getpid()], "memoria": 1, "cpu": 0}])
    with pytest.raises(PermissionError, match="sou eu"):
        vigia.encerrar("python")

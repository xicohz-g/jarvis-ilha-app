import sys
import threading
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "jarvis")]

import ias  # noqa: E402


class _Proc:
    def __init__(self, saida, demora=0.0):
        self.saida, self.demora = saida, demora

    def communicate(self, entrada, timeout=None):
        time.sleep(self.demora)
        return self.saida, None

    def kill(self):
        pass


def _falso(monkeypatch, saida, demora=0.0):
    monkeypatch.setattr(ias, "_claude", lambda: "claude")
    monkeypatch.setattr(ias.subprocess, "Popen", lambda *a, **k: _Proc(saida, demora))


def test_claude_rapido_devolve_texto(monkeypatch):
    _falso(monkeypatch, "pronto, arrumei")
    assert ias.pedir("claude_code", "arruma") == "pronto, arrumei"


def test_claude_demorado_vai_para_segundo_plano(monkeypatch):
    _falso(monkeypatch, "terminei", demora=0.4)
    monkeypatch.setattr(ias, "ESPERA", 0.05)
    chegou = threading.Event()
    recebido = []
    r = ias.pedir("claude_code", "tarefa longa", ao_terminar=lambda t: (recebido.append(t), chegou.set()))
    assert r.startswith("Comecei")
    assert chegou.wait(3)
    assert recebido == ["terminei"]


def test_claude_sem_login(monkeypatch):
    _falso(monkeypatch, "Not logged in · Please run /login")
    assert "não está logado" in ias.pedir("claude_code", "oi")


def test_sem_claude(monkeypatch):
    monkeypatch.setattr(ias, "_claude", lambda: None)
    assert "Não achei o Claude Code" in ias.pedir("claude_code", "oi")


def test_ollama_desligado(monkeypatch):
    def erro(*a, **k):
        raise OSError("recusado")
    import httpx
    monkeypatch.setattr(httpx, "get", erro)
    monkeypatch.setattr(ias, "_ligar_ollama", lambda: False)
    assert "Ollama não está respondendo" in ias.pedir("ollama", "oi")

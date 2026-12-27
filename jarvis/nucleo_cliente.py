# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Como a ilha (servidor.py) fala com o núcleo: pedidos com token e eventos ao vivo.

    nucleo_cliente.garantir_ligado()                  # se o núcleo não responde, liga o supervisor
    nucleo_cliente.post("/portao", {"texto": "...", "origem": "pc"})
    nucleo_cliente.ouvir(lambda ev: ...)              # eventos ao vivo, reconecta sozinho
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
URL = "http://127.0.0.1:8795"
_CRIA = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)


def _token() -> str:
    import nucleo
    return nucleo.token()


def _pedido(metodo: str, caminho: str, corpo: dict | None = None, timeout: float = 15) -> dict:
    dados = json.dumps(corpo or {}).encode("utf-8") if metodo == "POST" else None
    req = urllib.request.Request(URL + caminho, data=dados, method=metodo,
                                 headers={"X-Jarvis-Token": _token(), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get(caminho: str, timeout: float = 15) -> dict:
    return _pedido("GET", caminho, timeout=timeout)


def post(caminho: str, corpo: dict | None = None, timeout: float = 30) -> dict:
    return _pedido("POST", caminho, corpo, timeout)


def abrir(caminho: str, timeout: float = 30):
    """Resposta que não acaba (a tela do celular): quem chama lê aos pedaços e fecha."""
    return urllib.request.urlopen(urllib.request.Request(URL + caminho, headers={"X-Jarvis-Token": _token()}), timeout=timeout)


def vivo() -> bool:
    try:
        with urllib.request.urlopen(URL + "/saude", timeout=2) as r:
            return bool(json.loads(r.read()).get("ok"))
    except Exception:
        return False


def garantir_ligado(espera: float = 12) -> bool:
    if vivo():
        return True
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    subprocess.Popen([str(w if w.exists() else exe), str(BASE / "servico.py"), "--sem-ilha"], cwd=str(BASE),
                     creationflags=_CRIA, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
    fim = time.time() + espera
    while time.time() < fim:
        if vivo():
            return True
        time.sleep(0.5)
    return False


def ouvir(ao_evento, parar: threading.Event | None = None) -> threading.Thread:
    parar = parar or threading.Event()

    def laco():
        while not parar.is_set():
            try:
                req = urllib.request.Request(URL + "/eventos", headers={"X-Jarvis-Token": _token()})
                with urllib.request.urlopen(req, timeout=40) as r:
                    for linha in r:
                        if parar.is_set():
                            return
                        linha = linha.decode("utf-8", "replace").strip()
                        if linha.startswith("data: "):
                            try:
                                ao_evento(json.loads(linha[6:]))
                            except Exception as e:  # noqa: BLE001
                                print("[núcleo] evento:", e)
            except Exception:
                pass
            parar.wait(3)
    t = threading.Thread(target=laco, daemon=True, name="nucleo-eventos")
    t.start()
    return t

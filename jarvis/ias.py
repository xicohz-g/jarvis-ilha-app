# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Pedir coisas a outras IAs do PC: Claude Code (claude -p) e Ollama.

    texto = pedir("claude_code", "arruma o README do projeto X", pasta="C:/projetos/x", ao_terminar=avisar)
    texto = pedir("ollama", "resume isso: ...")

Claude Code que demora mais que ESPERA segundos continua em segundo plano: a resposta imediata é
"Comecei…" e ao_terminar(texto) é chamado quando acabar (limite LIMITE segundos).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

ESPERA = 25.0
LIMITE = 900.0
OLLAMA = "http://127.0.0.1:11434"
TAREFAS: dict[str, dict] = {}


_procs: list = []


def parar() -> None:
    """Parada geral: encerra o que foi pedido a outra IA, com os filhos."""
    for p in list(_procs):
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _claude() -> str | None:
    return shutil.which("claude")


def _limpar(texto: str) -> str:
    texto = (texto or "").strip()
    return texto[-6000:] if len(texto) > 6000 else texto


def _claude_code(pedido: str, pasta: str, ao_terminar) -> str:
    exe = _claude()
    if not exe:
        return "Não achei o Claude Code neste PC (o comando claude não está instalado)."
    cwd = pasta if pasta and Path(pasta).is_dir() else str(Path.home())
    tid = uuid.uuid4().hex[:8]
    TAREFAS[tid] = {"ia": "claude_code", "pedido": pedido, "estado": "rodando", "resultado": "", "inicio": time.time()}
    proc = subprocess.Popen([exe, "-p", "--output-format", "text"], cwd=cwd, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                            errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    saida: list[str] = []
    _procs.append(proc)

    def rodar():
        try:
            out, _ = proc.communicate(pedido, timeout=LIMITE)
        except subprocess.TimeoutExpired:
            proc.kill()
            out = "O Claude Code passou do tempo limite e eu parei."
        except Exception as e:  # noqa: BLE001
            out = f"O Claude Code deu erro: {e}"
        _procs.remove(proc)
        out = _limpar(out)
        if "not logged in" in out.lower() or "/login" in out.lower():
            out = ("O Claude Code deste PC não está logado. Abra o terminal, digite claude e depois /login; "
                   "aí eu consigo usar ele.")
        saida.append(out)
        TAREFAS[tid].update(estado="pronta", resultado=out)

    t = threading.Thread(target=rodar, daemon=True)
    t.start()
    t.join(ESPERA)
    if saida:
        return saida[0]

    def esperar_e_avisar():
        t.join()
        if ao_terminar:
            try:
                ao_terminar(saida[0] if saida else "")
            except Exception:
                pass
    threading.Thread(target=esperar_e_avisar, daemon=True).start()
    return "Comecei no Claude Code; te aviso quando terminar."


def _ligar_ollama() -> bool:
    exe = shutil.which("ollama") or str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe")
    if not Path(exe).exists() and not shutil.which("ollama"):
        return False
    try:
        subprocess.Popen([exe, "serve"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)
        return True
    except Exception:
        return False


def _ollama(pedido: str) -> str:
    import httpx
    for tentativa in range(2):
        try:
            modelos = [m["name"] for m in httpx.get(OLLAMA + "/api/tags", timeout=2).json().get("models", [])]
            if not modelos:
                return "O Ollama está ligado, mas não tem nenhum modelo baixado."
            r = httpx.post(OLLAMA + "/api/chat", timeout=120, json={
                "model": modelos[0], "stream": False, "messages": [{"role": "user", "content": pedido}]})
            return _limpar(r.json().get("message", {}).get("content", ""))
        except Exception:
            if tentativa == 0 and _ligar_ollama():
                continue
            return "O Ollama não está respondendo neste PC (não consegui ligar ele)."
    return "O Ollama não respondeu."


def pedir(ia: str, pedido: str, pasta: str = "", ao_terminar=None) -> str:
    if not (pedido or "").strip():
        return "Faltou dizer o que pedir."
    if ia == "claude_code":
        return _claude_code(pedido, pasta, ao_terminar)
    if ia == "ollama":
        return _ollama(pedido)
    return f"Não conheço a IA {ia}."

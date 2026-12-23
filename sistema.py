# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Coisas do Windows: música (teclas de mídia + o que toca no Spotify),
abrir apps e gravar a tela com o ffmpeg."""
from __future__ import annotations

import ctypes
import os
import re
import subprocess
from ctypes import wintypes

import psutil

user32 = ctypes.windll.user32
SEM_JANELA = 0x08000000

# ---------- música ----------
TECLAS = {"tocar": 0xB3, "pausar": 0xB3, "alternar": 0xB3, "proxima": 0xB0, "anterior": 0xB1,
          "mais_alto": 0xAF, "mais_baixo": 0xAE, "mudo": 0xAD}


def tecla_midia(cmd: str) -> None:
    vk = TECLAS.get(cmd)
    if vk is None:
        return
    vezes = 3 if cmd in ("mais_alto", "mais_baixo") else 1
    for _ in range(vezes):
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, 2, 0)


def tocando() -> dict:
    """O que o Spotify do PC está tocando, pelo título da janela ("Artista - Música")."""
    pids = {p.pid for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == "spotify.exe"}
    if not pids:
        return {"app": None}
    achado = {"app": "Spotify", "tocando": False, "titulo": "", "artista": ""}
    EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                t = buf.value
                if " - " in t:
                    artista, musica = t.split(" - ", 1)
                    achado.update(tocando=True, titulo=musica, artista=artista)
                    return False
        return True

    user32.EnumWindows(EnumProc(cb), 0)
    return achado


# ---------- abrir ----------
ALVOS = {
    "spotify": "spotify:", "whatsapp": "whatsapp:", "youtube": "https://www.youtube.com",
    "navegador": "https://www.google.com", "explorer": "explorer.exe",
}


def abrir(alvo: str) -> bool:
    a = (alvo or "").strip()
    destino = ALVOS.get(a.lower(), a)
    if not destino:
        return False
    # nome de programa instalado (inclui apps da Microsoft Store, abertos pelo AppID)
    if not re.search(r"[:/\\.]", destino):
        try:
            import recursos
            app = recursos.achar_app(destino)
        except Exception:
            app = None
        if app:
            try:
                if app.get("id"):
                    subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + app["id"]])
                else:
                    os.startfile(app["caminho"])
                return True
            except Exception:
                pass
    if re.match(r"^[\w.-]+\.(com|br|net|org|io|app|dev)(/.*)?$", destino):
        destino = "https://" + destino
    try:
        if destino == "explorer.exe":
            subprocess.Popen(["explorer.exe"])
        else:
            os.startfile(destino)
        return True
    except Exception:
        return False

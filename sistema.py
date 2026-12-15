"""Coisas do Windows: música (teclas de mídia + o que toca no Spotify),
abrir apps e gravar a tela com o ffmpeg."""
from __future__ import annotations

import ctypes
import os
import re
import shutil
import subprocess
import time
from ctypes import wintypes
from pathlib import Path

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


# ---------- gravar a tela ----------
PASTA_VIDEOS = Path(os.path.expanduser("~")) / "Videos" / "Jarvis"


class Gravador:
    def __init__(self):
        self.proc: subprocess.Popen | None = None
        self.arquivo: Path | None = None
        self.inicio = 0.0

    @staticmethod
    def ffmpeg() -> str | None:
        return shutil.which("ffmpeg")

    @staticmethod
    def microfones() -> list[str]:
        ff = Gravador.ffmpeg()
        if not ff:
            return []
        try:
            out = subprocess.run([ff, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                                 capture_output=True, text=True, encoding="utf-8", errors="ignore",
                                 creationflags=SEM_JANELA, timeout=8).stderr
        except Exception:
            return []
        return re.findall(r'"([^"]+)"\s*\(audio\)', out)

    def gravando(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def comecar(self, fps: int = 30, formato: str = "mp4", microfone: str | None = None, area: str = "tudo") -> dict:
        if self.gravando():
            return {"ok": False, "erro": "Já está gravando."}
        ff = self.ffmpeg()
        if not ff:
            return {"ok": False, "erro": "Falta o ffmpeg no PC."}
        PASTA_VIDEOS.mkdir(parents=True, exist_ok=True)
        nome = time.strftime("Tela %Y-%m-%d %H-%M-%S") + (".webm" if formato == "webm" else ".mp4")
        self.arquivo = PASTA_VIDEOS / nome
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y",
               "-f", "gdigrab", "-framerate", str(int(fps)), "-draw_mouse", "1"]
        if area == "principal":
            w, h = user32.GetSystemMetrics(0) // 2 * 2, user32.GetSystemMetrics(1) // 2 * 2
            cmd += ["-offset_x", "0", "-offset_y", "0", "-video_size", f"{w}x{h}"]
        cmd += ["-i", "desktop"]
        if microfone:
            cmd += ["-f", "dshow", "-i", f"audio={microfone}"]
        if formato == "webm":
            cmd += ["-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-b:v", "6M"]
            if microfone:
                cmd += ["-c:a", "libopus"]
        else:
            cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p"]
            if microfone:
                cmd += ["-c:a", "aac"]
        cmd.append(str(self.arquivo))
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, creationflags=SEM_JANELA)
        self.inicio = time.time()
        return {"ok": True, "arquivo": str(self.arquivo)}

    def parar(self) -> dict:
        if not self.gravando():
            return {"ok": False}
        try:
            self.proc.stdin.write(b"q")
            self.proc.stdin.flush()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()
        dur = time.time() - self.inicio
        self.proc = None
        return {"ok": True, "arquivo": str(self.arquivo), "segundos": round(dur)}

    @staticmethod
    def ultimas(n: int = 6) -> list[dict]:
        if not PASTA_VIDEOS.is_dir():
            return []
        fs = sorted((f for f in PASTA_VIDEOS.iterdir() if f.suffix in (".mp4", ".webm")),
                    key=lambda f: -f.stat().st_mtime)[:n]
        return [{"nome": f.name, "caminho": str(f), "bytes": f.stat().st_size, "quando": f.stat().st_mtime} for f in fs]

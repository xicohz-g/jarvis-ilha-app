# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Túnel próprio do celular: leva o portão (127.0.0.1:8797) para a internet, sem conta e sem abrir o roteador.

O cloudflared devolve um endereço https novo a cada vez. O PC publica esse endereço CIFRADO (AES-GCM com a chave do
aparelho) num canal secreto do ntfy.sh; o celular lê, decifra e conecta. O ntfy só vê texto embaralhado.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import onde
import registro

BASE = Path(__file__).resolve().parent.parent
PASTA = onde.DADOS
NTFY = "https://ntfy.sh"
OFICIAL = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
REPUBLICAR = 6 * 3600           # o ntfy guarda 12 h
_CRIA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_URL = re.compile(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")


# ---------------- endereço cifrado (o celular faz a mesma conta em Kotlin) ----------------
def canal(chave: bytes) -> str:
    return "ji" + hashlib.sha256(b"canal|" + chave).hexdigest()[:40]


def _chave_aes(chave: bytes) -> bytes:
    return hmac.new(chave, b"tunel", hashlib.sha256).digest()


def cifrar(chave: bytes, url: str, ts: int | None = None, nonce: bytes | None = None) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = nonce or os.urandom(12)
    claro = json.dumps({"u": url, "t": int(ts or time.time())}, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(nonce + AESGCM(_chave_aes(chave)).encrypt(nonce, claro, b"jarvis-ilha")).decode().rstrip("=")


def decifrar(chave: bytes, texto: str) -> dict:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    b = base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))
    return json.loads(AESGCM(_chave_aes(chave)).decrypt(b[:12], b[12:], b"jarvis-ilha"))


def publicar(chave: bytes, url: str) -> bool:
    req = urllib.request.Request(f"{NTFY}/{canal(chave)}", data=cifrar(chave, url).encode(), method="POST",
                                 headers={"User-Agent": "jarvis", "X-Priority": "1"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status == 200
    except Exception:
        return False


def nome_existe(url: str) -> bool:
    """O endereço novo já está na internet? Pergunta por HTTPS, fora do DNS do PC e da casa: perguntar cedo demais ali
    faz o "não existe" ficar guardado por minutos, e o celular que lê o QR na hora não abre a página."""
    nome = url.split("//")[-1].split("/")[0]
    with urllib.request.urlopen(f"https://dns.google/resolve?name={nome}&type=A", timeout=4) as r:
        return bool(json.load(r).get("Answer"))


# ---------------- cloudflared ----------------
def achar_exe() -> Path | None:
    import shutil
    for p in (PASTA / "bin" / "cloudflared.exe", onde.BASE / "bin" / "cloudflared.exe"):      # o segundo vem com o instalador
        if p.is_file():
            return p
    w = shutil.which("cloudflared")
    return Path(w) if w else None


def baixar_exe() -> Path:
    """Quem roda pelo código não tem o cloudflared: vem do GitHub oficial da Cloudflare, uma vez só."""
    p = PASTA / "bin" / "cloudflared.exe"
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".baixando")
    with urllib.request.urlopen(urllib.request.Request(OFICIAL, headers={"User-Agent": "jarvis"}), timeout=60) as r, open(tmp, "wb") as f:
        while b := r.read(1 << 18):
            f.write(b)
    with open(tmp, "rb") as f:
        inteiro = f.read(2) == b"MZ" and tmp.stat().st_size > 10_000_000
    if not inteiro:
        tmp.unlink(missing_ok=True)
        raise OSError("o cloudflared veio pela metade")
    os.replace(tmp, p)
    return p


class Tunel:
    def __init__(self, porta: int, chaves, ao_mudar=lambda: None):
        self.porta, self.chaves, self.ao_mudar = porta, chaves, ao_mudar
        self.url, self.estado, self.erro = "", "desligado", ""
        self._proc: subprocess.Popen | None = None
        self._parar = threading.Event()
        self._avisado = 0.0
        self._t: threading.Thread | None = None

    def ligar(self) -> None:
        if self._t and self._t.is_alive():
            return
        self._parar.clear()
        self._t = threading.Thread(target=self._laco, daemon=True, name="tunel")
        self._t.start()

    def desligar(self) -> None:
        self._parar.set()
        self._matar()
        self._mudar("desligado", "")

    def _mudar(self, estado: str, url: str, erro: str = "") -> None:
        self.estado, self.url, self.erro = estado, url, erro
        try:
            self.ao_mudar()
        except Exception:
            pass

    def _matar(self) -> None:
        p, self._proc = self._proc, None
        if p and p.poll() is None:
            p.kill()

    def avisar(self) -> bool:
        """Publica o endereço atual para cada aparelho pareado. Chamado também quando um celular novo é pareado."""
        if not self.url:
            return False
        ok = all([publicar(k, self.url) for k in self.chaves()])
        self._avisado = time.time() if ok else time.time() - REPUBLICAR + 120   # deu errado: de novo em 2 min
        return ok

    def _laco(self) -> None:
        falhas = 0
        while not self._parar.is_set():
            exe = achar_exe()
            if not exe:
                self._mudar("baixando", "")
                try:
                    exe = baixar_exe()
                except OSError as e:
                    registro.anotar("erro", f"cloudflared: {e}")
                    self._mudar("erro", "", "Não consegui baixar o que falta para ligar o celular. Confira a internet; eu tento de novo sozinho.")
                    self._parar.wait(60)
                    continue
            self._mudar("ligando", "")
            inicio = time.time()
            try:
                self._uma_vez(exe)
            except Exception as e:  # noqa: BLE001
                registro.anotar("erro", f"túnel: {e}")
            self._matar()
            if self._parar.is_set():
                return
            falhas = 0 if time.time() - inicio > 600 else falhas + 1
            self._mudar("ligando", "", "a ligação caiu; religando")
            self._parar.wait(min(300, 3 * 2 ** min(falhas, 7)))

    def _esperar_nome(self, url: str) -> None:
        """Só mostra o QR quando o endereço funciona. Sem resposta da consulta, espera um tempo que costuma bastar."""
        fim = time.time() + 20
        while time.time() < fim:
            try:
                if nome_existe(url):
                    self._parar.wait(1.5)       # os outros servidores de nome pegam logo depois
                    return
            except Exception:  # noqa: BLE001
                self._parar.wait(5)
                return
            if self._parar.wait(0.7):
                return

    @staticmethod
    def _matar_orfao(vazio: Path) -> None:
        """Se o núcleo caiu de mau jeito, o cloudflared dele ficou para trás. Só mexe no que tem a nossa configuração."""
        import psutil
        for p in psutil.process_iter(["name", "cmdline"]):
            if (p.info["name"] or "").lower() == "cloudflared.exe" and str(vazio) in (p.info["cmdline"] or []):
                p.kill()

    def _uma_vez(self, exe: Path) -> None:
        # --config vazio: não pega configuração de outro túnel que ele tenha no PC
        vazio = PASTA / "bin" / "tunel-vazio.yml"
        vazio.parent.mkdir(parents=True, exist_ok=True)
        vazio.write_text("", encoding="utf-8")
        self._matar_orfao(vazio)
        self._proc = p = subprocess.Popen(
            [str(exe), "tunnel", "--config", str(vazio), "--no-autoupdate", "--url", f"http://127.0.0.1:{self.porta}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=_CRIA,
            text=True, encoding="utf-8", errors="replace")
        achou = {}

        def ler():
            for l in p.stderr:
                m = _URL.search(l)
                if m and "url" not in achou:
                    achou["url"] = m.group(0)
                if "Registered tunnel connection" in l:
                    achou["no_ar"] = True
        threading.Thread(target=ler, daemon=True).start()
        fim = time.time() + 45
        while time.time() < fim and not (achou.get("url") and achou.get("no_ar")) and p.poll() is None:
            if self._parar.wait(0.3):
                return
        if not achou.get("url") or p.poll() is not None:
            raise RuntimeError("o cloudflared não deu endereço")
        self._esperar_nome(achou["url"])
        if self._parar.is_set():
            return
        self._mudar("no_ar", achou["url"])
        registro.anotar("tunel", "no ar")
        self.avisar()
        while p.poll() is None and not self._parar.wait(5):
            if time.time() - self._avisado > REPUBLICAR:
                self.avisar()

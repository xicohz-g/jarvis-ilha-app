"""O navegador do Jarvis: Chrome com perfil próprio (dados/navegador), comandado pelo Playwright.

Tudo do Playwright roda numa thread só (é regra dele); as outras pedem com `fazer(fn)`.

    nav.entrar("https://chatgpt.com")     # abre SEM comando, para o dono fazer login na mão; fecha e pronto
    with nav.usar(): nav.fazer(lambda n: n.pagina().goto(url))
"""
from __future__ import annotations

import queue
import re
import shutil
import subprocess
import threading
import time
from concurrent.futures import Future
from pathlib import Path

PASTA = Path(__file__).resolve().parent / "dados"
LARGURA, ALTURA = 1280, 800
_LOCAL_JARVIS = re.compile(r"(?:localhost|127\.0\.0\.1|\[::1\]|0\.0\.0\.0)", re.I)


def _chrome() -> str:
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
        if Path(p).is_file():
            return p
    return shutil.which("chrome") or ""


def endereco_ok(url: str, local: bool = False) -> str:
    u = (url or "").strip()
    if u and "://" not in u:
        u = "https://" + u
    if not re.match(r"^https?://", u, re.I):
        raise ValueError("só abro endereço http ou https")
    if not local and _LOCAL_JARVIS.search(u.split("/")[2]):
        raise PermissionError("esse endereço é do próprio PC; não abro por aqui")
    return u


class Navegador:
    def __init__(self, perfil: Path | None = None, invisivel: bool = False, local: bool = False):
        self._perfil, self.invisivel, self.local = perfil, invisivel, local
        self._fila: queue.Queue = queue.Queue()
        self._t: threading.Thread | None = None
        self._ctx = None
        self._pw = None
        self._atual = None
        self._manual: subprocess.Popen | None = None
        self.uso = threading.RLock()        # um trabalho por vez no navegador
        self._ult = time.time()

    @property
    def perfil(self) -> Path:
        return self._perfil or PASTA / "navegador"

    # ---- thread do Playwright ----
    def _laco(self) -> None:
        while True:
            try:
                fn, fut = self._fila.get(timeout=30)
            except queue.Empty:
                if self._ctx and time.time() - self._ult > 600:
                    self._fechar()
                continue
            if fut.set_running_or_notify_cancel():
                try:
                    fut.set_result(fn(self))
                except BaseException as e:  # noqa: BLE001
                    fut.set_exception(e)
            self._ult = time.time()

    def fazer(self, fn, espera: float = 120):
        if self._t is None:
            self._t = threading.Thread(target=self._laco, daemon=True, name="navegador")
            self._t.start()
        fut: Future = Future()
        self._fila.put((fn, fut))
        return fut.result(timeout=espera)

    # ---- só dentro da thread ----
    def _abrir(self) -> None:
        if self._manual and self._manual.poll() is None:
            raise RuntimeError("o navegador do Jarvis está aberto para você fazer login; feche a janela dele e eu continuo")
        from playwright.sync_api import sync_playwright
        if self._pw is None:
            self._pw = sync_playwright().start()
        self.perfil.mkdir(parents=True, exist_ok=True)
        try:
            self._ctx = self._pw.chromium.launch_persistent_context(
                str(self.perfil), executable_path=_chrome() or None, headless=self.invisivel, locale="pt-BR",
                viewport={"width": LARGURA, "height": ALTURA}, chromium_sandbox=True, accept_downloads=True)
        except Exception as e:
            raise RuntimeError("não consegui abrir o navegador do Jarvis (a janela dele já está aberta?): " + str(e)[:160]) from None
        self._ctx.on("close", lambda *_: self._sumiu())
        self._ctx.on("page", self._nova)
        for p in self._ctx.pages:
            self._nova(p)

    def _sumiu(self) -> None:
        self._ctx, self._atual = None, None

    def _nova(self, p) -> None:
        self._atual = p
        p.on("download", self._baixou)
        p.on("dialog", lambda d: d.dismiss())

    @staticmethod
    def _baixou(d) -> None:
        pasta = Path.home() / "Downloads" / "Jarvis"
        pasta.mkdir(parents=True, exist_ok=True)
        nome = re.sub(r'[\\/:*?"<>|]+', "_", d.suggested_filename or "arquivo")[:120]
        alvo = pasta / nome
        i = 1
        while alvo.exists():
            alvo = pasta / f"{Path(nome).stem} ({i}){Path(nome).suffix}"
            i += 1
        d.save_as(str(alvo))

    def pagina(self):
        if self._ctx is None:
            self._abrir()
        if self._atual is None or self._atual.is_closed():
            vivas = [p for p in self._ctx.pages if not p.is_closed()]
            self._atual = vivas[-1] if vivas else self._ctx.new_page()
        return self._atual

    def ir(self, url: str) -> None:
        self.pagina().goto(endereco_ok(url, self.local), wait_until="domcontentloaded", timeout=45_000)

    def _fechar(self) -> None:
        c, self._ctx, self._atual = self._ctx, None, None
        if c:
            try:
                c.close()
            except Exception:
                pass

    # ---- de qualquer thread ----
    def fechar(self) -> None:
        if self._t:
            self.fazer(lambda n: n._fechar(), 20)

    def aberto(self) -> bool:
        return self._ctx is not None

    def entrar(self, url: str = "") -> str:
        """Abre o Chrome comum neste perfil, sem ninguém comandando: o dono entra nas contas e fecha."""
        if self._manual and self._manual.poll() is None:
            return "O navegador do Jarvis já está aberto."
        self.fechar()
        self.perfil.mkdir(parents=True, exist_ok=True)
        exe = _chrome()
        if not exe:
            raise RuntimeError("não achei o Chrome neste PC")
        self._manual = subprocess.Popen([exe, f"--user-data-dir={self.perfil}", "--no-first-run",
                                         "--no-default-browser-check", endereco_ok(url or "https://www.google.com", self.local)])
        return "Abri o navegador do Jarvis. Entre na sua conta e feche a janela quando terminar."


nav = Navegador()

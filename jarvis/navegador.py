# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""O navegador do Jarvis: Chrome com perfil próprio (dados/navegador), comandado pelo Playwright.

Tudo do Playwright roda numa thread só (é regra dele); as outras pedem com `fazer(fn)`.

    nav.entrar("https://chatgpt.com")     # abre SEM comando, para o dono fazer login na mão; fecha e pronto
    with nav.trabalho("ab12"): nav.fazer(lambda n: n.pagina().goto(url))   # cada trabalho na sua aba
"""
from __future__ import annotations

import queue
import re
import shutil
import subprocess
import threading
import time
from concurrent.futures import Future
from contextlib import contextmanager
from pathlib import Path

import onde

PASTA = onde.DADOS
LARGURA, ALTURA = 1280, 800
_eu = threading.local()      # .dono = trabalho desta thread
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
    def __init__(self, perfil: Path | None = None, invisivel: bool = False, local: bool = False, longe: bool = False):
        """longe=True: o de pesquisa. A janela nasce fora da tela para não atrapalhar, e nada é baixado."""
        self._perfil, self.invisivel, self.local, self.longe = perfil, invisivel, local, longe
        self._fila: queue.Queue = queue.Queue()
        self._t: threading.Thread | None = None
        self._ctx = None
        self._pw = None
        self._abas: dict[str, list] = {}    # trabalho -> as abas dele (a última é a atual)
        self._dono = ""                     # de quem é o pedido que está rodando agora
        self._usando: set[str] = set()
        self._manual: subprocess.Popen | None = None
        self._ult = time.time()

    @property
    def perfil(self) -> Path:
        return self._perfil or PASTA / "navegador"

    # ---- thread do Playwright ----
    def _laco(self) -> None:
        while True:
            try:
                fn, fut, self._dono = self._fila.get(timeout=30)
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
        self._fila.put((fn, fut, getattr(_eu, "dono", "")))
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
                viewport={"width": LARGURA, "height": ALTURA}, chromium_sandbox=True, accept_downloads=not self.longe,
                args=["--window-position=-9000,-9000", "--mute-audio"] if self.longe else [])
        except Exception as e:
            raise RuntimeError("não consegui abrir o navegador do Jarvis (a janela dele já está aberta?): " + str(e)[:160]) from None
        self._ctx.on("close", lambda *_: self._sumiu())
        self._ctx.on("page", self._nova)
        for p in self._ctx.pages:
            self._nova(p)

    def _sumiu(self) -> None:
        self._ctx, self._abas = None, {}

    def _nova(self, p) -> None:
        dono = self._dono
        try:       # janela que um site abriu é do trabalho que estava naquele site
            mae = p.opener()
            dono = next((d for d, ps in self._abas.items() if mae in ps), dono) if mae else dono
        except Exception:
            pass
        self._abas.setdefault(dono, []).append(p)
        if not self.longe:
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
        def vivas(d):
            self._abas[d] = [p for p in self._abas.get(d, []) if not p.is_closed()]
            return self._abas[d]
        if vivas(self._dono):
            return self._abas[self._dono][-1]
        em_branco = next((p for p in vivas("") if p.url == "about:blank"), None)
        if em_branco:       # a aba vazia que nasce com o navegador
            self._abas[""].remove(em_branco)
            self._abas[self._dono].append(em_branco)
            return em_branco
        p = self._ctx.new_page()
        if p not in self._abas[self._dono]:
            self._abas[self._dono].append(p)
        return p

    def _largar(self, dono: str) -> None:
        """O trabalho acabou: as abas ficam abertas para o dono ver, mas não juntam mais que 5."""
        velhas = [p for p in self._abas.pop(dono, []) if not p.is_closed()]
        livres = self._abas.setdefault("", [])
        livres += velhas
        while len(livres) > 5:
            livres.pop(0).close()

    def ir(self, url: str) -> None:
        self.pagina().goto(endereco_ok(url, self.local), wait_until="domcontentloaded", timeout=45_000)

    def _fechar(self) -> None:
        c, self._ctx, self._abas = self._ctx, None, {}
        if c:
            try:
                c.close()
            except Exception:
                pass

    # ---- de qualquer thread ----
    @contextmanager
    def trabalho(self, dono: str):
        """Tudo que esta thread pedir ao navegador vai para as abas deste trabalho."""
        antes = getattr(_eu, "dono", "")
        _eu.dono = dono
        self._usando.add(dono)
        try:
            yield self
        finally:
            _eu.dono = antes
            self._usando.discard(dono)
            if self._ctx:
                try:
                    self.fazer(lambda n: n._largar(dono), 20)
                except Exception:
                    pass

    def fechar(self) -> None:
        if self._t:
            self.fazer(lambda n: n._fechar(), 20)

    def aberto(self) -> bool:
        return self._ctx is not None

    def entrar(self, url: str = "") -> str:
        """Abre o Chrome comum neste perfil, sem ninguém comandando: o dono entra nas contas e fecha."""
        if self._manual and self._manual.poll() is None:
            return "O navegador do Jarvis já está aberto."
        if self._ctx and self._usando - {getattr(_eu, "dono", "")}:
            raise RuntimeError("outro trabalho está usando o navegador agora; tente de novo quando ele terminar")
        self.fechar()
        self.perfil.mkdir(parents=True, exist_ok=True)
        exe = _chrome()
        if not exe:
            raise RuntimeError("não achei o Chrome neste PC")
        self._manual = subprocess.Popen([exe, f"--user-data-dir={self.perfil}", "--no-first-run",
                                         "--no-default-browser-check", endereco_ok(url or "https://www.google.com", self.local)])
        return "Abri o navegador do Jarvis. Entre na sua conta e feche a janela quando terminar."


nav = Navegador()

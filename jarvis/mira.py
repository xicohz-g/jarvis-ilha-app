# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""A mira do modo ao vivo: acha o botão certo pelo NOME que o Windows dá a ele, porque a IA vê a tela rápido mas aponta torto.

    mira.achar("Salvar", 610, 40)      -> Alvo(nome="Salvar", x, y, w, h)  ou None    (pontos da tela, em pixels)
    mira.tampar(img, monitor)          -> pinta de preto as janelas que a pessoa não quer que eu veja (cofres de senha)
    mira.Dono()                        -> percebe quando ela mexe no mouse ou no teclado, para eu dar a vez
"""
from __future__ import annotations

import ctypes
import difflib
import re
import threading
import time
import unicodedata
from ctypes import wintypes
from typing import NamedTuple


class Alvo(NamedTuple):
    nome: str
    x: int
    y: int
    w: int
    h: int

    @property
    def meio(self) -> tuple[int, int]:
        return self.x + self.w // 2, self.y + self.h // 2


def limpo(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9+%$&/ ]+", " ", t).split())


_SOBRA = re.compile(r"^(?:o |a |no |na |em )?(?:botao|campo|caixa|icone|link|aba|menu|opcao|item|celula|texto|janela|pasta|arquivo)(?: d[eoa]| com)? ")


def parecido(quer: str, tem: str) -> float:
    """0 a 1: o quanto este nome é o que a IA disse."""
    a, b = limpo(quer), limpo(tem)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    a = _SOBRA.sub("", a) or a
    if a == b:
        return 0.98
    if re.search(rf"(?:^| ){re.escape(a)}(?: |$)", b):
        return 0.72 + 0.24 * len(a) / len(b)
    if len(b) > 2 and re.search(rf"(?:^| ){re.escape(b)}(?: |$)", a):
        return 0.66 + 0.2 * len(b) / len(a)
    r = difflib.SequenceMatcher(None, a, b).ratio()
    return r * 0.9 if r > 0.8 else 0.0


def escolher(quer: str, x: float, y: float, itens: list[Alvo]) -> Alvo | None:
    """O nome manda; a distância desempata. Dois iguais longe do ponto continuam sendo do mais perto."""
    bons = [(parecido(quer, i.nome), i) for i in itens if i.w > 2 and i.h > 2]
    melhor = max((s for s, _ in bons), default=0)
    if melhor < 0.68:
        return None

    def longe(i):
        dx = max(i.x - x, 0, x - (i.x + i.w))
        dy = max(i.y - y, 0, y - (i.y + i.h))
        return (dx * dx + dy * dy) ** .5
    return min((i for s, i in bons if s >= melhor - 0.06), key=lambda i: (longe(i), i.w * i.h))


# tipos em que se clica ou se escreve (ids da Automação do Windows)
_CLICA = (50000, 50002, 50003, 50004, 50005, 50007, 50011, 50013, 50019, 50024, 50029, 50031, 50030, 50020, 50006, 50035)


def _itens_do_windows(hwnd: int, maximo: int = 1500) -> list[Alvo]:
    """Tudo que tem nome e está visível na janela, numa ida só ao programa. Os testes trocam esta função."""
    import superficies
    u = superficies.Tela._uia()
    lib, a = u.UIA_dll, u.iuia
    cache = a.CreateCacheRequest()
    for p in (30005, 30001, 30003):          # nome, retângulo, tipo
        cache.AddProperty(p)
    cond = a.CreateAndCondition(a.CreatePropertyCondition(30022, False), a.CreatePropertyCondition(30016, True))   # à vista, e é um controle
    achou = a.ElementFromHandle(wintypes.HWND(hwnd)).FindAllBuildCache(lib.TreeScope_Descendants, cond, cache)
    out = []
    for i in range(min(achou.Length, maximo)):
        e = achou.GetElement(i)
        try:
            n = e.CachedName
            if not n or e.CachedControlType not in _CLICA:
                continue
            r = e.CachedBoundingRectangle
            out.append(Alvo(n[:200], r.left, r.top, r.right - r.left, r.bottom - r.top))
        except Exception:  # noqa: BLE001 — o item sumiu no meio
            continue
    return out


ITENS = _itens_do_windows
_ocupado = threading.Lock()


def itens(hwnd: int, prazo: float = 1.3) -> list[Alvo]:
    """Programa travado não me trava: passou do prazo, sigo sem os nomes."""
    if not _ocupado.acquire(blocking=False):
        return []
    caixa: list = []

    def ler():
        try:
            caixa.append(ITENS(hwnd))
        except Exception:  # noqa: BLE001
            caixa.append([])
        finally:
            _ocupado.release()
    t = threading.Thread(target=ler, daemon=True, name="mira")
    t.start()
    t.join(prazo)
    return caixa[0] if caixa else []


def raiz_em(x: int, y: int) -> int:
    u = ctypes.windll.user32
    u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [wintypes.POINT], wintypes.HWND
    u.GetAncestor.argtypes, u.GetAncestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
    h = u.WindowFromPoint(wintypes.POINT(int(x), int(y)))
    return (u.GetAncestor(h, 2) or h or 0) if h else 0


def da_frente() -> int:
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = wintypes.HWND
    return u.GetForegroundWindow() or 0


def achar(quer: str, x: int, y: int) -> Alvo | None:
    """Procura na janela da frente (menu aberto conta) e na janela que está embaixo do ponto."""
    vistas = []
    for h in dict.fromkeys((da_frente(), raiz_em(x, y))):
        if h:
            vistas += itens(h)
    return escolher(quer, x, y, vistas)


# ---------------- o que eu não vejo ----------------
ESCONDER = ("1password", "bitwarden", "keepass", "lastpass", "dashlane", "nordpass", "gerenciador de senhas", "password manager",
            "configuracoes do jarvis", "gerenciador de credenciais", "credential manager", "senhas - google", "chrome://password", "autenticador", "authenticator")


def _janelas_visiveis() -> list[tuple[int, str, tuple[int, int, int, int], bool]]:
    """De cima para baixo: (janela, título e programa, área, tampa mesmo o que está atrás?)."""
    import superficies
    u, out = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cada(h, _):
        if u.IsWindowVisible(wintypes.HWND(h)) and not u.IsIconic(wintypes.HWND(h)):
            t = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(wintypes.HWND(h), t, 256)
            r, fora = wintypes.RECT(), ctypes.c_int(0)
            ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(h), 14, ctypes.byref(fora), 4)      # janela de outra área de trabalho
            u.GetWindowRect(wintypes.HWND(h), ctypes.byref(r))
            if t.value and not fora.value and r.right > r.left:
                out.append((h, t.value, (r.left, r.top, r.right, r.bottom), not u.GetWindowLongW(wintypes.HWND(h), -20) & 0x80020))
        return True
    u.EnumWindows(cada, 0)
    return [(h, t + " | " + (superficies.Tela._dono_da_janela(wintypes.HWND(h)).split(" ")[0] if len(out) < 60 else ""), r, s) for h, t, r, s in out]


JANELAS = _janelas_visiveis


def escondidas(minhas=()) -> list[tuple[int, int, int, int]]:
    """As áreas que viram preto: cofres de senha e o que ela pediu para eu não ver. Só escapa a janela tampada por inteiro por outra."""
    nomes = [limpo(n) for n in (*ESCONDER, *minhas) if limpo(n)]
    out, acima = [], []
    for _h, t, r, solida in JANELAS():
        if any(n in limpo(t) for n in nomes):
            if not any(a[0] <= r[0] and a[1] <= r[1] and a[2] >= r[2] and a[3] >= r[3] for a in acima):
                out.append(r)
        elif solida:
            acima.append(r)
    return out


def tampar(img, m: dict, areas):
    """img = imagem BGR do monitor m."""
    if areas:
        img = img.copy()
    for l, t, r, b in areas:
        img[max(0, t - m["y"]):max(0, b - m["y"]), max(0, l - m["x"]):max(0, r - m["x"])] = 0
    return img


# ---------------- a vez é dela ----------------
class Dono:
    """Olha 30 vezes por segundo se ELA mexeu. O que eu mesmo mexo aviso em `meu()`, para não me confundir com ela.

    Mexeu ou digitou: eu espero ela parar. Esc duas vezes em um segundo: paro de vez."""
    FOLGA = 1.1          # quanto espero depois que ela larga

    def __init__(self, cursor=None, teclas=None, relogio=time.monotonic):
        self._cursor, self._teclas, self._t = cursor or self._ver_cursor, teclas or self._ver_teclas, relogio
        self._onde = self._cursor()
        self._ate_meu = 0.0
        self.mexeu_em = -99.0
        self._esc: list[float] = []
        self._esc_antes = False
        self.quer_parar = False

    @staticmethod
    def _ver_cursor():
        p = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
        return p.x, p.y

    @staticmethod
    def _ver_teclas() -> set[int]:
        f = ctypes.windll.user32.GetAsyncKeyState
        return {k for k in (*range(0x01, 0x07), 0x08, 0x09, 0x0D, 0x1B, 0x20, *range(0x21, 0x2F), *range(0x30, 0x5B), *range(0x60, 0x70), *range(0xBA, 0xE0)) if f(k) & 0x8000}

    def meu(self, seg: float = 0.25) -> None:
        """Vou mexer agora, por este tempo."""
        self._ate_meu = max(self._ate_meu, self._t() + seg)

    def ver(self) -> None:
        agora, onde, tk = self._t(), self._cursor(), self._teclas()
        esc = 0x1B in tk
        if esc and not self._esc_antes and agora > self._ate_meu:
            self._esc = [e for e in self._esc if agora - e < 1.0] + [agora]
            self.quer_parar = self.quer_parar or len(self._esc) >= 2
        self._esc_antes = esc
        if agora < self._ate_meu:
            self._onde = onde
            return
        if abs(onde[0] - self._onde[0]) + abs(onde[1] - self._onde[1]) > 6 or tk - {0x1B}:
            self.mexeu_em = agora
        self._onde = onde

    def mexendo(self) -> bool:
        return self._t() - self.mexeu_em < self.FOLGA

    def usando_mouse(self) -> bool:
        """Mexeu há pouco: depois de clicar eu devolvo a seta para onde estava."""
        return self._t() - self.mexeu_em < 8

# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Os monitores do PC: quais existem, qual é o principal, onde cada um fica, e a imagem de um deles ou de todos juntos.

    telas.listar()            -> [{"id", "n": 1, "nome": "AOC", "x", "y", "w", "h", "principal": True}, …]
    telas.achar("segundo")    -> o monitor pedido em português: "2", "principal", "da direita", "lg", "onde está o mouse"…
    telas.achar("todas")      -> a área que junta todos
    telas.foto(t)             -> imagem BGR (numpy) daquele monitor

O número 1 é sempre o principal; os outros vão da esquerda para a direita. O `id` é o do aparelho: continua o mesmo se a pessoa
trocar a ordem no Windows. Nada fica guardado entre uma chamada e outra: se ligar ou tirar um monitor, a próxima já vê.
"""
from __future__ import annotations

import ctypes
import re
import threading
import unicodedata
from ctypes import wintypes

TODAS = "todas"
_MARCAS = {"AOC": "AOC", "GSM": "LG", "SAM": "Samsung", "SEC": "Samsung", "DEL": "Dell", "ACR": "Acer", "BNQ": "BenQ", "HWP": "HP",
           "HPN": "HP", "PHL": "Philips", "LEN": "Lenovo", "AUS": "ASUS", "MSI": "MSI", "VSC": "ViewSonic", "GBT": "Gigabyte",
           "SNY": "Sony", "TCL": "TCL", "BOE": "tela do notebook", "AUO": "tela do notebook", "LGD": "tela do notebook",
           "CMN": "tela do notebook", "SDC": "tela do notebook", "IVM": "iiyama", "HEC": "Hisense", "MTC": "Mitsubishi"}


class _MONITORINFOEX(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD),
                ("szDevice", wintypes.WCHAR * 32)]


class _DISPLAY_DEVICE(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("DeviceName", wintypes.WCHAR * 32), ("DeviceString", wintypes.WCHAR * 128),
                ("StateFlags", wintypes.DWORD), ("DeviceID", wintypes.WCHAR * 128), ("DeviceKey", wintypes.WCHAR * 128)]


def _ver_de_verdade() -> None:
    """Sem isto o Windows mente o tamanho dos monitores com zoom (125%, 150%)."""
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:  # noqa: BLE001 — Windows antigo, ou o programa já escolheu
        pass


_visto = False


def _do_windows() -> list[dict]:
    """O que o Windows diz agora. Os testes trocam esta função."""
    global _visto
    if not _visto:
        _visto = True
        _ver_de_verdade()
    u, out = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    def cada(h, _dc, _r, _p):
        i = _MONITORINFOEX(cbSize=ctypes.sizeof(_MONITORINFOEX))
        if u.GetMonitorInfoW(wintypes.HMONITOR(h), ctypes.byref(i)):
            d = _DISPLAY_DEVICE(cb=ctypes.sizeof(_DISPLAY_DEVICE))
            achou = u.EnumDisplayDevicesW(i.szDevice, 0, ctypes.byref(d), 1)
            r, w = i.rcMonitor, i.rcWork
            out.append({"id": d.DeviceID if achou and d.DeviceID else i.szDevice, "x": r.left, "y": r.top, "w": r.right - r.left,
                        "h": r.bottom - r.top, "principal": bool(i.dwFlags & 1), "util": [w.left, w.top, w.right - w.left, w.bottom - w.top]})
        return True
    u.EnumDisplayMonitors(None, None, cada, 0)
    return out


LER = _do_windows


def listar() -> list[dict]:
    ms = sorted(LER(), key=lambda m: (not m["principal"], m["x"], m["y"]))
    marcas = [_marca(m["id"]) for m in ms]
    for i, m in enumerate(ms):
        m["n"] = i + 1
        m["nome"] = marcas[i] or f"Monitor {i + 1}"
        if marcas[i] and marcas.count(marcas[i]) > 1:
            m["nome"] += f" {marcas[:i + 1].count(marcas[i])}"
    return ms


def _marca(mid: str) -> str:
    m = re.search(r"DISPLAY#([A-Z]{3})[0-9A-F]{4}", mid or "", re.I)
    return _MARCAS.get(m.group(1).upper(), "") if m else ""


def junta(ms: list[dict] | None = None) -> dict:
    """Todos os monitores vistos como uma tela só."""
    ms = ms or listar()
    if not ms:
        raise RuntimeError("o Windows não mostrou nenhum monitor")
    x, y = min(m["x"] for m in ms), min(m["y"] for m in ms)
    return {"id": TODAS, "n": 0, "nome": "Todas as telas", "principal": False, "x": x, "y": y,
            "w": max(m["x"] + m["w"] for m in ms) - x, "h": max(m["y"] + m["h"] for m in ms) - y}


def _limpo(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")
    return " ".join(t.split())


_ORDEM = {"primeir": 1, "segund": 2, "terceir": 3, "quart": 4, "um": 1, "dois": 2, "tres": 3, "quatro": 4}


def _cursor() -> tuple[int, int]:
    p = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def do_ponto(x: int, y: int, ms: list[dict] | None = None) -> dict:
    """O monitor que tem esse ponto; fora de todos, o mais perto."""
    ms = ms or listar()

    def longe(m):
        dx = max(m["x"] - x, 0, x - (m["x"] + m["w"] - 1))
        dy = max(m["y"] - y, 0, y - (m["y"] + m["h"] - 1))
        return dx * dx + dy * dy
    return min(ms, key=longe)


def _da_frente(ms: list[dict]) -> dict:
    u = ctypes.windll.user32
    r = wintypes.RECT()
    u.GetForegroundWindow.restype = wintypes.HWND
    h = u.GetForegroundWindow()
    if h and u.GetWindowRect(wintypes.HWND(h), ctypes.byref(r)) and r.right > r.left:
        return do_ponto((r.left + r.right) // 2, (r.top + r.bottom) // 2, ms)
    return ms[0]


DA_FRENTE = _da_frente


def achar(qual="", atual: dict | None = None) -> dict:
    """O monitor que a pessoa disse. Vazio = principal. `atual` serve para "o outro". Não existe: ValueError com o que tem."""
    ms = listar()
    if not ms:
        raise RuntimeError("o Windows não mostrou nenhum monitor")
    if isinstance(qual, dict):
        qual = qual.get("id")
    cru = str(qual if qual is not None else "").strip()
    igual = next((m for m in ms if m["id"] == cru), None)
    if igual:
        return igual
    t = _limpo(cru)
    if not t or re.search(r"\b(principal|primari[ao])\b", t):
        return ms[0]
    if re.search(r"\b(todas?|todos|inteir[ao]|as duas|os dois|juntas?|juntos)\b", t):
        return junta(ms)
    if re.search(r"\b(mouse|cursor)\b", t):
        return do_ponto(*_cursor(), ms)
    if re.search(r"\b(frente|usando|aberta|atual)\b", t):
        return DA_FRENTE(ms)
    porx = sorted(ms, key=lambda m: m["x"])
    if "direita" in t:
        return porx[-1]
    if "esquerda" in t:
        return porx[0]
    pory = sorted(ms, key=lambda m: m["y"])
    if re.search(r"\b(cima|alto)\b", t):
        return pory[0]
    if re.search(r"\b(baixo)\b", t):
        return pory[-1]
    if re.search(r"\b(outr[ao]|secundari[ao])\b", t):
        if len(ms) < 2:
            raise ValueError("só tem um monitor ligado")
        de = next((m for m in ms if atual and m["id"] == atual.get("id")), ms[0])
        return ms[1] if de is ms[0] else ms[0]
    marca = next((m for m in ms if _limpo(m["nome"]) in t), None)
    if marca:
        return marca
    n = re.search(r"\d+", t)
    quer = int(n.group()) if n else next((v for k, v in _ORDEM.items() if re.search(rf"\b{k}[oa]?\b", t)), 0)
    if 1 <= quer <= len(ms):
        return ms[quer - 1]
    raise ValueError(f"não achei esse monitor. Tem {texto(ms)}")


def ou_principal(mid: str) -> dict:
    """O monitor escolhido antes; se ele foi tirado da tomada, o principal."""
    ms = listar()
    if mid == TODAS:
        return junta(ms)
    return next((m for m in ms if m["id"] == mid), ms[0])


def texto(ms: list[dict] | None = None) -> str:
    ms = ms or listar()
    if len(ms) == 1:
        return f"um monitor: {ms[0]['nome']}, {ms[0]['w']} por {ms[0]['h']}"
    lado = sorted(ms, key=lambda m: m["x"])

    def um(m):
        onde = "principal" if m["principal"] else ("à esquerda" if lado.index(m) < lado.index(ms[0]) else "à direita" if m["x"] >= ms[0]["x"] + ms[0]["w"]
                                                   else "acima" if m["y"] < ms[0]["y"] else "abaixo")
        return f"{m['n']} = {m['nome']} ({onde}, {m['w']} por {m['h']})"
    return f"{len(ms)} monitores: " + "; ".join(um(m) for m in ms)


def para_tela(ms: list[dict] | None = None) -> list[dict]:
    """O que o celular e as páginas precisam para desenhar a escolha."""
    return [{k: m[k] for k in ("id", "n", "nome", "x", "y", "w", "h", "principal")} for m in (ms or listar())]


def assinatura(ms: list[dict] | None = None) -> tuple:
    """Muda quando alguém liga, tira ou troca um monitor de lugar."""
    return tuple((m["id"], m["x"], m["y"], m["w"], m["h"], m["principal"]) for m in (ms or listar()))


# ---------------- a imagem ----------------
_local = threading.local()


def _mss():
    """Um capturador por thread: o Windows não deixa dividir."""
    s = getattr(_local, "s", None)
    if s is None:
        import mss
        s = _local.s = (getattr(mss, "MSS", None) or mss.mss)()
    return s


def largar() -> None:
    s = getattr(_local, "s", None)
    if s is not None:
        _local.s = None
        s.close()


def foto(m: dict):
    """A imagem do monitor (ou de todos), em BGR. Sem a seta do mouse."""
    import numpy as np
    area = {"left": m["x"], "top": m["y"], "width": m["w"], "height": m["h"]}
    try:
        t = _mss().grab(area)
    except Exception:  # noqa: BLE001 — trocou a resolução ou o Windows trancou: abre de novo uma vez
        largar()
        t = _mss().grab(area)
    return np.asarray(t)[:, :, :3]


# ---------------- avisar quando muda ----------------
def vigiar(ao_mudar, parar: threading.Event, cada: float = 2.0) -> None:
    """Roda numa thread: chama ao_mudar(lista, "entrou"|"saiu"|"mudou") quando os monitores mudam."""
    antes = listar()
    while not parar.wait(cada):
        try:
            agora = listar()
        except Exception:  # noqa: BLE001 — no meio da troca o Windows pode falhar uma vez
            continue
        if not agora or assinatura(agora) == assinatura(antes):
            continue
        a, b = {m["id"] for m in antes}, {m["id"] for m in agora}
        antes = agora
        ao_mudar(agora, "entrou" if b - a else "saiu" if a - b else "mudou")

# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Mãos do Jarvis no PC: mouse, teclado, janelas, volume, brilho, arquivos e print. Ações diretas e rápidas.

    maos.fazer({"acao": "volume", "valor": 30})   -> "Volume em 30%."
    maos.fazer({"acao": "digitar", "texto": "olá, ação!"})
    maos.print_tela()                             -> (jpeg, largura, altura, esquerda, topo)

Apagar de vez não existe aqui: "lixeira" manda para a Lixeira e quem chama pede o sim antes (ver PEDE_SIM).
"""
from __future__ import annotations

import csv
import ctypes
import io
import json
import os
import shutil
import subprocess
import time
import unicodedata
from ctypes import wintypes
from pathlib import Path

import onde
import telas

PASTA_DADOS = onde.DADOS
_CRIA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PEDE_SIM = {"lixeira", "encerrar_programa"}
ACOES = ["clicar", "duplo_clique", "clique_direito", "mover_mouse", "arrastar", "rolar", "digitar", "atalho",
         "janelas", "focar", "minimizar", "maximizar", "fechar_janela", "mostrar_area", "volume", "mudo", "brilho",
         "buscar_dentro", "criar_arquivo", "renomear", "organizar_pasta", "desfazer_arquivos", "configuracao", "tema", "energia",
         "bloquear", "achar_arquivo", "abrir_arquivo", "mover_arquivo", "copiar_arquivo", "nova_pasta", "ler_arquivo",
         "lixeira", "print", "telas", "mover_janela", "programas_abertos", "encerrar_programa", "saude"]


# ---------------- camada do sistema (os testes trocam por uma falsa) ----------------
class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _UNIAO(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("mi", _MOUSEINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _UNIAO)]


def eventos_unicode(texto: str) -> list[tuple[int, int, int]]:
    """(vk, scan, flags) para digitar qualquer letra. Enter e Tab vão como tecla de verdade."""
    out = []
    for ch in texto.replace("\r\n", "\n"):
        if ch in "\n\t":
            vk = 0x0D if ch == "\n" else 0x09
            out += [(vk, 0, 0), (vk, 0, 2)]
            continue
        b = ch.encode("utf-16-le")
        for i in range(0, len(b), 2):
            cod = int.from_bytes(b[i:i + 2], "little")
            out += [(0, cod, 4), (0, cod, 4 | 2)]
    return out


class Sistema:
    """Tudo que toca no Windows de verdade."""

    def tela(self) -> tuple[int, int, int, int]:
        u = ctypes.windll.user32
        return u.GetSystemMetrics(76), u.GetSystemMetrics(77), u.GetSystemMetrics(78), u.GetSystemMetrics(79)

    def mouse(self, x: int, y: int) -> None:
        ctypes.windll.user32.SetCursorPos(int(x), int(y))

    def botao(self, qual: str, baixo: bool) -> None:
        fl = {("esq", True): 2, ("esq", False): 4, ("dir", True): 8, ("dir", False): 16}[(qual, baixo)]
        self._mandar([_INPUT(0, _UNIAO(mi=_MOUSEINPUT(0, 0, 0, fl, 0, 0)))])

    def roda(self, passos: int) -> None:
        self._mandar([_INPUT(0, _UNIAO(mi=_MOUSEINPUT(0, 0, ctypes.c_uint32(passos * 120).value, 0x0800, 0, 0)))])

    def teclas(self, eventos: list[tuple[int, int, int]]) -> None:
        for i in range(0, len(eventos), 40):
            self._mandar([_INPUT(1, _UNIAO(ki=_KEYBDINPUT(vk, sc, fl, 0, 0))) for vk, sc, fl in eventos[i:i + 40]])
            time.sleep(0.01)

    @staticmethod
    def _mandar(lista) -> None:
        arr = (_INPUT * len(lista))(*lista)
        if ctypes.windll.user32.SendInput(len(lista), arr, ctypes.sizeof(_INPUT)) != len(lista):
            raise RuntimeError("o Windows não deixou (janela de administrador ou tela bloqueada)")

    def janelas(self) -> list[dict]:
        u = ctypes.windll.user32
        out = []
        frente = u.GetForegroundWindow()

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def cada(h, _):
            n = u.GetWindowTextLengthW(h)
            if u.IsWindowVisible(h) and n:
                buf = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(h, buf, n + 1)
                oculto = ctypes.c_int(0)
                ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(h), 14, ctypes.byref(oculto), 4)
                if not oculto.value and buf.value not in ("Program Manager",):
                    out.append({"id": int(h), "titulo": buf.value, "frente": h == frente, "min": bool(u.IsIconic(h))})
            return True
        u.EnumWindows(cada, 0)
        return out

    def janela(self, hid: int, cmd: str) -> None:
        u = ctypes.windll.user32
        h = wintypes.HWND(hid)
        if cmd == "focar":
            if u.IsIconic(h):
                u.ShowWindow(h, 9)
            # o Windows só troca o foco se a última tecla veio deste programa
            self.teclas([(0x12, 0, 0), (0x12, 0, 2)])
            u.SetForegroundWindow(h)
        elif cmd == "fechar":
            u.PostMessageW(h, 0x0010, 0, 0)
        else:
            u.ShowWindow(h, {"minimizar": 6, "maximizar": 3}[cmd])

    def area_janela(self, hid: int) -> tuple[int, int, int, int]:
        r = wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(wintypes.HWND(hid), ctypes.byref(r))
        return r.left, r.top, r.right - r.left, r.bottom - r.top

    def mover_janela(self, hid: int, area: tuple[int, int, int, int]) -> None:
        """Leva a janela para `area`. Se estava em tela cheia (maximizada), chega maximizada."""
        u = ctypes.windll.user32
        h = wintypes.HWND(hid)
        cheia = bool(u.IsZoomed(h))
        if cheia or u.IsIconic(h):
            u.ShowWindow(h, 9)
        x, y, w, a = area
        if not u.SetWindowPos(h, None, x, y, w, a, 0x0004 | 0x0010):
            raise RuntimeError("o Windows não deixou mexer nessa janela")
        if cheia:
            u.ShowWindow(h, 3)

    def volume(self, valor: float | None = None, mudo: bool | None = None) -> tuple[int, bool]:
        import comtypes
        comtypes.CoInitialize()
        from pycaw.pycaw import AudioUtilities
        ev = AudioUtilities.GetSpeakers().EndpointVolume
        if valor is not None:
            ev.SetMasterVolumeLevelScalar(max(0.0, min(1.0, valor / 100)), None)
            if valor > 0:
                ev.SetMute(0, None)
        if mudo is not None:
            ev.SetMute(1 if mudo else 0, None)
        return round(ev.GetMasterVolumeLevelScalar() * 100), bool(ev.GetMute())

    def brilho(self, valor: int) -> bool:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods -ErrorAction Stop)"
                            f" | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=1;Brightness={int(valor)}}}"],
                           capture_output=True, creationflags=_CRIA, timeout=15)
        return r.returncode == 0

    def bloquear(self) -> None:
        ctypes.windll.user32.LockWorkStation()

    def lixeira(self, caminho: str) -> bool:
        class OP(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_wchar_p),
                        ("pTo", ctypes.c_wchar_p), ("fFlags", ctypes.c_uint16), ("abortado", wintypes.BOOL),
                        ("mapa", ctypes.c_void_p), ("titulo", ctypes.c_wchar_p)]
        buf = ctypes.create_unicode_buffer(caminho + "\0")
        # 0x40 = pode desfazer (Lixeira); 0x10|0x4|0x400 = sem janelas; 0x4000 = recusa se não couber na Lixeira
        op = OP(None, 3, ctypes.cast(buf, ctypes.c_wchar_p), None, 0x40 | 0x10 | 0x4 | 0x400 | 0x4000, False, None, None)
        return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.abortado

    def abrir(self, caminho: str) -> None:
        os.startfile(caminho)  # noqa: S606

    def foto(self, tela="") -> tuple[bytes, int, int, int, int]:
        from PIL import Image
        m = telas.achar(tela)
        try:
            img = Image.fromarray(telas.foto(m)[:, :, ::-1])
        finally:
            telas.largar()
        b = io.BytesIO()
        img.save(b, "JPEG", quality=88)
        return b.getvalue(), m["w"], m["h"], m["x"], m["y"]


_sis = Sistema()


# ---------------- mouse e teclado ----------------
_VK = {"ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B, "windows": 0x5B, "enter": 0x0D,
       "esc": 0x1B, "escape": 0x1B, "tab": 0x09, "espaco": 0x20, "space": 0x20, "backspace": 0x08, "delete": 0x2E,
       "del": 0x2E, "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "cima": 0x26, "up": 0x26,
       "baixo": 0x28, "down": 0x28, "esquerda": 0x25, "left": 0x25, "direita": 0x27, "right": 0x27, "insert": 0x2D,
       "printscreen": 0x2C, "+": 0xBB, "-": 0xBD, ",": 0xBC, ".": 0xBE, **{f"f{i}": 0x6F + i for i in range(1, 13)}}
_ESTENDIDA = {0x2E, 0x24, 0x23, 0x21, 0x22, 0x26, 0x28, 0x25, 0x27, 0x2D, 0x5B}
_PROIBIDOS = {frozenset(("ctrl", "alt", "delete")), frozenset(("shift", "delete"))}


def _sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t).lower()) if unicodedata.category(c) != "Mn")


def eventos_atalho(teclas: str) -> list[tuple[int, int, int]]:
    ns = [_sem_acento(p.strip()) for p in str(teclas).replace(" ", "+").split("+") if p.strip()]
    if not ns:
        raise ValueError("faltou o atalho")
    if frozenset("delete" if n == "del" else n for n in ns) in _PROIBIDOS:
        raise ValueError("esse atalho eu não aperto")   # shift+delete apaga sem passar pela Lixeira
    vks = []
    for n in ns:
        if n in _VK:
            vks.append(_VK[n])
        elif len(n) == 1 and n.isalnum():
            vks.append(ord(n.upper()))
        else:
            raise ValueError(f"não conheço a tecla {n}")
    e = lambda v: 1 if v in _ESTENDIDA else 0  # noqa: E731
    return [(v, 0, e(v)) for v in vks] + [(v, 0, 2 | e(v)) for v in reversed(vks)]


def _ponto(x, y) -> tuple[int, int]:
    l, t, w, h = _sis.tela()
    x, y = int(float(x)), int(float(y))
    if not (l <= x < l + w and t <= y < t + h):
        raise ValueError(f"o ponto {x},{y} fica fora da tela")
    return x, y


def clicar(x=None, y=None, botao: str = "esq", vezes: int = 1) -> None:
    if x is not None and y is not None:
        _sis.mouse(*_ponto(x, y))
        time.sleep(0.05)
    for _ in range(vezes):
        _sis.botao(botao, True)
        _sis.botao(botao, False)
        time.sleep(0.04)


def arrastar(x1, y1, x2, y2) -> None:
    (x1, y1), (x2, y2) = _ponto(x1, y1), _ponto(x2, y2)
    _sis.mouse(x1, y1)
    _sis.botao("esq", True)
    try:
        for i in range(1, 16):
            _sis.mouse(x1 + (x2 - x1) * i // 15, y1 + (y2 - y1) * i // 15)
            time.sleep(0.015)
    finally:
        _sis.botao("esq", False)


def rolar(passos: int) -> None:
    """Positivo = para baixo."""
    _sis.roda(-max(-30, min(30, int(passos))))


def digitar(texto: str) -> None:
    _sis.teclas(eventos_unicode(str(texto)))


def atalho(teclas: str) -> None:
    _sis.teclas(eventos_atalho(teclas))


# ---------------- janelas ----------------
def achar_janela(nome: str) -> dict:
    alvo = _sem_acento(nome).strip()
    js = _sis.janelas()
    if not alvo:
        j = next((j for j in js if j["frente"]), None)
    else:
        j = next((j for j in js if alvo in _sem_acento(j["titulo"])), None)
    if not j:
        raise ValueError(f"não achei a janela “{nome}”")
    return j


# ---------------- arquivos ----------------
_PULAR = {"node_modules", ".git", "__pycache__", ".venv", "venv", "appdata", "$recycle.bin", ".gradle", ".cache"}


def _pastas_dono() -> list[Path]:
    casa = Path.home()
    return [p for p in (casa / n for n in ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music")) if p.is_dir()]


def _livre(caminho: str) -> Path:
    """Só mexe no que é do dono: nunca nos dados do Jarvis, em chaves nem no Windows."""
    p = Path(os.path.expandvars(os.path.expanduser(str(caminho).strip().strip('"'))))
    if not p.is_absolute():
        p = Path.home() / "Desktop" / p
    p = p.resolve()
    baixo = str(p).lower()
    proibido = [str(PASTA_DADOS.resolve()).lower(), os.environ.get("SystemRoot", "c:\\windows").lower(),
                "\\.ssh", "\\.claude", "\\appdata\\", "\\program files", "api_keys.json", "\\.env", "assinatura",
                "nucleo.token", "chaves.json"]
    if any(x in baixo for x in proibido) or p.parent == p:
        raise PermissionError("nesse lugar eu não mexo")
    return p


def achar_arquivos(nome: str, pastas: list[Path] | None = None, limite: int = 15, segundos: float = 6) -> list[str]:
    alvo = [w for w in _sem_acento(nome).split() if w]
    if not alvo:
        return []
    fim, out = time.time() + segundos, []
    for base in pastas or _pastas_dono():
        for raiz, dirs, arqs in os.walk(base):
            if time.time() > fim:
                break
            dirs[:] = [d for d in dirs if d.lower() not in _PULAR]
            for n in arqs + dirs:
                if all(w in _sem_acento(n) for w in alvo):
                    p = os.path.join(raiz, n)
                    try:
                        out.append((os.path.getmtime(p), p))
                    except OSError:
                        pass
    return [p for _, p in sorted(out, reverse=True)[:limite]]


def _um(caminho: str) -> Path:
    """Caminho completo ou nome solto (procura nas pastas do dono)."""
    try:
        p = _livre(caminho)
        if p.exists():
            return p
    except PermissionError:
        raise
    if not os.path.isabs(str(caminho)):
        achados = achar_arquivos(str(caminho))
        if len(achados) == 1:
            return _livre(achados[0])
        if achados:
            raise ValueError("achei mais de um: " + "; ".join(achados[:5]) + ". Qual?")
    raise FileNotFoundError(f"não achei {caminho}")


def mover_arquivo(de: str, para: str, copiar: bool = False) -> str:
    o, d = _um(de), _livre(para)
    if d.is_dir() or not d.suffix and not d.exists() and o.is_file():
        d.mkdir(parents=True, exist_ok=True)
        d = d / o.name
    if d.exists():
        raise FileExistsError(f"já existe {d.name} lá; não vou passar por cima")
    d.parent.mkdir(parents=True, exist_ok=True)
    if copiar:
        shutil.copytree(o, d) if o.is_dir() else shutil.copy2(o, d)
    else:
        shutil.move(str(o), str(d))
        import arquivos
        arquivos.anotar(f"a mudança de {o.name}", [(str(o), str(d))])
    return str(d)


def ler_arquivo(caminho: str, maximo: int = 12000) -> str:
    p = _um(caminho)
    if p.is_dir():
        return f"{p}:\n" + "\n".join(sorted(x.name for x in p.iterdir())[:200])
    ext = p.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        r = PdfReader(str(p))
        t = f"[PDF, {len(r.pages)} páginas]\n" + "\n".join((pg.extract_text() or "") for pg in r.pages[:40])
    elif ext in (".docx", ".xlsx", ".pptx", ".odt", ".ods"):
        import arquivos
        t = arquivos.texto_de(p) or "Não consegui ler: pode estar vazio ou com senha."
    elif ext in (".csv", ".tsv"):
        with p.open(encoding="utf-8-sig", errors="replace", newline="") as f:
            t = "\n".join(" | ".join(l) for _, l in zip(range(300), csv.reader(f, delimiter="\t" if ext == ".tsv" else ",")))
    elif ext == ".json":
        t = json.dumps(json.loads(p.read_text(encoding="utf-8-sig")), ensure_ascii=False, indent=1)
    else:
        b = p.open("rb").read(maximo * 4)
        if b"\0" in b[:2000]:
            return f"{p.name} não é um arquivo de texto."
        t = b.decode("utf-8", errors="replace")
    return t[:maximo] + ("\n[…cortado]" if len(t) > maximo else "")


def print_tela(tela=""):
    """Foto de um monitor (vazio = principal; "2", "da direita", "todas"… veja telas.achar)."""
    return _sis.foto(tela) if tela else _sis.foto()


# ---------------- monitores ----------------
def mover_janela(alvo: str, tela: str) -> str:
    """"joga o Chrome para o outro monitor": mesma posição e tamanho, na outra tela, sem sair da borda."""
    j = achar_janela(alvo)
    x, y, w, h = _sis.area_janela(j["id"])
    de = telas.do_ponto(x + w // 2, y + h // 2)
    para = telas.achar(tela or "outro", atual=de)
    if para["id"] == telas.TODAS:
        raise ValueError("escolha um monitor só")
    ox, oy, ow, oh = de.get("util") or (de["x"], de["y"], de["w"], de["h"])
    px, py, pw, ph = para.get("util") or (para["x"], para["y"], para["w"], para["h"])
    w, h = min(w, pw), min(h, ph)
    nx = px + round((x - ox) / max(1, ow) * pw)
    ny = py + round((y - oy) / max(1, oh) * ph)
    _sis.mover_janela(j["id"], (max(px, min(nx, px + pw - w)), max(py, min(ny, py + ph - h)), w, h))
    return f"{j['titulo'][:50]} foi para o monitor {para['nome']}."


# ---------------- entrada única (cérebro e celular) ----------------
def fazer(a: dict) -> str:
    """Executa uma ação e devolve uma frase. Erro sobe: quem chama explica."""
    t = a.get("acao", "")
    alvo = str(a.get("alvo") or "")
    if t in ("clicar", "duplo_clique", "clique_direito"):
        clicar(a.get("x"), a.get("y"), "dir" if t == "clique_direito" else "esq", 2 if t == "duplo_clique" else 1)
        return "Cliquei."
    if t == "mover_mouse":
        _sis.mouse(*_ponto(a["x"], a["y"]))
        return "Pronto."
    if t == "arrastar":
        arrastar(a["x"], a["y"], a["x2"], a["y2"])
        return "Arrastei."
    if t == "rolar":
        rolar(int(a.get("valor") or 5))
        return "Rolei."
    if t == "digitar":
        digitar(a.get("texto") or "")
        return "Digitei."
    if t == "atalho":
        atalho(a.get("teclas") or alvo)
        return "Apertei."
    if t == "janelas":
        return "\n".join(("▶ " if j["frente"] else "") + j["titulo"] for j in _sis.janelas()) or "Nenhuma janela aberta."
    if t in ("focar", "minimizar", "maximizar", "fechar_janela"):
        j = achar_janela(alvo)
        _sis.janela(j["id"], {"fechar_janela": "fechar"}.get(t, t))
        return f"Pronto: {j['titulo'][:60]}."
    if t == "mostrar_area":
        atalho("win+d")
        return "Pronto."
    if t == "volume":
        v = str(a.get("valor", "")).strip().replace("%", "")
        atual, _ = _sis.volume()
        if v.startswith(("+", "-")):
            novo = atual + int(float(v))
        elif v:
            novo = int(float(v))
        else:
            return f"O volume está em {atual}%."
        return f"Volume em {_sis.volume(max(0, min(100, novo)))[0]}%."
    if t == "mudo":
        quer = {"sim": True, "nao": False}.get(str(a.get("valor") or ""))
        return "Mudo." if _sis.volume(mudo=not _sis.volume()[1] if quer is None else quer)[1] else "Som ligado."
    if t == "brilho":
        v = max(5, min(100, int(float(str(a.get("valor") or 70).replace("%", "")))))
        return f"Brilho em {v}%." if _sis.brilho(v) else "Este monitor não deixa mudar o brilho pelo Windows."
    if t == "bloquear":
        _sis.bloquear()
        return "PC bloqueado."
    if t == "achar_arquivo":
        achou = achar_arquivos(alvo)
        if not achou:                       # nenhum nome bate: procuro no que está escrito dentro
            import arquivos
            achou = [f"{x['arquivo']}: …{x['trecho']}…" for x in arquivos.buscar_dentro(alvo)]
        return "\n".join(achou) or f"Não achei nada com “{alvo}”, nem no nome nem escrito dentro."
    if t == "abrir_arquivo":
        p = _um(alvo)
        if p.suffix.lower() in (".exe", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".msi", ".scr", ".reg", ".hta", ".wsf"):
            raise PermissionError("isso é um programa; para abrir programa use abrir pelo nome")
        _sis.abrir(str(p))
        return f"Abri {p.name}."
    if t in ("mover_arquivo", "copiar_arquivo"):
        return ("Copiei" if t == "copiar_arquivo" else "Movi") + " para " + mover_arquivo(alvo, a.get("para") or "", t == "copiar_arquivo")
    if t in ("buscar_dentro", "criar_arquivo", "renomear", "organizar_pasta", "desfazer_arquivos"):
        import arquivos
        if t == "buscar_dentro":
            return "\n".join(f"{x['arquivo']}: …{x['trecho']}…" for x in arquivos.buscar_dentro(alvo or a.get("texto") or "")) or f"Nenhum documento com “{alvo}” escrito dentro."
        if t == "criar_arquivo":
            return arquivos.criar(alvo, str(a.get("texto") or ""))
        if t == "renomear":
            return arquivos.renomear(alvo, a.get("para") or a.get("texto") or "")
        if t == "desfazer_arquivos":
            return arquivos.desfazer()
        if a.get("confirmado") is not True:
            raise PermissionError("arrumar uma pasta inteira precisa do sim do dono")
        return arquivos.organizar(alvo or "Downloads", str(a.get("valor") or "tipo"))
    if t in ("configuracao", "tema", "energia"):
        import ajustes_windows
        q = str(a.get("valor") or alvo)
        return ajustes_windows.abrir(alvo or q) if t == "configuracao" else ajustes_windows.tema(q) if t == "tema" else ajustes_windows.energia(q, a.get("confirmado") is True)
    if t == "nova_pasta":
        p = _livre(alvo)
        p.mkdir(parents=True, exist_ok=True)
        return f"Pasta criada: {p}"
    if t == "ler_arquivo":
        return ler_arquivo(alvo)
    if t == "lixeira":
        if a.get("confirmado") is not True:
            raise PermissionError("mandar para a Lixeira precisa do sim do dono")
        p = _um(alvo)
        if not _sis.lixeira(str(p)):
            raise RuntimeError("não consegui mandar para a Lixeira")
        return f"{p.name} foi para a Lixeira."
    if t == "print":
        jpg, *_ = print_tela(str(a.get("tela") or ""))
        d = Path.home() / "Pictures" / "Jarvis"
        d.mkdir(parents=True, exist_ok=True)
        arq = d / time.strftime("tela-%Y-%m-%d-%H%M%S.jpg")
        arq.write_bytes(jpg)
        return f"Print salvo em {arq}"
    if t == "telas":
        return "Tem " + telas.texto() + "."
    if t == "mover_janela":
        return mover_janela(alvo, str(a.get("tela") or a.get("para") or ""))
    if t in ("programas_abertos", "saude", "encerrar_programa"):
        import vigia
        if t == "programas_abertos":
            return vigia.texto_programas(alvo)
        if t == "saude":
            return vigia.texto_saude()
        if a.get("confirmado") is not True:
            raise PermissionError("encerrar um programa à força precisa do sim do dono")
        return vigia.encerrar(alvo)
    raise ValueError(f"não conheço a ação {t}")

# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Onde o "faz pra mim" trabalha: a TELA do Windows ou o NAVEGADOR do Jarvis. As duas têm os mesmos métodos.

Coordenadas sempre de 0 a 1000 nos dois eixos. Nenhum método devolve senha.
"""
from __future__ import annotations

import ctypes
import re
import threading
import time
from types import SimpleNamespace

import cofre
import maos
import navegador

_PORTAS_JARVIS = re.compile(r":\s*(8790|879[5-9])\b|nucleo\.token|cofre\.json", re.I)


def texto_ok(t: str) -> None:
    if _PORTAS_JARVIS.search(t or ""):
        raise PermissionError("isso mexe no próprio Jarvis; não faço")


_JS_NOME = """([x, y]) => {
  let e = document.elementFromPoint(x, y);
  while (e && e.shadowRoot) { const d = e.shadowRoot.elementFromPoint(x, y); if (!d || d === e) break; e = d; }
  if (!e) return "";
  if (e.tagName === "IFRAME") return "quadro " + (e.title || "") + " " + (e.src || "").slice(0, 120);
  const b = e.closest("button,a,input,select,label,summary,[role=button],[role=link],[role=menuitem],[role=option],[role=tab],[role=switch],[role=checkbox],[onclick]") || e;
  const t = [b.getAttribute("aria-label"), b.innerText, b.title, /^(submit|button|reset)$/.test(b.type || "") ? b.value : "", b.placeholder, b.getAttribute("data-testid"), b.id];
  return t.filter(Boolean).join(" ").replace(/\\s+/g, " ").slice(0, 200);
}"""
_JS_FOCO = """() => {
  let e = document.activeElement;
  while (e && e.shadowRoot && e.shadowRoot.activeElement) e = e.shadowRoot.activeElement;
  if (!e || e === document.body) return {tipo: "", nome: "", busca: false, varias: false, envia: ""};
  const nome = [e.getAttribute("aria-label"), e.placeholder, e.name, e.id, e.title].filter(Boolean).join(" ");
  const f = e.form, s = f && [...f.querySelectorAll("button,input[type=submit]")].filter(b => b.type === "submit").map(b => b.innerText || b.value || b.getAttribute("aria-label") || "").join(" ");
  const busca = e.type === "search" || /searchbox/.test(e.getAttribute("role") || "") || !!e.closest("[role=search]") || /pesquis|busca|search|procur/i.test(nome);
  return {tipo: (e.type || e.tagName || "").toLowerCase(), nome: nome.slice(0, 160), busca, varias: false, envia: (s || "").slice(0, 160)};
}"""


class Web:
    nome = "navegador"

    def __init__(self, nav: navegador.Navegador | None = None):
        self.n = nav or navegador.nav

    def _f(self, fn, espera=60):
        return self.n.fazer(fn, espera)

    @staticmethod
    def _xy(x, y):
        return float(x) / 1000 * navegador.LARGURA, float(y) / 1000 * navegador.ALTURA

    def foto(self) -> bytes:
        return self._f(lambda n: n.pagina().screenshot(type="jpeg", quality=78, timeout=20_000, animations="allow"))

    def onde(self) -> str:
        return self._f(lambda n: f"{n.pagina().title()} — {n.pagina().url}")

    def endereco(self) -> str:
        return self._f(lambda n: n.pagina().url)

    def nome_em(self, x, y) -> str:
        return self._f(lambda n: n.pagina().evaluate(_JS_NOME, list(self._xy(x, y))))

    def foco(self) -> dict:
        return self._f(lambda n: n.pagina().evaluate(_JS_FOCO))

    def clicar(self, x, y, botao="esq", vezes=1) -> None:
        px, py = self._xy(x, y)

        def f(n):
            n.pagina().mouse.click(px, py, button="right" if botao == "dir" else "left", click_count=vezes)
            n.pagina().wait_for_timeout(500)
        self._f(f)

    def digitar(self, texto: str) -> None:
        texto_ok(texto)
        self._f(lambda n: n.pagina().keyboard.insert_text(texto) if "\n" not in texto else n.pagina().keyboard.type(texto))

    def tecla(self, t: str) -> None:
        mapa = {"ctrl": "Control", "shift": "Shift", "alt": "Alt", "enter": "Enter", "esc": "Escape", "tab": "Tab",
                "backspace": "Backspace", "delete": "Delete", "cima": "ArrowUp", "baixo": "ArrowDown",
                "esquerda": "ArrowLeft", "direita": "ArrowRight", "pagedown": "PageDown", "pageup": "PageUp",
                "home": "Home", "end": "End", "espaco": "Space", "up": "ArrowUp", "down": "ArrowDown"}
        c = "+".join(mapa.get(p.strip().lower(), p.strip()) for p in t.split("+") if p.strip())
        self._f(lambda n: (n.pagina().keyboard.press(c), n.pagina().wait_for_timeout(400)))

    def rolar(self, passos: int, x=500, y=500) -> None:
        px, py = self._xy(x, y)
        self._f(lambda n: (n.pagina().mouse.move(px, py), n.pagina().mouse.wheel(0, int(passos) * 120),
                           n.pagina().wait_for_timeout(300)))

    def abrir(self, alvo: str) -> None:
        texto_ok(alvo)
        self._f(lambda n: n.ir(alvo), 70)

    def campo_login(self, l: dict, campo: str):
        """Confere site e tipo do campo NA HORA de digitar. Devolve a função que o cofre chama."""
        def digitar(texto):
            def f(n):
                p = n.pagina()
                if not cofre.mesmo_site(l["site"], p.url):
                    raise PermissionError("site")
                quadro = p
                for fr in p.frames:       # o campo pode estar num quadro; ele também tem de ser do site
                    try:
                        if fr.evaluate("() => { const e = document.activeElement; return !!e && e !== document.body && e.tagName !== 'IFRAME'; }"):
                            quadro = fr
                    except Exception:
                        pass
                if not cofre.mesmo_site(l["site"], quadro.url):
                    raise PermissionError("site")
                tipo = quadro.evaluate("() => { let e = document.activeElement; while (e && e.shadowRoot && e.shadowRoot.activeElement) e = e.shadowRoot.activeElement; return (e && e.type || '').toLowerCase(); }")
                if campo == "senha" and tipo != "password":
                    raise PermissionError("campo")
                p.keyboard.press("Control+A")
                p.keyboard.insert_text(texto)
            self._f(f)
        return digitar

    def conferir_login(self, l: dict, campo: str) -> str:
        """'' se pode preencher; senão o motivo (para a IA corrigir)."""
        url = self.endereco()
        if not cofre.mesmo_site(l["site"], url):
            return f"o endereço aberto não é de {l['site']}"
        if campo == "senha" and self.foco().get("tipo") not in ("password", "iframe"):
            return "o campo de senha não está selecionado; clique nele primeiro"
        return ""

    def senha_visivel(self) -> bool:
        """Alguém trocou o campo de senha para texto depois de preenchido? Aí não se tira foto."""
        return bool(self._f(lambda n: n.pagina().evaluate(
            "() => { const s = window.__jv_senhas || []; return s.some(e => e.isConnected && e.type !== 'password' && e.value); }")))

    def marcar_senhas(self) -> None:
        self._f(lambda n: n.pagina().evaluate(
            "() => { window.__jv_senhas = [...(window.__jv_senhas || []), ...document.querySelectorAll('input[type=password]')]; }"))


class _Mesa:
    """Só existe um mouse: quem usa a tela espera a vez; site e IA não esperam. Vale entre a ilha e o núcleo, que são dois programas:
    a trava é um arquivo, que o Windows solta sozinho se um deles cair."""

    def __init__(self):
        self._l, self._f = threading.Lock(), None

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        import msvcrt

        import onde
        fim = time.monotonic() + (timeout if timeout >= 0 else 0 if not blocking else 1e9)
        if not self._l.acquire(blocking, timeout if blocking else -1):
            return False
        try:
            onde.DADOS.mkdir(parents=True, exist_ok=True)
            f = open(onde.DADOS / "mouse.lock", "a+b")
        except OSError:
            return True                      # sem a pasta dos dados, vale só a trava daqui
        while True:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                self._f = f
                return True
            except OSError:
                if time.monotonic() >= fim:
                    f.close()
                    self._l.release()
                    return False
                time.sleep(.05)

    def release(self) -> None:
        f, self._f = self._f, None
        if f:
            f.close()
        self._l.release()


MESA = _Mesa()


class Celular:
    """O Android dele, com a mesma mão da janela "Tela do celular". Antes de cada toque confiro o que está embaixo do dedo."""
    nome = "celular"
    _vez = threading.Lock()                    # um trabalho por vez no celular
    PROIBIDO = {"com.android.systemui", "app.jarvis.ilha", "app.jarvis.xis"}      # barra de avisos (o "Sim" do Jarvis mora lá) e o próprio Jarvis
    _TECLA = {"enter": "enter", "return": "enter", "voltar": "voltar", "back": "voltar", "esc": "voltar", "inicio": "inicio", "home": "inicio",
              "recentes": "recentes", "apagar": "apagar", "backspace": "apagar"}

    def __init__(self, portao=None):
        self._p, self._minha, self._campo = portao, False, None

    def _portao(self):
        import celular_portao
        p = self._p or celular_portao.ATUAL
        if not p:
            raise RuntimeError("a ligação com o celular não está aberta")
        return p

    def pegar(self, parar=lambda: False) -> None:
        if not self._portao().espelho.controle():
            import espelho
            raise InterruptedError("Não consigo mexer no celular agora. " + espelho.FALTA_TOQUE.replace("Dá para ver, mas falta", "Falta"))
        while not self._minha:
            self._minha = self._vez.acquire(timeout=0.5)
            if not self._minha and parar():
                raise InterruptedError("Parei, como você pediu.")

    def soltar(self) -> None:
        if self._minha:
            self._minha = False
            self._vez.release()

    def _pedir(self, d: dict, espera: float = 20) -> dict:
        r = self._portao().comandar(d, espera)
        if not r.get("feito"):
            raise RuntimeError(r.get("texto") or "o celular não conseguiu")
        return r

    def foto(self) -> bytes:
        import base64

        import cv2
        import numpy as np
        import visao
        jpg = base64.b64decode(self._pedir({"acao": "print", "quieto": True}).get("jpg") or "")
        img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR) if jpg else None
        if img is None:
            raise RuntimeError("a tela do celular não veio")
        e = self._portao().espelho
        if e.controle() == "wifi":            # pela Depuração sem fio o toque é em pixels desta imagem
            e.h, e.w = img.shape[:2]
        return visao.reduzir(jpg)

    def _mapa(self) -> dict:
        import json
        m = json.loads(self._pedir({"acao": "itens"})["texto"])
        if m.get("bloqueado"):
            raise RuntimeError("o celular está bloqueado; peça para o dono desbloquear")
        return m

    def onde(self) -> str:
        m = self._mapa()
        return "app na frente: " + (m.get("app") or "?")

    def endereco(self) -> str:
        return ""

    def _embaixo(self, x, y, m: dict) -> list:
        """O que o dedo pega nesse ponto, do menor para o maior, só na janela de cima."""
        x, y = float(x), float(y)
        ali = [i for i in m.get("itens") or [] if i[2] <= x <= i[4] and i[3] <= y <= i[5]]
        return sorted((i for i in ali if i[6] == ali[0][6]), key=lambda i: (i[4] - i[2]) * (i[5] - i[3])) if ali else []

    def nome_em(self, x, y) -> str:
        m = self._mapa()
        ali = self._embaixo(x, y, m)
        if (ali[0][6] if ali else m.get("app")) in self.PROIBIDO:
            raise PermissionError("isso é do próprio Jarvis ou da barra de avisos do celular; só o dono toca aí")
        import fila
        if float(y) < 260 and fila.aprovacoes_pendentes():       # o pedido pode estar por cima, num aviso que não aparece no mapa
            raise PermissionError("tem um pedido esperando o dono no alto da tela; espere ou toque mais embaixo")
        b = next((i for i in ali if "b" in i[1] or "c" in i[1]), None)
        dentro = [i[0] for i in m["itens"] if b and i[0] and i[6] == b[6] and i[2] >= b[2] and i[3] >= b[3] and i[4] <= b[4] and i[5] <= b[5]]
        return " ".join(dict.fromkeys(dentro or [i[0] for i in ali[:2] if i[0]]))[:200]

    def foco(self) -> dict:
        m = self._mapa()
        if m.get("app") in self.PROIBIDO:
            raise PermissionError("essa tela é do próprio Jarvis; só o dono mexe nela")
        c = next((i for i in m["itens"] if "f" in i[1] and ("c" in i[1] or "s" in i[1])), None)
        nome = c[0] if c else ""
        self._campo = c
        return {"tipo": "password" if c and "s" in c[1] else "textarea" if c else "", "nome": nome[:160], "varias": False, "envia": "", "terminal": False,
                "ilegivel": c is None, "busca": bool(re.search(r"pesquis|busc|search|procur|explorar", nome, re.I))}

    def _dedo(self, d: dict, espera: float = .7) -> None:
        self._portao().espelho.dedo(d)
        time.sleep(espera)

    def clicar(self, x, y, botao="esq", vezes=1) -> None:
        p = {"x": float(x) / 1000, "y": float(y) / 1000}
        for i in range(vezes):
            self._dedo({"a": "segurar" if botao == "dir" else "tocar", **p}, .12 if i + 1 < vezes else .8)

    def digitar(self, texto: str) -> None:
        if self._campo is None:
            raise RuntimeError("nenhum campo está aberto; toque nele antes de digitar")
        self._dedo({"a": "texto", "texto": texto})

    def tecla(self, combo: str) -> None:
        t = self._TECLA.get((combo or "").strip().lower())
        if not t:
            raise ValueError("no celular só tenho enter, voltar, inicio, recentes e apagar")
        self._dedo({"a": "tecla", "tecla": t})

    def rolar(self, passos: int, x=500, y=500) -> None:
        x, meio = float(x) / 1000, min(.4, .08 * max(1, abs(int(passos)))) / 2
        de, para = (.52 + meio, .52 - meio) if int(passos) > 0 else (.52 - meio, .52 + meio)
        self._dedo({"a": "arrastar", "pontos": [[x, de], [x, para]], "ms": 420}, .9)

    def abrir(self, nome: str) -> None:
        texto_ok(nome)
        self._pedir({"acao": "abrir_app", "alvo": nome})
        time.sleep(1.8)

    def conferir_login(self, login: dict, campo: str) -> str:
        return "no celular o cofre não preenche"

    def senha_visivel(self) -> bool:
        return False

    def marcar_senhas(self) -> None:
        pass


_UIA, _UIA_TRAVA, _UIA_VIVO = threading.local(), threading.Lock(), []


def _com(comtypes) -> None:
    try:
        comtypes.CoInitializeEx(0)           # 0 = várias threads
    except OSError:
        pass                                 # esta thread já tinha o COM ligado de outro jeito: serve


class Tela:
    nome = "tela"

    def __init__(self):
        self._minha = False
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        self._area = (0, 0, 1920, 1080)
        self.monitor = ""            # vazio = o monitor onde está a janela da frente
        self._ult = None

    def pegar(self, parar=lambda: False) -> None:
        """Espera a vez de usar o mouse. Quem termina chama soltar()."""
        while not self._minha:
            self._minha = MESA.acquire(timeout=0.5)
            if not self._minha and parar():
                raise InterruptedError("Parei, como você pediu.")

    def soltar(self) -> None:
        if self._minha:
            self._minha = False
            MESA.release()

    def foto(self) -> bytes:
        import visao
        jpg, w, h, l, t = maos.print_tela(self.monitor or "o da frente")
        self._area = (l, t, w, h)
        return visao.reduzir(jpg)

    def _xy(self, x, y):
        l, t, w, h = self._area
        return l + min(w - 1, int(float(x) / 1000 * w)), t + min(h - 1, int(float(y) / 1000 * h))

    @staticmethod
    def _uia():
        """Um leitor de telas do Windows por thread. O do pywinauto é um só para o programa inteiro e derrubava tudo quando a thread que o criou acabava."""
        u = getattr(_UIA, "u", None)
        if u is None:
            import comtypes
            import comtypes.client
            with _UIA_TRAVA:
                if not _UIA_VIVO:            # alguém precisa ficar vivo segurando o COM; senão ele desmonta quando a última thread sai
                    pronto = threading.Event()

                    def segurar():
                        _com(comtypes)
                        pronto.set()
                        threading.Event().wait()
                    _UIA_VIVO.append(threading.Thread(target=segurar, daemon=True, name="com"))
                    _UIA_VIVO[0].start()
                    pronto.wait(5)
                _com(comtypes)
                dll = comtypes.client.GetModule("UIAutomationCore.dll")
                u = _UIA.u = SimpleNamespace(UIA_dll=dll, iuia=comtypes.client.CreateObject(dll.CUIAutomation, interface=dll.IUIAutomation))
        return u

    def onde(self) -> str:
        j = next((j for j in maos._sis.janelas() if j["frente"]), None)
        return "janela na frente: " + (j["titulo"] if j else "nenhuma")

    def nome_em(self, x, y) -> str:
        px, py = self._xy(x, y)
        self._nao_e_jarvis(px, py)
        try:
            from ctypes import wintypes
            u = self._uia()
            e = u.iuia.ElementFromPoint(wintypes.POINT(px, py))
            nomes = [e.CurrentName or "", e.CurrentHelpText or ""]
            anda = u.iuia.ControlViewWalker
            pai = anda.GetParentElement(e)
            if pai and not nomes[0]:
                nomes.append(pai.CurrentName or "")
            return " ".join(n for n in nomes if n)[:200]
        except PermissionError:
            raise
        except Exception:
            return ""

    @staticmethod
    def _dono_da_janela(hwnd) -> str:
        import psutil
        pid = ctypes.c_ulong(0)
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        try:
            p = psutil.Process(pid.value)
            return (p.name() + " " + " ".join(p.cmdline())).lower()
        except Exception:
            return ""

    def _nao_e_jarvis(self, px, py) -> None:
        """A IA não pode apertar o "Sim" do próprio Jarvis nem mexer nas configurações dele."""
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.WindowFromPoint.argtypes = [wintypes.POINT]
        u.WindowFromPoint.restype = wintypes.HWND
        u.GetAncestor.argtypes, u.GetAncestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
        h = u.WindowFromPoint(wintypes.POINT(px, py))
        if h and "jarvis_ilha.py" in self._dono_da_janela(u.GetAncestor(h, 2) or h):
            raise PermissionError("essa janela é do próprio Jarvis; só o dono aperta nela")

    def _frente(self) -> str:
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.GetForegroundWindow.restype = wintypes.HWND
        return self._dono_da_janela(u.GetForegroundWindow())

    def foco(self) -> dict:
        prog = self._frente()
        if "jarvis_ilha.py" in prog:
            raise PermissionError("essa janela é do próprio Jarvis; só o dono mexe nela")
        term = any(x in prog.split(" ")[0] for x in ("powershell", "cmd.exe", "windowsterminal", "conhost", "wt.exe", "pwsh", "bash",
                                                     "mintty", "wsl"))
        d = {"tipo": "", "nome": "", "busca": False, "varias": False, "envia": "", "terminal": term, "ilegivel": False}
        try:
            u = self._uia()
            e = u.iuia.GetFocusedElement()
            nome = e.CurrentName or ""
            d.update(nome=nome[:160], tipo="password" if e.CurrentIsPassword else str(e.CurrentControlType),
                     varias=e.CurrentControlType == 50030,     # Document: editor de texto
                     busca=bool(re.search(r"pesquis|busca|search|procur|endere[cç]o|address", nome, re.I)))
            if nome.strip().lower() in ("abrir:", "open:"):    # Win+R executa o que for escrito
                d["terminal"] = True
        except Exception:
            d["ilegivel"] = True
        return d

    def _espera_dono(self) -> None:
        """Se ele pegou o mouse, espera ele largar. Canto de cima à esquerda = parar."""
        from ctypes import wintypes
        p = wintypes.POINT()
        fim = time.time() + 60
        while time.time() < fim:
            ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
            if p.x <= 2 and p.y <= 2:
                raise InterruptedError("você levou o mouse para o canto: parei")
            if self._ult is None or abs(p.x - self._ult[0]) + abs(p.y - self._ult[1]) < 12:
                return
            self._ult = (p.x, p.y)
            time.sleep(2)

    def clicar(self, x, y, botao="esq", vezes=1) -> None:
        self._espera_dono()
        px, py = self._xy(x, y)
        self._nao_e_jarvis(px, py)
        maos.clicar(px, py, botao, vezes)
        self._ult = (px, py)
        time.sleep(0.6)

    def digitar(self, texto: str) -> None:
        texto_ok(texto)
        self._espera_dono()
        maos.digitar(texto)
        time.sleep(0.2)

    def tecla(self, t: str) -> None:
        self._espera_dono()
        maos.atalho(t)
        time.sleep(0.5)

    def rolar(self, passos: int, x=500, y=500) -> None:
        px, py = self._xy(x, y)
        maos._sis.mouse(px, py)
        self._ult = (px, py)
        maos.rolar(passos)
        time.sleep(0.4)

    def abrir(self, alvo: str) -> None:
        texto_ok(alvo)
        import sistema
        if not sistema.abrir(alvo):
            raise ValueError(f"não achei como abrir {alvo}")
        time.sleep(2.5)

    def endereco(self) -> str:
        """Endereço do navegador que está na frente ('' se não for navegador)."""
        prog = self._frente().split(" ")[0]
        if not any(b in prog for b in ("chrome", "msedge", "firefox", "brave", "opera")):
            return ""
        try:
            from ctypes import wintypes
            u = self._uia()
            h = ctypes.windll.user32.GetForegroundWindow()
            raiz = u.iuia.ElementFromHandle(wintypes.HWND(h))
            cond = u.iuia.CreatePropertyCondition(30003, 50004)      # Edit
            for e in (lambda a: [a.GetElement(i) for i in range(min(a.Length, 30))])(raiz.FindAll(4, cond)):
                if re.search(r"endere[cç]o|address", e.CurrentName or "", re.I):
                    v = e.GetCurrentPattern(10002).QueryInterface(u.UIA_dll.IUIAutomationValuePattern).CurrentValue
                    return v or ""
        except Exception:
            pass
        return ""

    def conferir_login(self, l: dict, campo: str) -> str:
        url = self.endereco()
        if not url:
            return "na tela eu só preencho login em navegador que mostre o endereço; use o navegador do Jarvis"
        if not cofre.mesmo_site(l["site"], url):
            return f"o endereço aberto não é de {l['site']}"
        if campo == "senha" and self.foco().get("tipo") != "password":
            return "o campo de senha não está selecionado; clique nele primeiro"
        return ""

    def campo_login(self, l: dict, campo: str):
        def digitar(texto):
            if self.conferir_login(l, campo):
                raise PermissionError("campo")
            maos.atalho("ctrl+a")
            maos.digitar(texto)
        return digitar

    def senha_visivel(self) -> bool:
        return False

    def marcar_senhas(self) -> None:
        pass

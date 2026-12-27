# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Jarvis Ilha — o Jarvis que mora numa ilha no topo da tela.

Duas janelas sem moldura, transparentes, com as páginas de web/:
  - a ILHA (sempre por cima, centralizada no topo, só a forma dela recebe clique)
  - o APP (sai da ilha quando você clica nela e volta para ela ao fechar)
Mais: fala (Edge TTS tocado aqui), atalho para falar, área de transferência e
um ícone perto do relógio para sair.

Abrir:  pythonw jarvis_ilha.py
"""
from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI / "jarvis")]        # as peças do Jarvis ficam na pasta jarvis/
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--enable-gpu-rasterization --autoplay-policy=no-user-gesture-required")

from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer, QUrl, Signal  # noqa: E402
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap, QRegion  # noqa: E402
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer  # noqa: E402
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings  # noqa: E402
from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon  # noqa: E402

import dados  # noqa: E402
import onde  # noqa: E402
import servidor  # noqa: E402

LOG = dados.PASTA / "jarvis-ilha.log"


def log(msg: str) -> None:
    try:
        dados.PASTA.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except Exception:
        pass


class Pagina(QWebEnginePage):
    def javaScriptConsoleMessage(self, nivel, msg, linha, fonte):
        log(f"JS {Path(fonte).name}:{linha} {msg}")


def _web(url: str) -> QWebEngineView:
    v = QWebEngineView()
    v.setPage(Pagina(v))
    v.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    v.page().setBackgroundColor(QColor(0, 0, 0, 0))
    s = v.settings()
    s.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
    s.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)
    s.setAttribute(QWebEngineSettings.WebAttribute.ShowScrollBars, False)
    v.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
    v.load(QUrl(url))
    return v


def icone_mascote(tam: int = 64, olhos: str = "#5CE1FF") -> QIcon:
    pm = QPixmap(tam, tam)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(tam / 64, tam / 64)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#F2F4F7"))
    p.drawRoundedRect(4, 8, 56, 50, 20, 20)
    p.setBrush(QColor("#14161A"))
    p.drawRoundedRect(11, 17, 42, 31, 13, 13)
    p.setBrush(QColor(olhos))
    p.drawEllipse(QPoint(24, 32), 5, 5)
    p.drawEllipse(QPoint(40, 32), 5, 5)
    p.end()
    return QIcon(pm)


class Ponte(QObject):
    """Recebe pedidos das threads do servidor e executa na thread do Qt."""
    comando = Signal(str, dict)
    fala = Signal(str, str, bool)

    # o servidor chama estes dois (de qualquer thread)
    def falar(self, caminho: str, texto: str, mudar_ilha: bool = True) -> None:
        self.fala.emit(caminho, texto, mudar_ilha)

    def comando_(self, nome: str, d: dict) -> None:
        self.comando.emit(nome, dict(d or {}))


class HostServidor:
    def __init__(self, ponte: Ponte):
        self.p = ponte

    def falar(self, caminho, texto, mudar_ilha=True):
        self.p.falar(caminho, texto, mudar_ilha)

    def comando(self, nome, d):
        self.p.comando_(nome, d)


class Jarvis(QObject):
    ILHA_W, ILHA_H = 780, 150

    def __init__(self, app: QApplication, porta: int):
        super().__init__()
        self.app = app
        self.base = f"http://127.0.0.1:{porta}"
        tela = app.primaryScreen().geometry()
        self.tela = tela

        # ---- ilha ----
        self.ilha = _web(self.base + "/ilha.html")
        self.ilha.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                                 | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint)
        self.ilha.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.ilha.setGeometry(tela.x() + (tela.width() - self.ILHA_W) // 2, tela.y(), self.ILHA_W, self.ILHA_H)
        self.mascara(210, 64)
        if servidor.ilha_ligada():
            self.ilha.show()
        # mantém a ilha por cima de tudo (alguns apps de tela cheia brigam por isso)
        self._topo = QTimer(self, interval=4000, timeout=self._por_cima)
        self._topo.start()

        # ---- app ----
        self.janela = _web(self.base + "/app.html")
        self.janela.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.janela.setWindowTitle("Jarvis")
        self.janela.setWindowIcon(icone_mascote())
        disp = app.primaryScreen().availableGeometry()
        # 15/12: um terço menor (era 1300x880), com o layout compacto do app.css
        w = min(1000, int(disp.width() * 0.66))
        h = min(580, int(disp.height() * 0.72))
        self.geo_normal = QRect(disp.x() + (disp.width() - w) // 2, disp.y() + 30, w, h)
        self.janela.setGeometry(self.geo_normal)
        self.aberto = False
        self._vez = 0
        self.guardando = False      # recolhendo para a ilha: um clique agora reabre

        # ---- configurações (janela própria) ----
        self.config = _web(self.base + "/config.html")
        self.config.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.config.setWindowTitle("Configurações do Jarvis")
        self.config.setWindowIcon(icone_mascote())
        cw = min(960, int(disp.width() * 0.64))
        ch = min(570, int(disp.height() * 0.72))
        self.config.setGeometry(disp.x() + (disp.width() - cw) // 2, disp.y() + (disp.height() - ch) // 2, cw, ch)

        # ---- some em tela cheia (jogo, vídeo) ----
        self._cheia = QTimer(self, interval=1500, timeout=self._ver_tela_cheia)
        self._cheia.start()

        # ---- fala ----
        self.player = QMediaPlayer(self)
        self.saida = QAudioOutput(self)
        self.saida.setVolume(1.0)
        self.player.setAudioOutput(self.saida)
        self.player.mediaStatusChanged.connect(self._status_fala)
        self._fala_atual: tuple[str, bool] | None = None

        # ---- ponte com o servidor ----
        self.ponte = Ponte()
        self.ponte.comando.connect(self.executar)
        self.ponte.fala.connect(self.tocar)
        servidor.HOST = HostServidor(self.ponte)

        # ---- boas-vindas: pega sozinho a chave do Gemini que a pessoa copiar (só enquanto esse passo está na tela) ----
        self.vigia_chave = False
        app.clipboard().dataChanged.connect(self._copiou)

        # ---- atalho para falar ----
        self._tecla_antes = self._vivo_antes = False
        self.lousa = None               # nasce no primeiro uso
        self._atalho = QTimer(self, interval=35, timeout=self._ver_atalho)
        self._atalho.start()

        # ---- ícone perto do relógio ----
        self.bandeja = QSystemTrayIcon(icone_mascote(), self)
        menu = QMenu()
        self._ac_ilha = QAction("Mostrar a ilha", menu, checkable=True)
        self._ac_ilha.triggered.connect(lambda on: servidor.ligar_ilha(on))
        self._ac_escuta = QAction("Sempre ouvindo", menu, checkable=True)
        self._ac_escuta.triggered.connect(lambda on: servidor.sempre_ouvindo(on))
        menu.aboutToShow.connect(lambda: (self._ac_ilha.setChecked(servidor.ilha_ligada()), self._ac_escuta.setChecked(servidor._modo_voz() == "chamar")))
        for nome, fn in (("Abrir o Jarvis", lambda: self.abrir("inicio")), ("Falar", self._ouvir),
                         ("Funções", lambda: self.abrir("funcoes")), (None, None), ("ilha", None), (None, None), ("Sair", self.sair)):
            if nome is None:
                menu.addSeparator()
                continue
            if nome == "ilha":
                menu.addAction(self._ac_ilha)
                menu.addAction(self._ac_escuta)
                continue
            a = QAction(nome, menu)
            a.triggered.connect(fn)
            menu.addAction(a)
        self.bandeja.setContextMenu(menu)
        self.bandeja.setToolTip("Jarvis")
        self.bandeja.activated.connect(lambda r: self.alternar() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.bandeja.messageClicked.connect(lambda: self.abrir("conversa"))
        self.bandeja.show()
        self._olhos = ""

        # primeira vez: abre o app saindo da ilha
        QTimer.singleShot(1800, lambda: self.abrir("inicio"))

    # ---------- ilha ----------
    def mascara(self, w: int, h: int) -> None:
        w = max(120, min(self.ILHA_W, int(w)))
        h = max(30, min(self.ILHA_H, int(h)))
        x = (self.ILHA_W - w) // 2
        self.ilha.setMask(QRegion(x, 0, w, h))

    def _por_cima(self):
        try:
            hwnd = int(self.ilha.winId())
            # HWND_TOPMOST, sem mover/redimensionar/ativar
            ctypes.windll.user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
        except Exception:
            pass

    # ---------- app ----------
    def abrir(self, pagina: str = "") -> None:
        pg = (pagina or "").replace("'", "")
        if not self.aberto:
            self.janela.show()
            self.aberto = True
            servidor.publicar("app", {"aberto": True})
        self.guardando = False
        self._vez += 1
        if self.janela.isMinimized():
            self.janela.showNormal()
        self.janela.raise_()
        self.janela.activateWindow()
        self.janela.page().runJavaScript(f"window.abrirJanela && window.abrirJanela('{pg}')")

    def esconder(self) -> None:
        if self.aberto:
            self.janela.hide()
            self.aberto = self.guardando = False
            servidor.publicar("app", {"aberto": False})

    def guardar(self) -> None:
        """Recolhe a janela para dentro da ilha. Se a página não responder, some mesmo assim."""
        if not self.aberto or self.guardando:
            return
        self.guardando = True
        self.janela.page().runJavaScript("window.guardarJanela && window.guardarJanela(true)")
        self._vez += 1
        QTimer.singleShot(1200, lambda v=self._vez: self.esconder() if self.guardando and v == self._vez else None)

    def _na_frente(self) -> bool:
        """A pessoa está vendo a janela? Clicar na ilha tira o foco dela, então perguntar pelo foco não serve:
        olha qual janela aparece em cinco pontos dela."""
        if not self.janela.isVisible() or self.janela.isMinimized():
            return False
        try:
            from ctypes import wintypes
            u = ctypes.windll.user32
            u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [wintypes.POINT], wintypes.HWND
            u.GetAncestor.argtypes, u.GetAncestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
            meu, r = int(self.janela.winId()), wintypes.RECT()
            u.GetWindowRect(wintypes.HWND(meu), ctypes.byref(r))
            w, h = r.right - r.left, r.bottom - r.top
            vistos = sum(u.GetAncestor(u.WindowFromPoint(wintypes.POINT(int(r.left + w * x), int(r.top + h * y))), 2) == meu
                         for x, y in ((.5, .5), (.2, .3), (.8, .3), (.2, .8), (.8, .8)))
            return vistos >= 3
        except Exception:
            return True

    def alternar(self, pagina: str = "") -> None:
        """Um clique na ilha abre; o outro guarda. Coberta por outra janela, ela vem para a frente."""
        if self.aberto and not self.guardando and self._na_frente():
            self.guardar()
        else:
            self.abrir(pagina)

    def executar(self, nome: str, d: dict) -> None:
        if nome == "mascara":
            self.mascara(d.get("w", 210), d.get("h", 64))
        elif nome == "abrir_app":
            self.abrir(d.get("pagina", ""))
        elif nome == "alternar_app":
            self.alternar(d.get("pagina", ""))
        elif nome == "esconder":
            if self.guardando or not self.janela.isVisible() or d.get("ja"):
                self.esconder()
        elif nome == "guardando":       # a página começou a recolher sozinha (botão ou Esc)
            self.guardando = self.aberto
        elif nome == "fechar_app":
            self.guardar()
        elif nome == "arrastar":
            h = self.janela.windowHandle()
            if h:
                h.startSystemMove()
        elif nome == "maximizar":
            if d.get("max"):
                self.geo_normal = self.janela.geometry()
                self.janela.setGeometry(self.janela.screen().availableGeometry())
            else:
                self.janela.setGeometry(self.geo_normal)
        elif nome == "abrir_config":
            self.config.show()
            self.config.showNormal()
            self.config.raise_()
            self.config.activateWindow()
            pg = (d.get("pagina") or "").replace("'", "")
            self.config.page().runJavaScript(f"window.abrirJanela && window.abrirJanela('{pg}')")
        elif nome == "esconder_config":
            self.config.hide()
        elif nome == "minimizar_config":
            self.config.showMinimized()
        elif nome == "arrastar_config":
            h = self.config.windowHandle()
            if h:
                h.startSystemMove()
        elif nome == "sair":
            self.sair()
        elif nome == "parar_som":
            self.player.stop()
        elif nome == "ilha":
            self.ilha.setVisible(bool(d.get("ligada")))
            if d.get("ligada"):
                self._por_cima()
                self._sinal_bandeja("repouso")
        elif nome == "sem_ilha":
            self._sinal_bandeja(d.get("modo", ""), d.get("texto", ""), d.get("sub", ""))
        elif nome == "lousa":           # o cursor e os riscos do modo ao vivo
            if not self.lousa:
                import lousa
                self.lousa = lousa.Lousa(self.app)
            self.lousa.fazer(d)
            self._por_cima()
        elif nome == "vigiar_chave":
            self.vigia_chave = bool(d.get("on"))
            if self.vigia_chave:
                self._copiou()
        elif nome == "copiar":
            self.app.clipboard().setText(d.get("texto", ""))

    def _copiou(self) -> None:
        if self.vigia_chave:
            servidor.chave_copiada(self.app.clipboard().text())

    def _sinal_bandeja(self, modo: str, texto: str = "", sub: str = "") -> None:
        """Sem a ilha, o ícone perto do relógio mostra o que está acontecendo (e o que precisa do dono vira aviso)."""
        cor, nome = {"ouvindo": ("#FF5D62", "Ouvindo"), "pensando": ("#FFB547", "Pensando"), "trabalhando": ("#FFB547", "Trabalhando"),
                     "falando": ("#5BE38A", "Falando")}.get(modo, ("#5CE1FF", ""))
        if cor != self._olhos:
            self._olhos = cor
            self.bandeja.setIcon(icone_mascote(olhos=cor))
        self.bandeja.setToolTip("Jarvis" + (f": {nome}" if nome else ""))
        if modo == "ouvindo":           # sem a ilha na tela, o som diz que o microfone abriu
            threading.Thread(target=self._bip, daemon=True).start()
        elif modo in ("confirmar", "aviso") and not (self.aberto and self.janela.isActiveWindow()):
            self.bandeja.showMessage(texto or "Jarvis", sub or " ", icone_mascote(), 6000)

    @staticmethod
    def _bip():
        try:
            import winsound
            winsound.Beep(880, 70)
        except Exception:
            pass

    def _ver_tela_cheia(self):
        """Esconde a ilha quando o app da frente ocupa a tela inteira (jogo, vídeo) ou quando ele a desligou."""
        try:
            if not servidor.ilha_ligada():
                if self.ilha.isVisible():
                    self.ilha.hide()
                return
            if not dados.ler()["entalho"].get("esconder_tela_cheia", True):
                if not self.ilha.isVisible():
                    self.ilha.show()
                return
            u = ctypes.windll.user32
            hwnd = u.GetForegroundWindow()
            cheia = False
            meus = {int(self.ilha.winId()), int(self.janela.winId()), int(self.config.winId())}
            if hwnd and hwnd not in meus:
                nome = ctypes.create_unicode_buffer(64)
                u.GetClassNameW(hwnd, nome, 64)
                if nome.value not in ("Progman", "WorkerW", "Shell_TrayWnd"):
                    from ctypes import wintypes
                    r = wintypes.RECT()
                    u.GetWindowRect(hwnd, ctypes.byref(r))
                    ratio = self.ilha.devicePixelRatioF()
                    t = self.tela
                    cheia = (r.left <= t.x() * ratio and r.top <= t.y() * ratio
                             and r.right >= (t.x() + t.width()) * ratio and r.bottom >= (t.y() + t.height()) * ratio)
            cheia = cheia and servidor.ILHA.get("modo") not in ("pilotando", "confirmar")      # ao vivo, o botão de parar fica sempre à mão
            if cheia and self.ilha.isVisible():
                self.ilha.hide()
            elif not cheia and not self.ilha.isVisible():
                self.ilha.show()
        except Exception:
            pass

    # ---------- fala ----------
    def tocar(self, caminho: str, texto: str, mudar_ilha: bool) -> None:
        self.player.stop()
        self._fala_atual = (caminho, mudar_ilha)
        self.player.setSource(QUrl.fromLocalFile(caminho))
        self.player.play()

    def _status_fala(self, st):
        if st in (QMediaPlayer.MediaStatus.EndOfMedia, QMediaPlayer.MediaStatus.InvalidMedia):
            atual = self._fala_atual
            self._fala_atual = None
            servidor.FALA_ACABOU.set()
            if atual:
                if atual[1]:
                    servidor.fala_acabou()
                QTimer.singleShot(1500, lambda c=atual[0]: self._apagar_audio(c))

    def _apagar_audio(self, caminho: str, tentativa: int = 0) -> None:
        """O player pode ainda estar segurando o mp3: tenta de novo depois, sem nunca derrubar o app."""
        if self._fala_atual is None:
            self.player.setSource(QUrl())        # solta o arquivo que acabou de tocar
        try:
            if os.path.exists(caminho):
                os.remove(caminho)
        except OSError:
            if tentativa < 5:
                QTimer.singleShot(4000, lambda: self._apagar_audio(caminho, tentativa + 1))

    # ---------- atalho ----------
    TECLAS = {"ctrl+space": (0x11, 0x20), "ctrl+alt+j": (0x11, 0x12, 0x4A), "f9": (0x78,), "pagedown": (0x22,)}

    def _ver_atalho(self):
        combo = self.TECLAS.get(dados.ler()["ajustes"].get("atalho", "ctrl+space"), self.TECLAS["ctrl+space"])
        gks = ctypes.windll.user32.GetAsyncKeyState
        apertado = all(gks(k) & 0x8000 for k in combo)
        if apertado and not self._tecla_antes:
            self._ouvir()
        elif (not apertado and self._tecla_antes and servidor.ILHA.get("modo") == "ouvindo"
              and dados.ler()["ajustes"].get("modo_voz") == "segurar"):
            servidor._parar_ouvir.set()     # soltou a tecla: acabou de falar
        self._tecla_antes = apertado

        parar = all(gks(k) & 0x8000 for k in (0x11, 0x12, 0x50))      # Ctrl+Alt+P: parada geral, vale sempre
        if parar and not getattr(self, "_parar_antes", False):
            threading.Thread(target=servidor.parar_tudo, args=(True,), daemon=True).start()
        self._parar_antes = parar

        vivo = all(gks(k) & 0x8000 for k in (0x11, 0x12, 0x4C))       # Ctrl+Alt+L: entrar e sair do modo ao vivo na tela
        if vivo and not self._vivo_antes:
            threading.Thread(target=servidor.alternar_piloto, daemon=True).start()
        self._vivo_antes = vivo

    def _ouvir(self):
        servidor.apertou()

    def sair(self):
        log("sair pedido")
        self.bandeja.hide()
        self.app.quit()


def uma_vez_so() -> bool:
    """Só um Jarvis Ilha aberto por vez."""
    h = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\JarvisIlha")
    globals()["_mutex"] = h
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


def main():
    if onde.sumiu(dados.PASTA):
        ctypes.windll.user32.MessageBoxW(None, f"Não achei a pasta dos seus dados:\n{dados.PASTA}\n\nLigue o disco em que ela está e abra o Jarvis de novo.",
                                         "Jarvis Ilha", 0x30)
        return
    if not uma_vez_so():
        # já está ligado (talvez sem a ilha na tela): abrir de novo mostra a janela
        import urllib.request
        for p in range(8790, 8793):
            try:
                urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{p}/api/host", method="POST", data=b'{"cmd":"abrir_app"}',
                                                              headers={"Content-Type": "application/json"}), timeout=3).read()
                return
            except OSError:
                continue
        return
    import faulthandler
    import traceback
    dados.PASTA.mkdir(parents=True, exist_ok=True)
    globals()["_falhas"] = open(dados.PASTA / "falhas.log", "a", encoding="utf-8")
    faulthandler.enable(file=globals()["_falhas"], all_threads=True)
    sys.excepthook = lambda t, v, tb: log("ERRO " + "".join(traceback.format_exception(t, v, tb))[-1500:])
    threading.excepthook = lambda a: log(f"ERRO na thread {a.thread.name}: " + "".join(
        traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback))[-1500:])
    log("--- abrindo")
    porta = None
    for p in range(8790, 8800):
        try:
            servidor.iniciar(p)
            porta = p
            break
        except OSError:
            continue
    if porta is None:
        log("sem porta livre")
        return
    app = QApplication(sys.argv)
    app.setApplicationName("Jarvis")
    app.setQuitOnLastWindowClosed(False)
    j = Jarvis(app, porta)  # noqa: F841
    log(f"pronto na porta {porta}")
    codigo = app.exec()
    log(f"saiu (código {codigo})")
    sys.exit(codigo)


if __name__ == "__main__":
    main()

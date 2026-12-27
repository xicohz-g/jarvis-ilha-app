# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""A lousa: o que o Jarvis desenha por cima da tela. O cursor dele, círculos, setas, destaques e bilhetes, e a moldura que avisa que ele está vendo.

Uma janela por monitor, que não recebe clique (só o X de cada bilhete recebe) e não aparece nas fotos da tela. O vazio dela é uma cor-chave
(FUNDO) que o Windows trata como buraco: com transparência suave ele não deixa esconder a janela das fotos.
Roda na thread do Qt; o servidor manda por HOST.comando("lousa", {...}):
    {"faz": "ligar"} · {"faz": "desligar"} · {"faz": "cursor", "x", "y", "ms", "texto"} · {"faz": "clique"}
    {"faz": "marca", "tipo": "circulo|seta|destaque|nota", "x", "y", "w", "h", "texto"} · {"faz": "limpar"} · {"faz": "cor", "cor": "#FFB547"}
    {"faz": "estado", "vez_dele": True}
"""
from __future__ import annotations

import ctypes
import math
import time
from ctypes import wintypes

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

COR = "#5CE1FF"
FUNDO = QColor(1, 2, 3)


def _tom(cor: QColor, k: float) -> QColor:
    """A cor mais escura, porque aqui não existe meia transparência."""
    return QColor(int(cor.red() * k), int(cor.green() * k), int(cor.blue() * k))


class _Folha(QWidget):
    def __init__(self, lousa: "Lousa", tela):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
                         | Qt.WindowType.NoDropShadowWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.l, self.tela = lousa, tela
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowTitle("Lousa do Jarvis")
        self.setGeometry(tela.geometry())
        self._passa = None

    def preparar(self) -> None:
        hwnd = wintypes.HWND(int(self.winId()))
        self.passar(True)
        ctypes.windll.user32.SetLayeredWindowAttributes(hwnd, 0x030201, 0, 1)      # a cor-chave vira buraco
        self.some_na_foto = bool(ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, 0x11))     # senão eu veria os meus próprios riscos
        r = wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
        self.px = (r.left, r.top, r.right, r.bottom)                    # pixels de verdade; o Qt pensa em pontos quando o monitor tem zoom

    def passar(self, sim: bool) -> None:
        """O clique atravessa a lousa e cai no programa que está embaixo."""
        if sim == self._passa:
            return
        self._passa = sim
        u, h = ctypes.windll.user32, wintypes.HWND(int(self.winId()))
        u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        e = u.GetWindowLongPtrW(h, -20) | 0x08000000 | 0x80000           # nunca pega o foco · com transparência
        u.SetWindowLongPtrW(h, -20, e | 0x20 if sim else e & ~0x20)

    def tem(self, x, y) -> bool:
        return self.px[0] <= x < self.px[2] and self.px[1] <= y < self.px[3]

    def ponto(self, x, y) -> QPointF:
        z = self.devicePixelRatioF() or 1
        return QPointF((x - self.px[0]) / z, (y - self.px[1]) / z)

    def mousePressEvent(self, ev):
        for m in list(self.l.marcas):
            if m.get("_x") and m.get("_folha") is self and m["_x"].contains(ev.position()):
                self.l.marcas.remove(m)
        self.l.acordar()

    # ---- desenho ----
    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), FUNDO)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cor, agora = QColor(self.l.cor), time.monotonic()
        if self.l.ligada and self.tem(*self.l.alvo[:2]):
            self._moldura(p, cor, agora)
        for m in self.l.marcas:
            if self.tem(m["x"] + m["w"] / 2, m["y"] + m["h"] / 2):
                self._marca(p, m, QColor(m.get("cor") or self.l.cor), agora)
        if self.l.ligada and self.l.apareceu and self.tem(*self.l.pos):
            self._cursor(p, cor, agora)
        p.end()

    def _moldura(self, p, cor, agora):
        respira = .5 + .5 * math.sin(agora * 2.2)
        p.setPen(QPen(_tom(cor, .4 if self.l.vez_dele else .55 + .45 * respira), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5))

    def _marca(self, p, m, cor, agora):
        a, b = self.ponto(m["x"], m["y"]), self.ponto(m["x"] + m["w"], m["y"] + m["h"])
        r = QRectF(a, b)
        t = min(1.0, (agora - m["t"]) / .35)
        t = 1 - (1 - t) ** 3
        tipo, ancora = m["tipo"], QRectF(r)
        if tipo in ("circulo", "destaque"):
            f = r.adjusted(-10, -8, 10, 8) if tipo == "circulo" else r.adjusted(-3, -3, 3, 3)
            path = QPainterPath()
            if tipo == "circulo" and f.width() < f.height() * 8:       # em volta de algo comprido, a elipse vira um risco
                path.arcMoveTo(f, 100)
                path.arcTo(f, 100, -360 * t)
            else:
                path.addRoundedRect(f, 7, 7)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#0B0C0F"), 6, c=Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
            p.setPen(QPen(cor, 3.2, c=Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
            ancora = f
        elif tipo == "seta":
            ponta = QPointF(r.center().x(), r.top() - 4)
            lado = -1 if ponta.x() > self.width() * .6 else 1
            cima = ponta.y() > 130
            de = ponta + QPointF(70 * lado, -78) if cima else QPointF(r.center().x(), r.bottom() + 4) + QPointF(70 * lado, 78)
            ponta = ponta if cima else QPointF(r.center().x(), r.bottom() + 4)
            fim = de + (ponta - de) * t
            for c, g in ((QColor("#0B0C0F"), 8), (cor, 4.5)):
                p.setPen(QPen(c, g, c=Qt.PenCapStyle.RoundCap))
                p.drawLine(de, fim)
                ang = math.atan2(fim.y() - de.y(), fim.x() - de.x())
                for d in (2.55, -2.55):
                    p.drawLine(fim, fim + QPointF(math.cos(ang + d) * 17, math.sin(ang + d) * 17))
            ancora = QRectF(de.x() - 4, de.y() - 4, 8, 8)
        self._bilhete(p, m, cor, ancora, t, acima=tipo == "seta" and cima)

    def _bilhete(self, p, m, cor, perto: QRectF, t: float, acima: bool = False):
        """O texto da marca, num balão escuro com X. Sem texto, só o X."""
        fonte = QFont("Segoe UI", 11)
        txt = str(m.get("texto") or "")
        w, h = 26.0, 26.0
        if txt:
            caixa = QFontMetricsF(fonte).boundingRect(QRectF(0, 0, 300, 400), Qt.TextFlag.TextWordWrap, txt)
            w, h = caixa.width() + 50, max(36.0, caixa.height() + 20)
        if txt or m["tipo"] == "nota":
            x = perto.center().x() - w / 2
            y = perto.top() - h - 2 if acima else perto.bottom() + 12 if perto.bottom() + 12 + h < self.height() - 8 else perto.top() - h - 12
        else:
            x, y = perto.right() - 6, perto.top() - 20
        x, y = max(8.0, min(x, self.width() - w - 8)), max(46.0, min(y, self.height() - h - 8))
        r = QRectF(x, y, w, h)
        if t < .5:
            return
        p.setPen(QPen(cor, 1.6))
        p.setBrush(QColor(12, 13, 16))
        p.drawRoundedRect(r, 12, 12)
        if txt:
            p.setFont(fonte)
            p.setPen(QColor("#F3F4F7"))
            p.drawText(r.adjusted(14, 8, -32, -8), Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignVCenter, txt)
        c = QPointF(r.right() - 15, r.top() + (15 if txt else h / 2)) if txt else r.center()
        p.setPen(QPen(QColor("#A9ACB6"), 1.8, c=Qt.PenCapStyle.RoundCap))
        p.drawLine(c + QPointF(-4, -4), c + QPointF(4, 4))
        p.drawLine(c + QPointF(4, -4), c + QPointF(-4, 4))
        m["_x"], m["_folha"] = QRectF(c.x() - 13, c.y() - 13, 26, 26), self

    def _cursor(self, p, cor, agora):
        o = self.ponto(*self.l.pos) + QPointF(3, 3)      # a ponta fica ao lado: no ponto exato tem de ser buraco, é onde o clique passa
        dt = agora - self.l.clicou
        if dt < .45:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(cor, 3.5 * (1 - dt / .45) + .5))
            p.drawEllipse(o, 8 + dt * 62, 8 + dt * 62)
        seta = QPainterPath(o)
        for x, y in ((0, 23), (6, 17.5), (10.5, 27), (15, 25), (10.7, 15.8), (18.5, 15.3)):
            seta.lineTo(o + QPointF(x, y))
        seta.closeSubpath()
        p.setPen(QPen(QColor("#0B0C0F"), 2.4, j=Qt.PenJoinStyle.RoundJoin))
        p.setBrush(cor)
        p.drawPath(seta)
        txt = "" if self.l.marcas else "Sua vez" if self.l.vez_dele else self.l.texto      # com marca na tela, o balão dela já fala
        if txt:
            f = QFont("Segoe UI Semibold", 9)
            txt = QFontMetricsF(f).elidedText(txt, Qt.TextElideMode.ElideRight, 230)
            w = QFontMetricsF(f).horizontalAdvance(txt) + 18
            x = o.x() + 20 if o.x() + 20 + w < self.width() - 6 else o.x() - w - 6
            r = QRectF(x, min(o.y() + 24, self.height() - 30), w, 22)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(cor)
            p.drawRoundedRect(r, 11, 11)
            p.setFont(f)
            p.setPen(QColor("#0B0C0F"))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, txt)


class Lousa:
    def __init__(self, app):
        self.app, self.folhas = app, []
        self.cor, self.ligada, self.vez_dele, self.apareceu, self.texto = COR, False, False, False, ""
        self.pos = self.alvo = (0.0, 0.0)
        self._de, self._t0, self._ms = self.pos, 0.0, 1
        self.clicou = -9.0
        self.marcas: list[dict] = []
        self._relogio = QTimer(interval=16, timeout=self._passo)
        self._pintou = 0.0

    def _montar(self) -> None:
        ts = self.app.screens()
        if [f.tela for f in self.folhas] != ts or any(f.geometry() != f.tela.geometry() for f in self.folhas):
            for f in self.folhas:
                f.hide()
                f.deleteLater()
            self.folhas = [_Folha(self, t) for t in ts]
        for f in self.folhas:
            if not f.isVisible():
                f.show()
                f.preparar()

    def acordar(self) -> None:
        if self.ligada or self.marcas:
            self._montar()
            self._relogio.start()
        for f in self.folhas:
            f.update()

    def _passo(self) -> None:
        if not self.ligada and not self.marcas:
            self._relogio.stop()
            for f in self.folhas:
                f.hide()
            return
        k = min(1.0, (time.monotonic() - self._t0) / max(.001, self._ms / 1000))
        k = k * k * (3 - 2 * k)
        x, y = (self._de[i] + (self.alvo[i] - self._de[i]) * k for i in (0, 1))
        self.pos = (x, y + math.sin(k * math.pi) * -min(40, math.dist(self._de, self.alvo) * .06))      # uma curvinha, como mão de gente
        agora = time.monotonic()
        anda = k < 1 or agora - self.clicou < .5 or any(agora - m["t"] < .5 for m in self.marcas)
        pinta = anda or agora - self._pintou > .12          # parado, só a moldura respira: não preciso gastar o PC
        if pinta:
            self._pintou = agora
        # o X dos bilhetes é a única coisa clicável
        for f in self.folhas:
            q = f.mapFromGlobal(QPointF(QCursor.pos()))
            f.passar(not any(m.get("_folha") is f and m["_x"].contains(q) for m in self.marcas if m.get("_x")))
            if pinta and (self.marcas or any(f.tem(*p) for p in (self.pos, self.alvo, self._de))):
                f.update()

    def fazer(self, d: dict) -> None:
        f = d.get("faz")
        if f == "ligar":
            self.ligada, self.vez_dele, self.apareceu, self.texto = True, False, False, ""
            self.pos = self.alvo = self._de = (float(d.get("x", 0)), float(d.get("y", 0)))
        elif f == "desligar":
            self.ligada = False
            if not d.get("fica"):
                self.marcas.clear()
        elif f == "cursor":
            self._de = self.pos if self.apareceu else (float(d["x"]) - 60, float(d["y"]) + 90)
            self.apareceu, self.alvo = True, (float(d["x"]), float(d["y"]))
            self._t0, self._ms, self.texto = time.monotonic(), int(d.get("ms", 200)), str(d.get("texto") or "")
        elif f == "clique":
            self.clicou = time.monotonic()
        elif f == "marca":
            self.marcas.append({"cor": "", **d, "w": max(1, d.get("w") or 1), "h": max(1, d.get("h") or 1), "t": time.monotonic()})
            del self.marcas[:-12]
        elif f == "limpar":
            self.marcas.clear()
        elif f == "cor" and QColor(str(d.get("cor"))).isValid():
            self.cor = str(d["cor"])
            for m in self.marcas:
                m["cor"] = ""
        elif f == "estado":
            self.vez_dele = bool(d.get("vez_dele"))
        self.acordar()

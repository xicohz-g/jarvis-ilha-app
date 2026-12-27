# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""A tela do celular ao vivo no PC, com o mouse e o teclado do PC mexendo nele.

A imagem chega por dois caminhos, o melhor que houver na hora:
    app   o Android projeta a tela (ele pede o sim no celular) e manda pela mesma ligação cifrada; funciona de qualquer lugar
    wifi  Depuração sem fio (adb.py): começa sem perguntar, mas é mais lenta e só na mesma rede
O toque também: pela acessibilidade do app ("Mexer na tela") ou pela Depuração sem fio. Sem nenhum dos dois, dá para ver e não para
mexer, e a tela diz o que falta.

    PC -> {t:"espelho", on, largura}      celular -> {t:"espelho", e:"aovivo|pedindo|negou|parou", w, h}
    celular -> quadro: binário [6][n] jpeg      PC -> {t:"espelho", ok:n}
    PC -> {t:"dedo", a:"tocar|segurar|arrastar|tecla|texto", …}   (x e y de 0 a 1)
Quando ninguém está olhando, o celular para de mandar.

A câmera do celular ao vivo (classe Camera) usa o mesmo caminho, só que com {t:"camera", on, frente, luz} e quadros [7][n] jpeg.
"""
from __future__ import annotations

import asyncio
import json
import re
import threading
import time

import adb
import registro

TECLAS_APP = {"voltar", "inicio", "recentes", "notificacoes", "enter", "apagar"}
FALTA_TOQUE = ("Dá para ver, mas falta liberar o toque: ligue “Mexer na tela” no app do celular, ou a Depuração sem fio na página Celular.")


class Espelho:
    T = "espelho"                                # o nome desta imagem na conversa com o app

    def __init__(self, portao):
        self.p = portao
        self.cond = threading.Condition()
        self.n, self.jpg, self.quando = 0, b"", 0.0
        self.w = self.h = 0                      # tamanho de verdade da tela, no jeito em que ela está
        self.estado, self.motivo, self.fonte = "desligado", "", ""
        self.olhando = self.vez = 0
        self.dono = None                         # o Cliente que está mandando
        self.recado: tuple[float, str] = (0.0, "")   # o último toque que não deu certo, contado pelo app
        self._fim = threading.Event()

    # ---------- quem olha ----------
    def quadros(self, espera: float = 20):
        """Para a janela do PC: (tipo, bytes). Liga quando alguém abre e desliga quando o último sai."""
        with self.cond:
            self.olhando += 1
            novo, vez = self.olhando == 1, self.vez
        try:
            if novo:
                self._ligar()
            visto = -1
            while vez == self.vez:
                with self.cond:
                    if self.n == visto or not self.jpg:
                        self.cond.wait(1.0)
                    j = b"" if self.n == visto else self.jpg       # vazio = nada novo: quem escreve descobre se a janela fechou
                    if j:
                        visto = self.n
                yield j                          # fora da trava: quem recebe pode demorar
        finally:
            with self.cond:
                self.olhando -= 1
                acabou = self.olhando == 0
            if acabou:
                self._desligar()

    def parar(self) -> None:
        """Fecharam a janela, ou mandaram parar tudo: a tela dele some daqui na hora."""
        with self.cond:
            self.vez += 1
            self.cond.notify_all()

    def _cliente(self):
        cs = sorted(self.p.clientes, key=lambda c: c.entrou, reverse=True)
        return next((c for c in cs if c.sobre), None)

    def _mandar(self, c, d: dict) -> None:
        if c and self.p.loop:
            asyncio.run_coroutine_threadsafe(c.json(d), self.p.loop)

    def _ligar(self) -> None:
        self._fim = threading.Event()
        self.jpg, self.fonte = b"", ""
        self._pedir()
        threading.Thread(target=self._pelo_wifi, args=(self._fim,), daemon=True, name="espelho-wifi").start()
        registro.anotar("espelho", "tela do celular aberta no PC")

    def _pedir(self) -> None:
        self.dono = c = self._cliente()
        if c:
            self._muda("pedindo", "Aceite no celular para mostrar a tela aqui.")
            self._mandar(c, {"t": "espelho", "on": True, "largura": 720})
        elif not adb.aparelho():
            self._muda("sem", "O celular não está ligado a mim. Abra o app Jarvis nele.")

    def pedir_de_novo(self) -> dict:
        if self.olhando:
            self._pedir()
        return self.situacao()

    def _desligar(self) -> None:
        self._fim.set()
        self._mandar(self.dono, {"t": self.T, "on": False})
        self.dono, self.jpg = None, b""
        self._muda("desligado", "")

    def _muda(self, estado: str, motivo: str = "") -> None:
        with self.cond:
            self.estado, self.motivo = estado, motivo
            self.cond.notify_all()

    # ---------- o que chega do app ----------
    def aviso(self, c, d: dict) -> None:
        if c is not self.dono:
            return
        e = d.get("e")
        if e == "aovivo":
            self.w, self.h = int(d.get("w") or 0), int(d.get("h") or 0)
            self._muda("aovivo")
        elif e in ("negou", "parou"):
            self.fonte = ""
            self._muda("negou", "Você não deixou mostrar a tela." if e == "negou" else "O celular parou de mostrar a tela.")
        elif e == "naodeu":
            self.recado = (time.time(), str(d.get("texto") or "")[:160])

    def quadro(self, c, n: int, jpg: bytes) -> None:
        if c is not self.dono or not self.olhando:
            return self._mandar(c, {"t": self.T, "on": False})
        self._novo(jpg, "app")
        self._mandar(c, {"t": self.T, "ok": n})

    def _novo(self, jpg: bytes, fonte: str) -> None:
        with self.cond:
            self.n, self.jpg, self.fonte, self.quando = self.n + 1, jpg, fonte, time.time()
            self.estado, self.motivo = "aovivo", ""
            self.cond.notify_all()

    def saiu(self, c) -> None:
        """A ligação do celular caiu. Ele volta sozinho; quando voltar, peço de novo."""
        if c is self.dono:
            self.dono, self.fonte = None, ""
            if self.olhando:
                self._muda("sem", "A ligação com o celular caiu. Procurando ele de novo.")

    def entrou(self, c) -> None:
        if self.olhando and self.dono is None:
            self._pedir()

    # ---------- pela Depuração sem fio ----------
    def _pelo_wifi(self, fim: threading.Event) -> None:
        """Enquanto o app não manda, a imagem vem por aqui (se a pessoa ligou). Quando o app manda, isto fica quieto."""
        import cv2
        erros = 0
        while not fim.wait(0.12):
            if self.fonte == "app" and time.time() - self.quando < 30:
                fim.wait(1)
                continue
            a = adb.aparelho()
            if not a:
                fim.wait(2)
                continue
            try:
                img, self.w, self.h = adb.foto(a["serial"])
                e = 720 / min(img.shape[:2])
                if e < 1:
                    img = cv2.resize(img, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
                j = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 72])[1].tobytes()
                if not fim.is_set() and self.fonte != "app":
                    self._novo(j, "wifi")
                erros = 0
            except Exception as e_:  # noqa: BLE001 — caiu do Wi-Fi: tenta mais devagar
                erros += 1
                if erros == 3 and self.fonte != "app":
                    self._muda("sem", str(e_)[:160])
                fim.wait(min(10, erros))

    # ---------- a mão ----------
    def controle(self) -> str:
        """Por onde o toque vai: "app", "wifi" ou "" (não dá)."""
        c = self.dono or self._cliente()
        if c and (c.sobre.get("permissoes") or {}).get("tela"):
            return "app"
        return "wifi" if adb.aparelho() else ""

    def dedo(self, d: dict) -> dict:
        a, via = d.get("a"), self.controle()
        if not via:
            raise PermissionError(FALTA_TOQUE)
        d = self._conferir(d)
        if via == "app":
            self._mandar(self.dono or self._cliente(), {**d, "t": "dedo"})
        else:
            self._pelo_adb(a, d)
        return {"via": via}

    @staticmethod
    def _conferir(d: dict) -> dict:
        def u(v):
            return min(1.0, max(0.0, float(v)))
        a = d.get("a")
        if a in ("tocar", "segurar"):
            return {"a": a, "x": u(d["x"]), "y": u(d["y"])}
        if a == "arrastar":
            ps = [[u(p[0]), u(p[1])] for p in (d.get("pontos") or [])][:60]
            if len(ps) < 2:
                raise ValueError("faltou o caminho")
            return {"a": a, "pontos": ps, "ms": max(60, min(4000, int(d.get("ms") or 300)))}
        if a == "tecla" and d.get("tecla") in (TECLAS_APP | set(adb.TECLAS)):
            return {"a": a, "tecla": d["tecla"]}
        if a == "texto" and str(d.get("texto") or ""):
            return {"a": a, "texto": str(d["texto"])[:4000]}
        raise ValueError("não conheço esse gesto")

    def _tamanho(self, serial: str) -> tuple[int, int]:
        if not self.w or not self.h:
            self.w, self.h = adb.tamanho(serial)
        return self.w, self.h

    def _pelo_adb(self, a: str, d: dict) -> None:
        s = adb.aparelho()["serial"]
        if a == "tecla":
            return adb.tecla(s, d["tecla"])
        if a == "texto":
            t = d["texto"]
            if not adb.simples(t.replace("\n", "")) and self._cliente():
                # letra com acento: o app põe na área de transferência e o ADB cola
                r = self.p.comandar({"acao": "mandar_texto", "texto": t}, 6)
                if r.get("feito"):
                    return adb.tecla(s, "colar")
            return adb.texto(s, t)
        w, h = self._tamanho(s)
        if a in ("tocar", "segurar"):
            return adb.toque(s, round(d["x"] * (w - 1)), round(d["y"] * (h - 1)), 650 if a == "segurar" else 0)
        (x1, y1), (x2, y2) = d["pontos"][0], d["pontos"][-1]
        adb.arrasto(s, round(x1 * (w - 1)), round(y1 * (h - 1)), round(x2 * (w - 1)), round(y2 * (h - 1)), d["ms"])

    def situacao(self) -> dict:
        a = adb.aparelho()
        return {"estado": self.estado, "motivo": self.motivo, "fonte": self.fonte, "controle": self.controle(), "w": self.w, "h": self.h,
                "wifi": {"modelo": a["modelo"]} if a else None, "falta": "" if self.controle() else FALTA_TOQUE,
                "recado": self.recado[1] if time.time() - self.recado[0] < 4 else ""}


class Camera(Espelho):
    """A câmera do celular ao vivo no PC: de trás ou da frente, com a luz. Só pelo app; a Depuração sem fio não alcança a câmera."""
    T = "camera"
    DESDE = (3, 6)

    def __init__(self, portao):
        super().__init__(portao)
        self.frente = self.luz = self.tem_luz = False

    def _ligar(self) -> None:
        self.jpg, self.fonte = b"", ""
        self._pedir()
        registro.anotar("camera_viva", "câmera do celular aberta no PC")

    def _pedir(self) -> None:
        c = self._cliente()
        self.dono = None
        if not c:
            return self._muda("sem", "O celular não está ligado a mim. Abra o app Jarvis nele.")
        if tuple(int(x) for x in re.findall(r"\d+", str(c.sobre.get("versao") or "0"))[:2]) < self.DESDE:
            return self._muda("sem", "O app do celular é de antes da câmera ao vivo. Instale o app novo nele.")
        self.dono = c
        if self.estado != "aovivo":
            self._muda("pedindo", "Abrindo a câmera do celular…")
        self._mandar(c, {"t": "camera", "on": True, "frente": self.frente, "luz": self.luz})

    def mudar(self, d: dict) -> dict:
        """Virar para a frente ou para trás, e a luz. Vale também antes de a janela abrir."""
        if "frente" in d:
            self.frente = d["frente"] is True
        self.luz = d.get("luz") is True and not self.frente
        return self.pedir_de_novo()

    def aovivo(self) -> bool:
        return self.estado == "aovivo" and time.time() - self.quando < 5

    def _desligar(self) -> None:
        self._mandar(self.dono, {"t": "camera", "on": False})
        self.dono, self.jpg, self.luz, self.frente = None, b"", False, False
        self._muda("desligado", "")

    def aviso(self, c, d: dict) -> None:
        if c is not self.dono:
            return
        e = d.get("e")
        if e == "aovivo":
            self.frente, self.luz, self.tem_luz = d.get("frente") is True, d.get("luz") is True, d.get("temluz") is True
        elif e in ("parou", "naodeu"):
            self.fonte = ""
            self._muda("negou", "A câmera foi fechada no celular." if e == "parou" else str(d.get("texto") or "A câmera não abriu.")[:200])

    def situacao(self) -> dict:
        return {"estado": self.estado, "motivo": self.motivo, "frente": self.frente, "luz": self.luz, "tem_luz": self.tem_luz,
                "parada": self.estado == "aovivo" and time.time() - self.quando > 4}


# ---------- as mesmas ordens de sempre, quando só a Depuração sem fio alcança a tela ----------
PELO_WIFI = {"ler_tela", "tocar", "escrever", "rolar", "voltar", "inicio", "recentes", "print", "itens"}
PRIMEIRO_WIFI = {"fechar_app", "pegar_arquivo"}         # pela Depuração sem fio é certeiro e alcança qualquer pasta
SEM_APP = {"abrir_app", "info", "bateria"}               # o app faz melhor; por aqui, só se ele não estiver ligado


def pelo_wifi(d: dict) -> dict | None:
    """Faz uma ordem do celular_mao pelo ADB. None = não é daqui ou não há celular ligado assim."""
    a, acao = adb.aparelho(), d.get("acao")
    if not a or acao not in PELO_WIFI | PRIMEIRO_WIFI | SEM_APP:
        return None
    s, texto = a["serial"], "Pronto."
    if acao == "print":
        import cv2
        return {"feito": True, "texto": "", "jpg": cv2.imencode(".jpg", adb.foto(s)[0], [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()}
    if acao == "itens":
        texto = json.dumps(adb.mapa(s), ensure_ascii=False)
    elif acao in ("abrir_app", "fechar_app"):
        nome = str(d.get("alvo") or "")
        pkg = str(d.get("pacote") or "") or adb.pacote(s, nome)
        (adb.abrir_app if acao == "abrir_app" else adb.fechar_app)(s, pkg)
        texto = f"{'Abri' if acao == 'abrir_app' else 'Fechei'} o {nome} no celular."
    elif acao in ("info", "bateria"):
        texto = adb.info(s)
    elif acao == "pegar_arquivo":
        import celular_mao
        p = adb.pegar(s, str(d.get("tipo") or ""), str(d.get("alvo") or ""), celular_mao.PASTA_CEL)
        texto = f"Trouxe {p.name} para o PC, em Downloads, na pasta Do celular."
    elif acao == "ler_tela":
        texto = adb.ler_tela(s)
    elif acao == "tocar":
        texto = adb.tocar_em(s, str(d.get("alvo") or ""))
    elif acao == "escrever":
        adb.texto(s, str(d.get("texto") or ""))
        texto = "Escrevi no celular."
    elif acao == "rolar":
        w, h = adb.tamanho(s)
        cima = d.get("alvo") == "cima"
        adb.arrasto(s, w // 2, int(h * (.35 if cima else .72)), w // 2, int(h * (.72 if cima else .35)), 260)
        texto = "Rolei para cima." if cima else "Rolei para baixo."
    else:
        adb.tecla(s, acao)
    return {"feito": True, "texto": texto}

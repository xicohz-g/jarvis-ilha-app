# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Portão do celular: a única porta que vai para a internet (pelo túnel). 127.0.0.1:8797.

Um WebSocket (/cel) leva tudo: pedidos, avisos ao vivo e voz nos dois sentidos.
    PC -> {t:"ola", n}                         celular -> {t:"entrar", id, n, prova: HMAC(chave, "cel|n_pc|n_cel")}
    PC -> {t:"dentro", prova: HMAC(chave, "pc|n_cel|n_pc"), …}      (o celular também confere quem é o PC)
    {t:"pedir", i, r:"rota", d:{…}} -> {t:"resp", i, ok, d|erro}
    {t:"ev", e:"tarefa|aprovacao|…", d}        {t:"voz", e:"fase|legenda|resposta|vazio|erro|fim", …}
    PC -> {t:"comando", i, acao, …}            celular -> {t:"feito", i, ok, texto}   foto: binário [4][i, 2 bytes] jpeg, antes do "feito"
    {t:"vivo", fonte:"tela|camera", on, tela}  tela = id do monitor, "todas" ou nada (principal); {t:"vivo", trocar:id} muda sem parar
    {t:"ev", e:"telas", d:{lista, atual}}      ligou, tirou ou mudou um monitor            quadro: binário [5][n] jpeg; o celular confirma {t:"vivo", ok:n} e só então sai o próximo
    {t:"mao", a:"mover|clicar|…", x, y}        o dedo dele é o mouse do PC (x e y de 0 a 1); só com a digital, que vale 30 minutos
    {t:"camera"} e o binário [7][n]  a câmera DELE ao vivo no PC (espelho.py, classe Camera)
    {t:"espelho"} {t:"dedo"} e o binário [6][n]  a tela DELE no PC, com o mouse do PC mexendo (espelho.py)
    binário: [1][s] µ-law 16 kHz (microfone) · [2][s] µ-law 24 kHz (voz do Jarvis) · [3][s] mp3 inteiro
    s = número da fala: o que sobrou de uma fala interrompida é descartado
A chave do aparelho nunca viaja. Arquivos usam bilhete de 10 minutos: /b/<bilhete>, /v/<bilhete>/ (prévia), /subir/<bilhete>.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import io
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import struct
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from aiohttp import WSMsgType, web

import cofre
import espelho
import fila
import gerente
import onde
import registro
import telas
import tunel

ATUAL: "Portao | None" = None        # quem está neste processo (o núcleo roda como __main__, não dá para importar de lá)
BASE = Path(__file__).resolve().parent.parent
PASTA = onde.DADOS
PORTA = 8797
ILHA = "http://127.0.0.1:8790"
RESERVA = "http://127.0.0.1:8798"       # a mesma cabeça dentro do núcleo, para quando a ilha está fechada
LIBERADO_VALE = 1800                     # a digital vale 30 minutos para mexer no PC e ver a webcam
BILHETE_VALE = 600
PAREAR_VALE = 1800          # dá tempo de baixar, instalar e conectar
APKS = ("Jarvis-Ilha.apk", "Jarvis-Ilha-COMPLETO.apk")      # ficam em celular-pronto/
MAX_ARQUIVO = 60 * 1024 * 1024
FOTOS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic")


# ---------------- voz comprimida (µ-law: metade do tamanho, sem atraso) ----------------
def _tabelas():
    u = ~np.arange(256, dtype=np.int32) & 0xFF
    m = ((u & 0x0F) << 3) + 0x84
    v = (m << ((u >> 4) & 7)) - 0x84
    return np.where(u & 0x80, -v, v).astype("<i2")


_ULAW = _tabelas()


def de_ulaw(b: bytes) -> bytes:
    return _ULAW[np.frombuffer(b, dtype=np.uint8)].tobytes()


def para_ulaw(pcm: bytes) -> bytes:
    x = np.frombuffer(pcm[:len(pcm) // 2 * 2], dtype="<i2").astype(np.int32)
    sinal = np.where(x < 0, 0x80, 0)
    x = np.minimum(np.abs(x), 32635) + 0x84
    exp = np.floor(np.log2(x)).astype(np.int32) - 7
    man = (x >> (exp + 3)) & 0x0F
    return (~(sinal | (exp << 4) | man) & 0xFF).astype(np.uint8).tobytes()


# ---------------- aparelhos pareados ----------------
_trava = threading.RLock()


def _arq() -> Path:
    return PASTA / "celular.json"


def ler() -> dict:
    try:
        d = json.loads(_arq().read_text(encoding="utf-8"))
    except FileNotFoundError:
        d = {}
    return {"ligado": False, "aparelhos": [], **d}


def _gravar(d: dict) -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    tmp = _arq().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, _arq())


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def de_b64(t: str) -> bytes:
    return base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))


def _valem(d: dict) -> list[dict]:
    return [a for a in d["aparelhos"] if a.get("visto") or time.time() - a["criado"] < PAREAR_VALE]


def novo_aparelho() -> dict:
    """Começa um pareamento. O código vale meia hora; quem entrar primeiro com ele fica."""
    with _trava:
        d = ler()
        d["aparelhos"] = [a for a in d["aparelhos"] if a.get("visto")]     # o código antigo não usado morre
        a = {"id": secrets.token_hex(6), "chave": b64(secrets.token_bytes(32)), "nome": "", "criado": time.time(), "visto": 0}
        d["aparelhos"].append(a)
        _gravar(d)
    return a


def aparelho(aid: str) -> dict | None:
    with _trava:
        return next((a for a in _valem(ler()) if a["id"] == aid), None)


def tirar_aparelho(aid: str) -> None:
    with _trava:
        d = ler()
        d["aparelhos"] = [a for a in d["aparelhos"] if a["id"] != aid]
        _gravar(d)
    registro.anotar("celular_tirado", aid)


def _visto(aid: str, nome: str) -> None:
    with _trava:
        d = ler()
        for a in d["aparelhos"]:
            if a["id"] == aid:
                novo = not a.get("visto")
                a.update(visto=time.time(), nome=(nome or a["nome"] or "Celular")[:40])
                _gravar(d)
                if novo:
                    registro.anotar("celular_pareado", a["nome"])


def chaves() -> list[bytes]:
    with _trava:
        return [de_b64(a["chave"]) for a in _valem(ler())]


def prova(chave: bytes, quem: str, a: str, b: str) -> str:
    return hmac.new(chave, f"{quem}|{a}|{b}".encode(), hashlib.sha256).hexdigest()


# ---------------- conversa com a ilha (HTTP local) ----------------
_viva: dict = {"t": 0.0, "url": ""}


def ilha_viva() -> bool:
    return _base() == ILHA


def _base() -> str:
    """Quem atende agora: a ilha ou a reserva. Porta fechada no Windows demora 2 s para recusar, por isso a espera curta e a memória."""
    if time.time() - _viva["t"] > 2 or _viva.get("de") != ILHA:
        h, _, p = ILHA[7:].partition(":")
        try:
            socket.create_connection((h, int(p)), 0.3).close()
            u = ILHA
        except OSError:
            u = RESERVA
        _viva.update(t=time.time(), url=u, de=ILHA)
    return _viva["url"]


def _ilha(caminho: str, corpo: bytes | dict | None = None, timeout: float = 8, base: str = ""):
    if isinstance(corpo, dict):
        corpo = json.dumps(corpo).encode()
    with urllib.request.urlopen(urllib.request.Request((base or _base()) + caminho, data=corpo), timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def _ilha_estado() -> dict:
    try:
        return _ilha("/api/estado")
    except Exception:
        return {}


def _abrir_ilha() -> bool:
    if _ilha_estado():
        return True
    import servico
    servico._abrir_ilha()
    fim = time.time() + 20
    while time.time() < fim:
        time.sleep(0.6)
        if _ilha_estado():
            return True
    return False


ABRIR_ILHA = _abrir_ilha       # testes trocam


def pico_do_som(pcm: bytes) -> int:
    import numpy as np
    x = np.frombuffer(pcm[:len(pcm) // 2 * 2], dtype="<i2")
    return int(np.abs(x.astype(np.int32)).max()) if len(x) else 0


class Voz:
    """Uma vez de fala: manda o microfone para a ilha e traz a voz de volta."""

    def __init__(self, cliente: "Cliente", texto: str, quer_voz: bool, num: int = 0):
        self.num = num & 255
        self.c, self.texto, self.quer_voz = cliente, texto, quer_voz
        self.sid, self.acabou, self.base = "", False, ""
        self.bytes_mic, self.pico, self.fim_como, self.t0 = 0, 0, "", time.time()
        self.fila: asyncio.Queue = asyncio.Queue()
        self.tarefa = asyncio.create_task(self._rodar())
        self.leitor: asyncio.Task | None = None

    async def _rodar(self):
        try:
            r = await asyncio.to_thread(self._comecar)
            self.sid = r["sid"]
            self.leitor = asyncio.create_task(asyncio.to_thread(self._ler, asyncio.get_running_loop()))
            while True:
                item = await self.fila.get()
                if item in ("fim", "calar"):
                    await asyncio.to_thread(_ilha, f"/api/cel_voz/{item}?sid={self.sid}", b"", 8, self.base)
                    if item == "calar":
                        return
                    continue
                junto = [item]
                fecho = None
                while not self.fila.empty():        # a rede atrasou: manda tudo de uma vez
                    x = self.fila.get_nowait()
                    if isinstance(x, str):
                        fecho = x
                        break
                    junto.append(x)
                self.bytes_mic += sum(map(len, junto))
                self.pico = max(self.pico, max(pico_do_som(x) for x in junto))
                await asyncio.to_thread(_ilha, f"/api/cel_voz/audio?sid={self.sid}", b"".join(junto), 8, self.base)
                if fecho:
                    self.fila.put_nowait(fecho)
        except asyncio.CancelledError:
            pass
        except Exception as e:  # noqa: BLE001
            await self.ev("erro", "Não consegui falar com o Jarvis no PC. " + str(e)[:80])
            await self.fim()

    def _comecar(self) -> dict:
        corpo = {"texto": self.texto, "voz": self.quer_voz}
        self.base = _base()
        try:
            return _ilha("/api/cel_voz/comecar", corpo, base=self.base)
        except Exception:
            if not ABRIR_ILHA():
                raise RuntimeError("a ilha está fechada")
            self.base = ILHA
            return _ilha("/api/cel_voz/comecar", corpo, base=ILHA)

    def _ler(self, loop):
        def mandar(co):
            asyncio.run_coroutine_threadsafe(co, loop).result(30)
        try:
            with urllib.request.urlopen(f"{self.base}/api/cel_voz/sair?sid={self.sid}", timeout=200) as r:
                while True:
                    cab = r.read(5)
                    if len(cab) < 5:
                        break
                    dados = r.read(struct.unpack(">I", cab[1:])[0])
                    if cab[:1] == b"J":
                        d = json.loads(dados)
                        mandar(self.ev(d.pop("e"), d.pop("texto", ""), **d))
                    elif cab[:1] == b"A":
                        mandar(self.som(2, para_ulaw(dados)))
                    elif cab[:1] == b"M":
                        mandar(self.som(3, dados))
        except Exception as e:  # noqa: BLE001
            try:
                mandar(self.ev("erro", "A conversa caiu: " + str(e)[:80]))
            except Exception:
                pass
        try:
            mandar(self.fim())
        except Exception:
            pass

    async def ev(self, e: str, texto: str = "", **mais):
        if e in ("resposta", "vazio", "erro"):
            self.fim_como = e
        if self.c.voz is self:
            await self.c.voz_ev(e, texto, s=self.num, **mais)

    async def som(self, tipo: int, dados: bytes):
        if self.c.voz is self:
            await self.c.bytes(bytes([tipo, self.num]) + dados)

    async def fim(self):
        if self.acabou:
            return
        self.acabou = True
        # só números, nunca o que foi dito: serve para saber se o microfone chegou
        registro.anotar("voz_celular", self.fim_como or "parou", segundos_mic=round(self.bytes_mic / 32000, 1), pico=self.pico,
                        durou=round(time.time() - self.t0, 1), aparelho=self.c.diag or None, por="texto" if self.texto else "voz")
        if self.c.voz is self:
            await self.ev("fim")
            self.c.voz = None
        self.tarefa.cancel()


class Cliente:
    def __init__(self, ws, ap: dict):
        self.ws, self.ap, self.voz = ws, ap, None
        self.sobre: dict = {}            # bateria, versão e permissões, contadas pelo app
        self.diag: dict = {}             # última notícia do microfone: fonte, quadros, volume
        self.liberado = 0.0
        self.entrou = time.time()
        self.vivo: "Vivo | None" = None
        self.tela = ""                   # o monitor que ele está vendo e onde o dedo dele mexe ("" = principal)

    async def json(self, d: dict):
        try:
            await asyncio.wait_for(self.ws.send_str(json.dumps(d, ensure_ascii=False, default=str)), 25)
        except Exception:
            await self.ws.close()

    async def bytes(self, b: bytes):
        try:
            await asyncio.wait_for(self.ws.send_bytes(b), 25)
        except Exception:
            await self.ws.close()

    async def voz_ev(self, e: str, texto: str = "", **mais):
        await self.json({"t": "voz", "e": e, "texto": texto, **mais})


class Vivo:
    """Tela ou webcam do PC ao vivo. Só manda o próximo quadro quando o anterior chegou: no 4G ruim cai a qualidade, nunca junta atraso."""

    def __init__(self, cliente: Cliente, fonte: str):
        self.c, self.fonte, self.on = cliente, fonte, True
        self.n, self.largura, self.q = 0, 1280, 62
        self.chegou = asyncio.Event()
        self.um = ThreadPoolExecutor(1)          # o capturador e a câmera só funcionam na thread que os abriu
        self._cam = self._antes = None
        self._mon, self._mon_t = None, 0.0
        self.tarefa = asyncio.create_task(self._rodar())

    def _quadro(self) -> bytes | None:
        import cv2
        if self.fonte == "camera":
            if self._cam is None:
                self._cam = cv2.VideoCapture(0, cv2.CAP_DSHOW)
                self._cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if not self._cam.isOpened():
                    raise RuntimeError("Não consegui abrir a webcam. Algum programa pode estar usando.")
            ok, img = self._cam.read()
            if not ok:
                raise RuntimeError("A webcam não mandou imagem.")
        else:
            m = self._monitor()
            img = telas.foto(m)
            mini = img[::24, ::24].copy()
            p = _cursor()
            if self._antes is not None and p == self._antes[1] and mini.shape == self._antes[0].shape and np.array_equal(mini, self._antes[0]):
                return None                      # nada mudou: não gasta internet
            self._antes = (mini, p)
            img = img.copy()
            x, y = p[0] - m["x"], p[1] - m["y"]
            seta = np.array([[x, y], [x, y + 22], [x + 6, y + 17], [x + 16, y + 16]], np.int32)
            cv2.fillPoly(img, [seta], (255, 255, 255), cv2.LINE_AA)
            cv2.polylines(img, [seta], True, (0, 0, 0), 1, cv2.LINE_AA)
        h, w = img.shape[:2]
        if w > self.largura:
            img = cv2.resize(img, (self.largura, h * self.largura // w), interpolation=cv2.INTER_AREA)
        return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, self.q])[1].tobytes()

    def _monitor(self) -> dict:
        """O monitor escolhido, conferido a cada segundo: se tirarem da tomada, passa para o principal em vez de cair."""
        if self._mon is None or time.time() - self._mon_t > 1:
            self._mon, self._mon_t = telas.ou_principal(self.c.tela), time.time()
        return self._mon

    def trocar(self) -> None:
        self._mon = self._antes = None

    @property
    def maximo(self) -> int:
        return 2560 if self.c.tela == telas.TODAS else 1600

    async def _rodar(self):
        loop = asyncio.get_running_loop()
        try:
            while self.on:
                if self.fonte == "camera" and self.c.liberado < time.time():
                    raise PermissionError("Passou o tempo da digital. Abra a webcam de novo.")
                t0 = time.time()
                b = await loop.run_in_executor(self.um, self._quadro)
                if b is None:
                    await asyncio.sleep(0.07)
                    continue
                self.n = (self.n + 1) & 255
                self.chegou.clear()
                await self.c.bytes(bytes([5, self.n]) + b)
                await asyncio.wait_for(self.chegou.wait(), 12)
                foi = time.time() - t0
                if foi > 0.45 and self.largura > 640:
                    self.largura, self.q = max(640, self.largura - 160), max(38, self.q - 6)
                elif foi < 0.16 and self.largura < self.maximo:
                    self.largura, self.q = min(self.maximo, self.largura + 80), min(72, self.q + 2)
                await asyncio.sleep(max(0.0, 0.075 - foi))
        except asyncio.CancelledError:
            pass
        except Exception as e:  # noqa: BLE001
            await self.c.json({"t": "vivo", "fim": "" if isinstance(e, asyncio.TimeoutError) else str(e)[:160] or "A imagem parou."})
        finally:
            self.on = False
            if self.c.vivo is self:
                self.c.vivo = None
            self.um.submit(self._largar)
            self.um.shutdown(wait=False)

    def _largar(self):
        if self._cam is not None:
            self._cam.release()
        telas.largar()

    def parar(self):
        self.on = False
        self.tarefa.cancel()


def _cursor() -> tuple[int, int]:
    import ctypes
    from ctypes import wintypes
    p = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def _monitor(tela: str = "") -> tuple[int, int, int, int]:
    m = telas.ou_principal(tela)
    return m["x"], m["y"], m["w"], m["h"]


MONITOR = _monitor      # testes trocam


def mao(d: dict, tela: str = "") -> None:
    """Um gesto do dedo dele vira mouse ou teclado, no monitor que ele está vendo."""
    import maos
    a = d.get("a")
    if "x" in d and "y" in d:
        l, t, w, h = MONITOR(tela)
        x, y = (min(1.0, max(0.0, float(d[k]))) for k in ("x", "y"))
        maos._sis.mouse(l + round(x * (w - 1)), t + round(y * (h - 1)))
    if a == "clicar":
        for _ in range(2 if d.get("vezes") == 2 else 1):
            maos._sis.botao("dir" if d.get("botao") == "dir" else "esq", True)
            maos._sis.botao("dir" if d.get("botao") == "dir" else "esq", False)
    elif a in ("baixo", "cima"):
        maos._sis.botao("esq", a == "baixo")
    elif a == "rolar":
        maos.rolar(int(d.get("v") or 0))
    elif a == "texto":
        maos.digitar(str(d.get("texto") or "")[:4000])
    elif a == "tecla":
        maos.atalho(str(d.get("tecla") or ""))
    elif a != "mover":
        raise ValueError("não conheço esse gesto")


def _limpo(nome: str) -> str:
    n = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(nome or "arquivo").name).strip(". ")
    return n[-90:] or "arquivo"


class Portao:
    def __init__(self, porta: int = PORTA, app_teste: bool | None = None):
        self.porta = porta
        self.app_teste = bool(os.environ.get("JARVIS_CEL_TESTE")) if app_teste is None else app_teste
        self.clientes: set[Cliente] = set()
        self.bilhetes: dict[str, dict] = {}
        self.erros: dict[str, list[float]] = {}
        self.unicos: dict[str, dict] = {}
        self.loop: asyncio.AbstractEventLoop | None = None
        self.no_ar = threading.Event()
        self.tunel = tunel.Tunel(porta, chaves, lambda: None)
        self._parar = threading.Event()
        self._esperando = 0
        self._sessao = secrets.token_hex(4)
        self._ordens: dict[int, dict] = {}       # comando mandado ao celular esperando o "feito"
        self._num = 0
        self._dedo = ThreadPoolExecutor(1)       # um gesto de cada vez, na ordem em que chegaram
        self.espelho = espelho.Espelho(self)
        self.camera = espelho.Camera(self)
        self._pareando: dict = {}                # a Depuração sem fio sendo ligada agora

    # ---------- ligar ----------
    def iniciar(self) -> "Portao":
        threading.Thread(target=self._rodar, daemon=True, name="portao-celular").start()
        if not self.no_ar.wait(10):
            raise RuntimeError("o portão do celular não ligou")
        gerente.ouvintes.append(self.evento)
        global ATUAL
        ATUAL = self
        threading.Thread(target=self._ouvir_ilha, daemon=True, name="portao-ilha").start()
        threading.Thread(target=telas.vigiar, args=(self._mudou_tela, self._parar), daemon=True, name="portao-telas").start()
        return self

    def desligar(self) -> None:
        global ATUAL
        if ATUAL is self:
            ATUAL = None
        self._parar.set()
        self.tunel.desligar()
        if self.evento in gerente.ouvintes:
            gerente.ouvintes.remove(self.evento)
        if self.loop:
            self.loop.call_soon_threadsafe(self.loop.stop)

    def _rodar(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        app = web.Application(client_max_size=1024 * 1024)
        app.router.add_get("/cel", self._ws)
        app.router.add_get("/b/{b}", self._baixar)
        app.router.add_get("/b/{b}/{nome}", self._baixar)
        app.router.add_get("/v/{b}/{resto:.*}", self._previa)
        app.router.add_post("/subir/{b}", self._subir)
        app.router.add_get("/baixar", self._pagina_app)
        app.router.add_get("/baixar/{apk}", self._apk)
        if self.app_teste:      # só para testar a tela neste PC
            app.router.add_static("/app", BASE / "celular" / "app" / "src" / "main" / "assets")
            app.router.add_static("/app-teste", BASE / "celular" / "teste")
        app.router.add_get("/{resto:.*}", self._resto)

        async def ligar():
            r = web.AppRunner(app, access_log=None)
            await r.setup()
            s = web.TCPSite(r, "127.0.0.1", self.porta)
            await s.start()
            if not self.porta:
                self.porta = r.addresses[0][1]
                self.tunel.porta = self.porta
            self.no_ar.set()
        try:
            self.loop.run_until_complete(ligar())
            self.loop.run_forever()
        except OSError as e:
            registro.anotar("erro", f"portão do celular: {e}")

    # ---------- avisos ----------
    def evento(self, tipo: str, d: dict) -> None:
        if tipo in ("batimento",) or not self.clientes or not self.loop:
            return
        if tipo == "tarefa":
            d = self._curta(d)
        self.loop.call_soon_threadsafe(lambda: [asyncio.ensure_future(c.json({"t": "ev", "e": tipo, "d": d}))
                                                for c in list(self.clientes)])

    def _telas(self, c: Cliente) -> dict:
        ms = telas.listar()
        atual = c.tela if c.tela == telas.TODAS or any(m["id"] == c.tela for m in ms) else ms[0]["id"]
        return {"lista": telas.para_tela(ms), "atual": atual}

    def _mudou_tela(self, ms: list[dict], o_que: str) -> None:
        """Ligaram, tiraram ou trocaram um monitor: quem está vendo recebe a lista nova na hora."""
        for c in list(self.clientes):
            if c.tela and c.tela != telas.TODAS and not any(m["id"] == c.tela for m in ms):
                c.tela = ""
            if c.vivo:
                c.vivo.trocar()
            if self.loop:
                asyncio.run_coroutine_threadsafe(c.json({"t": "ev", "e": "telas", "d": {**self._telas(c), "mudou": o_que}}), self.loop)

    def _ouvir_ilha(self):
        """O que nasce na ilha (envio esperando sim, conversa no PC) também aparece no celular."""
        while not self._parar.is_set():
            if not self.clientes:
                self._parar.wait(1)
                continue
            try:
                base = _base()
                with urllib.request.urlopen(base + "/api/eventos", timeout=60) as r:
                    for l in r:
                        if self._parar.is_set() or not self.clientes or _base() != base:
                            break
                        if not l.startswith(b"data: "):
                            continue
                        ev = json.loads(l[6:])
                        if ev.get("tipo") == "pendentes":
                            self.evento("envios", {"lista": self._envios(ev.get("lista") or [])})
                        elif ev.get("tipo") == "conversa":
                            self.evento("conversa", {})
                        elif ev.get("tipo") in ("funcoes", "lembrete", "clima"):
                            self.evento(ev.pop("tipo"), ev)
                        elif ev.get("tipo") == "dados" and ev.get("parte") in ("tarefas", "lembretes"):
                            self.evento("afazer", {})
            except Exception:
                self._parar.wait(5)

    @staticmethod
    def _envios(lista: list[dict]) -> list[dict]:
        return [{"id": p["id"], "tipo": "envio", "titulo": p["titulo"], "detalhe": p.get("resumo", ""),
                 "sim": p.get("sim", "Mandar"), "nao": p.get("nao", "Cancelar")} for p in lista if p.get("tipo") != "nucleo"]

    # ---------- entrada ----------
    def _ip(self, req) -> str:
        return req.headers.get("CF-Connecting-IP") or req.remote or "?"

    def _travado(self, ip: str) -> bool:
        agora = time.time()
        for k in [k for k, v in self.erros.items() if agora - v[-1] > 600]:
            self.erros.pop(k)
        return len(self.erros.get(ip, [])) >= 6

    async def _ws(self, req):
        ip = self._ip(req)
        origem = req.headers.get("Origin")
        if origem and not self.app_teste:       # página de site não entra; o app não manda Origin
            return web.Response(status=403)
        if self._travado(ip) or self._esperando >= 20:
            return web.Response(status=429)
        ws = web.WebSocketResponse(heartbeat=50, max_msg_size=2 * 1024 * 1024, compress=False)
        await ws.prepare(req)
        n_pc = secrets.token_hex(16)
        self._esperando += 1
        try:
            await ws.send_json({"t": "ola", "n": n_pc})
            m = await ws.receive(timeout=10)
            d = json.loads(m.data) if m.type == WSMsgType.TEXT else {}
            ap = aparelho(str(d.get("id") or ""))
            n_cel = str(d.get("n") or "")
            certo = prova(de_b64(ap["chave"]) if ap else secrets.token_bytes(32), "cel", n_pc, n_cel)
            if not ap or len(n_cel) < 16 or not hmac.compare_digest(certo, str(d.get("prova") or "")):
                self.erros.setdefault(ip, []).append(time.time())
                registro.anotar("celular_recusado", "chave errada")
                await ws.close(code=4001, message=b"chave")
                return ws
        except Exception:
            await ws.close()
            return ws
        finally:
            self._esperando -= 1
        self.erros.pop(ip, None)
        await asyncio.to_thread(_visto, ap["id"], str(d.get("nome") or ""))
        c = Cliente(ws, ap)
        await ws.send_json({"t": "dentro", "prova": prova(de_b64(ap["chave"]), "pc", n_cel, n_pc), "sessao": self._sessao})
        self.clientes.add(c)
        try:
            async for m in ws:
                if m.type == WSMsgType.BINARY:
                    if c.voz and len(m.data) > 2 and m.data[0] == 1 and m.data[1] == c.voz.num:
                        c.voz.fila.put_nowait(de_ulaw(m.data[2:]))
                    elif len(m.data) > 3 and m.data[0] == 4:
                        o = self._ordens.get(int.from_bytes(m.data[1:3], "big"))
                        if o and o["c"] is c:
                            o["jpg"] = bytes(m.data[3:])
                    elif len(m.data) > 3 and m.data[0] == 6:
                        self.espelho.quadro(c, m.data[1], bytes(m.data[2:]))
                    elif len(m.data) > 3 and m.data[0] == 7:
                        self.camera.quadro(c, m.data[1], bytes(m.data[2:]))
                elif m.type == WSMsgType.TEXT:
                    d = json.loads(m.data)
                    if d.get("t") == "voz":
                        await self._voz(c, d)
                    elif d.get("t") == "pedir":
                        asyncio.create_task(self._pedir(c, d))
                    elif d.get("t") == "feito":
                        o = self._ordens.get(d.get("i"))
                        if o and o["c"] is c:
                            o.update(feito=d.get("ok") is True, texto=str(d.get("texto") or "")[:o["max"]])
                            o["fim"].set()
                    elif d.get("t") == "mao":
                        self._mao(c, d)
                    elif d.get("t") == "vivo":
                        await self._vivo(c, d)
                    elif d.get("t") == "sobre":
                        c.sobre = {k: d.get(k) for k in ("bateria", "carregando", "versao", "permissoes")}
                        self.espelho.entrou(c)
                        self.camera.entrou(c)
                    elif d.get("t") == "espelho":
                        self.espelho.aviso(c, d)
                    elif d.get("t") == "camera":
                        self.camera.aviso(c, d)
                    elif d.get("t") == "diag":
                        c.diag = {k: d.get(k) for k in ("fonte", "quadros", "pico", "servico", "tela", "tentativas", "erro")}
                    elif d.get("t") == "recado":
                        asyncio.create_task(self._recado(d))
        except Exception as e:  # noqa: BLE001
            registro.anotar("erro", f"celular: {str(e)[:120]}")
        finally:
            self.clientes.discard(c)
            self.espelho.saiu(c)
            self.camera.saiu(c)
            if c.vivo:
                c.vivo.parar()
            for o in list(self._ordens.values()):
                if o["c"] is c:
                    o["fim"].set()
            if c.voz:
                c.voz.fila.put_nowait("calar")
        return ws

    async def _voz(self, c: Cliente, d: dict):
        a = d.get("a")
        if a == "comecar":
            if c.voz:
                c.voz.fila.put_nowait("calar")
                c.voz = None
            c.voz = Voz(c, str(d.get("texto") or "")[:4000], d.get("voz") is not False, int(d.get("s") or 0))
        elif c.voz and a in ("fim", "calar"):
            c.voz.fila.put_nowait(a)

    # ---------- mandar no celular ----------
    def comandar(self, d: dict, espera: float = 25) -> dict:
        """De qualquer thread: manda a ordem para o celular dele e espera a resposta. {feito, texto, jpg?}"""
        cs = sorted(self.clientes, key=lambda c: (c.voz is not None, c.entrou), reverse=True)
        acao = d.get("acao")
        if acao in espelho.PRIMEIRO_WIFI and espelho.adb.aparelho() or acao not in espelho.PRIMEIRO_WIFI and (
                not cs or acao not in espelho.SEM_APP and not (cs[0].sobre.get("permissoes") or {}).get("tela")):
            if acao == "fechar_app" and cs and cs[0].sobre and "pacote" not in d:       # o app sabe o nome técnico certo
                try:
                    r = self.comandar({"acao": "pacote", "alvo": d.get("alvo")}, 6)
                except RuntimeError:
                    r = {}
                d = {**d, **({"pacote": r["texto"]} if r.get("feito") else {})}
            r = espelho.pelo_wifi(d)          # sem o "Mexer na tela" do app, a Depuração sem fio alcança
            if r:
                registro.anotar("celular_comando", d.get("acao", ""), ok=True, via="wifi")
                return {**r, **({"jpg": base64.b64encode(r["jpg"]).decode()} if r.get("jpg") else {})}
        if not cs or not self.loop:
            raise RuntimeError("O celular não está ligado a mim agora. Abra o app Jarvis nele")
        c = cs[0]
        if not c.sobre:
            raise RuntimeError("O app do celular é antigo. Instale o Jarvis 2.0 nele")
        d = dict(d)
        if acao == "foto" and self.camera.aovivo():       # "olha isso" com a câmera ao vivo: é o que ele está vendo aqui
            d["frente"] = d.get("frente") is True or self.camera.frente
        if d.get("arquivo"):
            arq = Path(d.pop("arquivo"))
            if not arq.is_file():
                raise RuntimeError("Não achei esse arquivo no PC")
            nome = _limpo(arq.name)
            d.update(acao="baixar", nome=nome, caminho=f"/b/{self._bilhete(tipo='arquivo', arq=str(arq), nome=nome)}")
        self._num = self._num % 60000 + 1
        i = self._num
        o = self._ordens[i] = {"c": c, "fim": threading.Event(), "max": 200_000 if acao == "itens" else 6000}
        try:
            asyncio.run_coroutine_threadsafe(c.json({**d, "t": "comando", "i": i}), self.loop)
            if not o["fim"].wait(espera) or "feito" not in o:
                raise RuntimeError("O celular não respondeu a tempo")
            if not o["feito"] and o["texto"].startswith("Não sei fazer isso"):       # 27/12: app velho com Jarvis novo, e o erro não dizia
                o["texto"] = f"O app do celular é antigo ({c.sobre.get('versao') or '?'}) e ainda não faz isso. Instale o app novo nele."
            if acao == "pegar_arquivo" and o["feito"]:       # o app subiu para "recebidos" e disse o nome
                o["texto"] = f"Trouxe {self._guardar(o['texto'])} para o PC, em Downloads, na pasta Do celular."
            registro.anotar("celular_comando", d.get("acao", ""), ok=o["feito"], por=None if o["feito"] else o["texto"][:160])
            return {"feito": o["feito"], "texto": o["texto"], **({"jpg": base64.b64encode(o["jpg"]).decode()} if o.get("jpg") else {})}
        finally:
            self._ordens.pop(i, None)

    # ---------- o celular manda no PC ----------
    @staticmethod
    def _livre(c: Cliente) -> bool:
        return c.liberado > time.time()

    def _mao(self, c: Cliente, d: dict):
        if not self._livre(c):
            asyncio.create_task(c.json({"t": "trancou"}))
            return

        def fazer():
            try:
                mao(d, c.tela)
            except Exception as e:  # noqa: BLE001
                asyncio.run_coroutine_threadsafe(c.json({"t": "aviso", "texto": str(e)[:160]}), self.loop)
        self._dedo.submit(fazer)

    async def _vivo(self, c: Cliente, d: dict):
        if "ok" in d:
            if c.vivo and d["ok"] == c.vivo.n:
                c.vivo.chegou.set()
            return
        if "tela" in d or "trocar" in d:
            try:
                c.tela = (await asyncio.to_thread(telas.achar, str(d.get("trocar") or d.get("tela") or "")))["id"]
            except ValueError:
                c.tela = ""
            await c.json({"t": "ev", "e": "telas", "d": await asyncio.to_thread(self._telas, c)})
            if "trocar" in d:
                if c.vivo:
                    c.vivo.trocar()
                return
        if c.vivo:
            c.vivo.parar()
            c.vivo = None
        if not d.get("on"):
            return
        fonte = "camera" if d.get("fonte") == "camera" else "tela"
        if fonte == "camera" and not self._livre(c):
            return await c.json({"t": "trancou"})
        c.vivo = Vivo(c, fonte)
        if fonte == "camera":
            asyncio.create_task(asyncio.to_thread(self._na_ilha, "Webcam aberta pelo seu celular", c.ap.get("nome") or "", "olho"))

    @staticmethod
    def _na_ilha(titulo: str, sub: str = "", icone: str = "celular") -> None:
        try:
            _ilha("/api/ilha", {"acao": "aviso", "titulo": titulo, "sub": sub, "icone": icone})
        except Exception:  # noqa: BLE001
            pass

    async def _recado(self, d: dict):
        await asyncio.to_thread(self._na_ilha, f"{str(d.get('de') or '')[:60]} no {str(d.get('app') or 'celular')[:30]}", str(d.get("texto") or "")[:160])

    async def _pedir(self, c: Cliente, d: dict):
        r = str(d.get("r") or "")
        try:
            fn = self.ROTAS.get(r)
            if not fn:
                raise ValueError("não conheço esse pedido")
            v = await asyncio.to_thread(fn, self, d.get("d") or {}, c)
            await c.json({"t": "resp", "i": d.get("i"), "ok": True, "d": v})
        except Exception as e:  # noqa: BLE001
            await c.json({"t": "resp", "i": d.get("i"), "ok": False, "erro": str(e)[:300] or type(e).__name__})

    # ---------- arquivos ----------
    def _bilhete(self, **d) -> str:
        agora = time.time()
        for k in [k for k, v in self.bilhetes.items() if v["ate"] < agora]:
            self.bilhetes.pop(k)
        b = secrets.token_urlsafe(24)
        self.bilhetes[b] = {**d, "ate": agora + BILHETE_VALE}
        return b

    def _vale(self, req, tipo: str) -> dict | None:
        b = self.bilhetes.get(req.match_info.get("b") or "")
        return b if b and b["tipo"] == tipo and b["ate"] > time.time() else None

    async def _baixar(self, req):
        b = self._vale(req, "arquivo")
        if not b or not Path(b["arq"]).is_file():
            return web.Response(status=404, text="Esse link venceu. Abra de novo pelo app.")
        nome = _limpo(b["nome"]).encode("ascii", "ignore").decode() or "arquivo"
        return web.FileResponse(b["arq"], headers={"Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "no-store"})

    def _servir(self, b: dict, resto: str):
        raiz = Path(b["dir"]).resolve()
        alvo = (raiz / (resto or "index.html")).resolve()
        if alvo.is_dir():
            alvo = alvo / "index.html"
        if not alvo.is_file() and alvo.with_suffix(".html").is_file():
            alvo = alvo.with_suffix(".html")
        if raiz not in alvo.parents or not alvo.is_file():
            return web.Response(status=404, text="não achei")
        return web.FileResponse(alvo, headers={"Cache-Control": "no-store", "Content-Type": mimetypes.guess_type(alvo.name)[0] or "application/octet-stream"})

    @staticmethod
    def app_pronto(nome: str = APKS[0]) -> Path | None:
        a = BASE / "celular-pronto" / nome
        return a if nome in APKS and a.is_file() else None

    async def _pagina_app(self, req):
        """A página que o QR do PC abre no celular: baixar, instalar e conectar. Não tem segredo nenhum nela."""
        t = (BASE / "web" / "baixar.html").read_text(encoding="utf-8").replace("/*COMPLETO*/", "sim" if self.app_pronto(APKS[1]) else "")
        return web.Response(text=t, content_type="text/html", headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

    async def _apk(self, req):
        a = self.app_pronto(req.match_info["apk"])
        if not a:
            return web.Response(status=404, text="não achei")
        return web.FileResponse(a, headers={"Content-Type": "application/vnd.android.package-archive",
                                            "Content-Disposition": f'attachment; filename="{a.name}"'})

    async def _previa(self, req):
        b = self._vale(req, "previa")
        if not b:
            return web.Response(status=404, text="Essa prévia venceu. Abra de novo pelo app.")
        r = self._servir(b, req.match_info["resto"])
        r.set_cookie("jv", req.match_info["b"], max_age=BILHETE_VALE, httponly=True, samesite="Lax")
        return r

    async def _resto(self, req):
        """Site que chama /assets/… da raiz: o cookie da prévia diz de qual trabalho é."""
        b = self.bilhetes.get(req.cookies.get("jv") or "")
        if b and b["tipo"] == "previa" and b["ate"] > time.time():
            return self._servir(b, req.match_info["resto"])
        return web.Response(status=404)

    async def _subir(self, req):
        bid = req.match_info["b"]
        b = self._vale(req, "subir")
        if not b:
            return web.json_response({"ok": False, "erro": "venceu"}, status=404)
        self.bilhetes.pop(bid, None)
        pasta = PASTA / "recebidos"
        pasta.mkdir(parents=True, exist_ok=True)
        arq = pasta / f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}-{_limpo(b['nome'])}"
        n = 0
        try:
            with open(arq, "wb") as f:
                async for p in req.content.iter_chunked(65536):
                    n += len(p)
                    if n > MAX_ARQUIVO:
                        raise ValueError("arquivo maior que 60 MB")
                    f.write(p)
        except Exception as e:  # noqa: BLE001
            arq.unlink(missing_ok=True)
            return web.json_response({"ok": False, "erro": str(e)[:120]}, status=400)
        registro.anotar("celular_arquivo", arq.name)
        return web.json_response({"ok": True, "arquivo": arq.name})

    # ---------- rotas ----------
    @staticmethod
    def _curta(t: dict) -> dict:
        d = {k: t.get(k) for k in ("id", "titulo", "ideia", "estado", "origem", "progresso", "passo", "perguntas",
                                   "pergunta_claude", "erro", "criada", "atualizada", "quem")}
        d["ideia"] = (d["ideia"] or "")[:300]
        e = t.get("entrega") or {}
        if t.get("estado") == "pronta":
            d["entrega"] = {"resumo": (e.get("resumo") or "")[:600], "links": (e.get("links") or [])[:6],
                            "zip": bool(e.get("zip")), "previa": bool(e.get("previa")), "arquivos": e.get("arquivos") or 0}
        return d

    @staticmethod
    def _aprovacoes() -> list[dict]:
        out = []
        for a in fila.aprovacoes_pendentes():
            if a["tipo"] == "pergunta":
                continue
            t = fila.pegar(a["tarefa"]) or {}
            out.append({**{k: a.get(k) for k in ("id", "tarefa", "tipo", "titulo", "detalhe", "criada")},
                        "titulo_tarefa": t.get("titulo") or ""})
        return out

    def r_inicio(self, d, c):
        est = _ilha_estado()
        return {"tarefas": [self._curta(gerente.resumo(t)) for t in fila.listar(limite=40)],
                "aprovacoes": self._aprovacoes(), "perguntas": self._perguntas(),
                "envios": self._envios((est.get("_") or {}).get("pendentes") or []),
                "conversa": self._conversa(est), "mascote": est.get("mascote") or {}, "ilha": bool(est),
                "perfil": {k: (est.get("perfil") or {}).get(k, "") for k in ("nome", "assistente")},
                "pc": os.environ.get("COMPUTERNAME", "PC"), "funcoes": (est.get("_") or {}).get("funcoes") or [],
                "clima": (est.get("_") or {}).get("clima") or {}, "liberado": max(0, round(c.liberado - time.time())), "uso": (est.get("_") or {}).get("uso") or {}, **self._afazer(est)}

    @staticmethod
    def _afazer(est: dict) -> dict:
        return {"afazer": [{k: t.get(k) for k in ("id", "texto", "feita")} for t in est.get("tarefas") or []][:80],
                "lembretes": [{k: l.get(k) for k in ("id", "texto", "quando")} for l in est.get("lembretes") or [] if not l.get("avisado")][:40]}

    def r_afazer(self, d, c):
        a, o = d.get("acao"), d.get("o")
        if a in ("nova", "alternar", "apagar") and o == "tarefa":
            _ilha("/api/tarefas", {"acao": a, "id": d.get("id"), "texto": str(d.get("texto") or "")[:300]})
        elif a in ("novo", "apagar") and o == "lembrete":
            _ilha("/api/lembretes", {"acao": a, "id": d.get("id"), "texto": str(d.get("texto") or "")[:300], "quando": d.get("quando")})
        return self._afazer(_ilha_estado())

    def r_funcoes(self, d, c):
        r = _ilha("/api/funcoes", d, 70)
        if not r.get("ok"):
            raise ValueError(r.get("erro") or "não deu certo")
        return r

    def r_liberar(self, d, c):
        if d.get("digital") is not True:
            raise PermissionError("Mexer no PC e ver a webcam precisam da sua digital.")
        c.liberado = time.time() + LIBERADO_VALE
        registro.anotar("celular_liberado", c.ap.get("nome") or "")
        threading.Thread(target=self._na_ilha, args=("Seu celular pode mexer no PC", "por 30 minutos"), daemon=True).start()
        return {"vale": LIBERADO_VALE}

    def r_mao(self, d, c):
        if d.get("soltar"):
            c.liberado = 0.0
            return {}
        if not self._livre(c):
            raise PermissionError("Passou o tempo da digital.")
        return {"vale": round(c.liberado - time.time())}

    @staticmethod
    def _perguntas() -> list[dict]:
        out = []
        for a in fila.aprovacoes_pendentes():
            if a["tipo"] == "pergunta":
                out.append({"tarefa": a["tarefa"], "texto": a["titulo"] + ("\n" + a["detalhe"] if a.get("detalhe") else "")})
        return out

    @staticmethod
    def _conversa(est: dict) -> list[dict]:
        return [{"de": m["de"], "texto": m["texto"], "t": m.get("t")} for m in (est.get("conversa") or [])[-40:]]

    def r_tarefa(self, d, c):
        t = fila.pegar(str(d.get("id")))
        if not t:
            raise ValueError("não achei esse trabalho")
        r = self._curta(gerente.resumo(t))
        r.update(ideia=t["ideia"], todos=t["todos"] or [], anexos=[Path(a).name for a in t["anexos"] or []],
                 registro=[{"ts": l.get("ts"), "tipo": l.get("tipo"), "texto": (l.get("texto") or "")[:200]}
                           for l in registro.ultimos(25, tarefa=t["id"])])
        if t["estado"] == "pronta" and t["quem"] != "claude_code":
            r["resultado"] = (t["resultado"] or "")[:20000]
        return r

    def _anexos(self, nomes) -> list[str]:
        out = []
        for n in nomes or []:
            p = PASTA / "recebidos" / Path(str(n)).name
            if not p.is_file():
                raise ValueError("a foto ou arquivo não chegou; mande de novo")
            out.append(str(p))
        return out

    def r_nova(self, d, c):
        un = str(d.get("unico") or "")
        if un and un in self.unicos:         # o celular repetiu porque a rede caiu antes da resposta
            return self.unicos[un]
        anexos = self._anexos(d.get("anexos"))
        texto = str(d.get("texto") or "").strip() or ("Veja o arquivo em anexo e faça o que for preciso." if anexos else "")
        if not texto:
            raise ValueError("faltou dizer o que é para fazer")
        quem = str(d.get("quem") or "auto")
        feito = gerente.na_hora(texto, quem, anexos, "celular")
        t = {"feito": feito} if feito else self._curta(gerente.resumo(gerente.receber(texto[:8000], origem="celular", quem=quem, anexos=anexos)))
        if un:
            self.unicos[un] = t
            while len(self.unicos) > 200:
                self.unicos.pop(next(iter(self.unicos)))
        return t

    @staticmethod
    def _ok(r: dict) -> dict:
        if not r.get("ok"):
            raise ValueError(r.get("erro") or "não deu certo")
        return {}

    def r_aprovar(self, d, c):
        aid, sim = str(d.get("id")), d.get("sim") is True
        a = fila.aprovacao(aid)
        if not a:                            # envio de WhatsApp/e-mail/Lixeira: mora na ilha
            r = _ilha("/api/pendente", {"id": aid, "mandar": sim}, 60)
            return self._ok(r)
        if sim and a["tipo"] in ("senha", "pagar") and d.get("digital") is not True:
            raise PermissionError("Senha e pagamento precisam da sua digital no celular.")
        sempre = sim and d.get("sempre") is True and a["tipo"] == "senha"
        return self._ok(gerente.decidir(aid, sim, "sempre" if sempre else ""))

    def r_arquivo(self, d, c):
        t = fila.pegar(str(d.get("tarefa"))) or {}
        e = t.get("entrega") or {}
        if d.get("o") == "previa":
            if not e.get("previa_dir"):
                raise ValueError("esse trabalho não tem prévia")
            return {"caminho": f"/v/{self._bilhete(tipo='previa', dir=e['previa_dir'])}/"}
        arq = PASTA / "entregas" / f"{t.get('id')}.zip"
        if not e.get("zip") or not arq.is_file():
            raise ValueError("esse trabalho não tem arquivos")
        nome = _limpo((t.get("titulo") or "entrega")[:50]) + ".zip"
        return {"caminho": f"/b/{self._bilhete(tipo='arquivo', arq=str(arq), nome=nome)}", "nome": nome, "tamanho": arq.stat().st_size}

    def r_cofre(self, d, c):
        a, lid = d.get("acao"), str(d.get("id") or "")
        if a == "nivel":
            if d.get("nivel") != "perguntar" and d.get("digital") is not True:
                raise PermissionError("Liberar senha precisa da sua digital.")
            cofre.mudar_nivel(lid, str(d.get("nivel")))
        elif a == "revogar":
            cofre.revogar(lid)
        elif a:
            raise ValueError("isso só dá para fazer no PC")
        return {"logins": cofre.listar(), "usos": cofre.usos(30)}

    def r_notas(self, d, c):
        """Procurar e ler as notas dele. Só leitura."""
        import notas
        if d.get("nome"):
            n = notas.ver(str(d["nome"]))
            return {"nome": n["nome"], "pasta": n["pasta"], "texto": n["texto"][:20000]}
        return {"notas": notas.estado()["notas"], "achados": [{"nome": a["nome"], "rel": a["rel"], "titulo": a["titulo"], "texto": a["linha"]}
                                                              for a in notas.procurar(str(d.get("q") or "")[:200], 9)]}

    def r_ias(self, d, c):
        import ias_web
        return {"ias": [{k: f.get(k) for k in ("id", "nome", "bom_para", "tipo")} for f in ias_web.fichas()]}

    def r_pc(self, d, c):
        import maos
        import psutil
        r = {"nome": os.environ.get("COMPUTERNAME", "PC"), "cpu": round(psutil.cpu_percent(0.2)),
             "memoria": round(psutil.virtual_memory().percent), "disco": round(psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\").percent),
             "ligado_desde": psutil.boot_time(), "telas": self._telas(c)}
        try:
            r["volume"], r["mudo"] = maos._sis.volume()
        except Exception:
            r["volume"], r["mudo"] = None, False
        return r

    def r_pc_acao(self, d, c):
        import maos
        a = d.get("acao")
        if a in ("volume", "mudo", "bloquear"):
            return {"texto": maos.fazer({"acao": a, "valor": d.get("valor")})}
        raise ValueError("isso não dá para fazer pelo celular")

    def r_tela(self, d, c):
        import maos
        import visao
        jpg = visao.reduzir(maos.print_tela(str(d.get("tela") or ""))[0], 1600 if d.get("grande") else 1000, 72)
        return {"jpg": base64.b64encode(jpg).decode()}

    def _guardar(self, nome: str) -> str:
        """Do que chegou para a pasta dele. Nada é trocado por cima."""
        import celular_mao
        arq = Path(self._anexos([nome])[0])
        celular_mao.PASTA_CEL.mkdir(parents=True, exist_ok=True)
        base = d = celular_mao.PASTA_CEL / re.sub(r"^\d{8}-\d{6}-[0-9a-f]{4}-", "", arq.name)
        i = 2
        while d.exists():
            d, i = base.with_stem(f"{base.stem} ({i})"), i + 1
        shutil.move(str(arq), str(d))
        return d.name

    def r_guardar(self, d, c):
        """Mandou do celular só para ficar no PC, sem virar trabalho."""
        return {"nome": self._guardar(str(d.get("arquivo") or ""))}

    def r_memoria(self, d, c):
        """O que o Jarvis sabe dele: ver, procurar e apagar pelo celular."""
        import memoria
        if d.get("apagar"):
            memoria.apagar(str(d["apagar"]))
        q = str(d.get("q") or "").strip()[:200]
        l = memoria.procurar(q, 20, marcar=False) if q else memoria.listar(limite=80)
        n = memoria.contar()
        return {"areas": [{"id": k, "nome": v, "n": n.get(k, 0)} for k, v in memoria.AREAS.items()],
                "itens": [{"id": m["id"], "area": m["area"], "texto": m["texto"][:400]} for m in l]}

    def r_olhar(self, d, c):
        import visao
        arq = Path(self._anexos([d.get("arquivo")])[0])
        if arq.suffix.lower() not in FOTOS:
            raise ValueError("isso não é uma foto")
        import celular_mao
        b = arq.read_bytes()
        celular_mao.PASTA_FOTOS.mkdir(parents=True, exist_ok=True)
        (celular_mao.PASTA_FOTOS / time.strftime("celular-%Y-%m-%d-%H%M%S.jpg")).write_bytes(b)
        return {"texto": visao.olhar(str(d.get("texto") or ""), imagem=b)}

    ROTAS = {
        "inicio": r_inicio, "tarefa": r_tarefa, "nova": r_nova, "aprovar": r_aprovar, "arquivo": r_arquivo,
        "cofre": r_cofre, "notas": r_notas, "memoria": r_memoria, "guardar": r_guardar, "ias": r_ias, "pc": r_pc, "pc_acao": r_pc_acao, "tela": r_tela, "olhar": r_olhar,
        "afazer": r_afazer, "funcoes": r_funcoes, "liberar": r_liberar, "mao": r_mao,
        "vivo": lambda s, d, c: {"livre": s._livre(c)}, "eu": lambda s, d, c: _ilha("/api/eu", timeout=40),
        "conversa": lambda s, d, c: {"conversa": s._conversa(_ilha_estado())},
        "responder": lambda s, d, c: s._ok(gerente.responder(str(d.get("id")), str(d.get("texto") or "")[:4000])),
        "cancelar": lambda s, d, c: s._ok(gerente.cancelar(str(d.get("id")))),
        "retomar": lambda s, d, c: s._ok(gerente.retomar(str(d.get("id")))),
        "parar_tudo": lambda s, d, c: gerente.parar_tudo(),
        "subir": lambda s, d, c: {"caminho": "/subir/" + s._bilhete(tipo="subir", nome=_limpo(str(d.get("nome") or "arquivo")))},
        "sair": lambda s, d, c: tirar_aparelho(c.ap["id"]) or {},
    }

    def parar_tudo(self) -> None:
        """Parada geral: ninguém mais mexe no PC pelo celular nem vê tela ou câmera até pedir de novo."""
        self.espelho.parar()
        self.camera.parar()
        for c in list(self.clientes):
            c.liberado = 0.0
            if c.vivo:
                c.vivo.parar()

    # ---------- tela do PC ----------
    def situacao(self) -> dict:
        d = ler()
        on = {c.ap["id"]: c for c in self.clientes}
        return {"ligado": d["ligado"], "tunel": self.tunel.estado, "erro": self.tunel.erro,
                "aparelhos": [{"id": a["id"], "nome": a["nome"], "visto": a["visto"], "online": a["id"] in on,
                               "sobre": on[a["id"]].sobre if a["id"] in on else {}}
                              for a in d["aparelhos"] if a.get("visto")]}

    def acao(self, c: dict) -> dict:
        a = c.get("acao")
        if a in ("ligar", "desligar"):
            with _trava:
                d = ler()
                d["ligado"] = a == "ligar"
                _gravar(d)
            self.tunel.ligar() if a == "ligar" else self.tunel.desligar()
            if a == "desligar":
                self._derrubar()
        elif a == "parear":
            ap = novo_aparelho()
            if self.tunel.url:
                threading.Thread(target=self.tunel.avisar, daemon=True).start()
            link = f"jarvisilha://parear?i={ap['id']}&k={ap['chave']}" + (f"&u={self.tunel.url[8:]}" if self.tunel.url else "")
            # com a internet ligada, o QR abre no navegador do celular a página que baixa o app e já leva o código (depois do #)
            pagina = f"{self.tunel.url}/baixar#i={ap['id']}&k={ap['chave']}" if self.tunel.url and self.app_pronto() else ""
            return {"ok": True, "link": link, "pagina": pagina, "qr": _qr(pagina or link), "id": ap["id"],
                    "vale": PAREAR_VALE, **self.situacao()}
        elif a in ("dedo", "espelhar", "camera", "sem_fio"):
            return {"ok": True, **getattr(self, "_a_" + a)(c)}
        elif a == "tirar":
            tirar_aparelho(str(c.get("id")))
            self._derrubar(str(c.get("id")))
        return {"ok": True, **self.situacao()}

    # ---------- a tela dele no PC ----------
    def _a_dedo(self, c: dict) -> dict:
        return self.espelho.dedo(c.get("d") or {})

    def _a_espelhar(self, c: dict) -> dict:
        if c.get("fechar"):
            self.espelho.parar()
            return {}
        return self.espelho.pedir_de_novo()

    def _a_camera(self, c: dict) -> dict:
        if c.get("fechar"):
            self.camera.parar()
            return {}
        return self.camera.mudar(c)

    def _a_sem_fio(self, c: dict) -> dict:
        """Ligar a Depuração sem fio (o QR do Android), liberar tudo de uma vez e instalar o app completo sem cabo."""
        import adb
        o, p = c.get("o"), self._pareando
        if o == "qr":
            if p.get("parar"):
                p["parar"].set()
            adb.baixar_exe()
            q, parar = adb.qr(), threading.Event()
            p = self._pareando = {"parar": parar, "estado": "esperando", "erro": ""}

            def esperar():
                try:
                    a = adb.esperar_qr(q, parar)
                    p.update(estado="ligado", modelo=a["modelo"])
                    registro.anotar("celular_sem_fio", a["modelo"])
                except Exception as e:  # noqa: BLE001
                    p.update(estado="erro", erro=str(e)[:200])
            threading.Thread(target=esperar, daemon=True, name="sem-fio").start()
            return {"qr": _qr(q["texto"])}
        if o == "codigo":
            adb.baixar_exe()
            return {"modelo": adb.parear_codigo(str(c.get("codigo") or ""), str(c.get("endereco") or ""))["modelo"]}
        if o == "parar":
            if p.get("parar"):
                p["parar"].set()
            self._pareando = {}
        elif o == "desligar":
            adb.desligar()
            self._pareando = {}
        elif o in ("liberar", "instalar"):
            a = adb.aparelho(novo=True)
            if not a:
                raise RuntimeError("o celular não está ligado pela Depuração sem fio")
            if o == "instalar":
                apk = self.app_pronto(APKS[1])
                if not apk:
                    raise RuntimeError("o app completo não veio junto com este Jarvis")
                adb.instalar(a["serial"], apk)
            feito = adb.preparar(a["serial"])
            registro.anotar("celular_liberado_sem_fio", ", ".join(feito))
            return {"feito": feito}
        return {"par": {k: p.get(k, "") for k in ("estado", "erro")}, **self.espelho.situacao()}

    def _derrubar(self, aid: str = "") -> None:
        if self.loop:
            self.loop.call_soon_threadsafe(lambda: [asyncio.ensure_future(c.ws.close()) for c in list(self.clientes)
                                                    if not aid or c.ap["id"] == aid])


def _qr(texto: str) -> str:
    import qrcode
    import qrcode.image.svg
    b = io.BytesIO()
    qrcode.make(texto, image_factory=qrcode.image.svg.SvgPathImage, border=2).save(b)
    return re.sub(r"<\?xml.*?\?>\s*", "", b.getvalue().decode())

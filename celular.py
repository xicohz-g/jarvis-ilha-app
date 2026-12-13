"""Jarvis no celular, agora também no Jarvis Ilha.

O app do celular (exemplo.com / APK) não muda nada: usa a MESMA
chave do Jarvis X (api_keys.json → celular_chave) e o mesmo túnel + Supabase
(jarvis-x/motor/core/ponte_celular.py). Aqui fica só o /cel/ws, numa porta
própria (8799) — o túnel aponta para ela, então a internet só enxerga o
WebSocket do celular, nunca a API local do Jarvis Ilha.

Protocolo (igual ao do Jarvis X):
  celular → PC: {t:entrar, chave} · {t:texto, texto} · {t:voz, ligada} · bytes μ-law 16 kHz · {t:ping} · {t:parar}
  PC → celular: {t:ola, nome, cor, historico} · {t:log, speaker, text} · {t:estado, estado}
                · {t:voz, hop, n, f} seguido dos bytes μ-law 16 kHz
"""
from __future__ import annotations

import asyncio
import io
import json
import subprocess
import threading
import time
import wave

import numpy as np

import conexoes  # noqa: F401  (põe o motor do Jarvis X no caminho)

PORTA = 8799
_ULAW = None


def ulaw_para_pcm(b: bytes) -> np.ndarray:
    global _ULAW
    if _ULAW is None:
        u = ~np.arange(256) & 0xFF
        exp = (u >> 4) & 7
        mag = ((((u & 0x0F) << 3) + 132) << exp) - 132
        _ULAW = np.where(u & 0x80, -mag, mag).astype("<i2")
    return _ULAW[np.frombuffer(b, np.uint8)]


def pcm24_para_ulaw16(pcm24: np.ndarray) -> bytes:
    x = pcm24.astype(np.float32)
    if x.size > 2:
        x[1:-1] = 0.25 * x[:-2] + 0.5 * x[1:-1] + 0.25 * x[2:]
    n = x.size
    y = np.interp(np.arange(0, n - 1, 1.5), np.arange(n), x).astype(np.int32)
    sinal = (y < 0).astype(np.int32)
    m = np.minimum(np.abs(y), 32635) + 132
    exp = np.floor(np.log2(m)).astype(np.int32) - 7
    mant = (m >> (exp + 3)) & 0x0F
    return (~((sinal << 7) | (exp << 4) | mant) & 0xFF).astype(np.uint8).tobytes()


def mp3_para_pcm24(caminho: str) -> np.ndarray | None:
    import shutil
    ff = shutil.which("ffmpeg")
    if not ff:
        return None
    r = subprocess.run([ff, "-v", "error", "-i", caminho, "-f", "s16le", "-ac", "1", "-ar", "24000", "-"],
                       capture_output=True, creationflags=0x08000000, timeout=30)
    return np.frombuffer(r.stdout, "<i2") if r.returncode == 0 and r.stdout else None


class _Ouvido:
    """Corta a fala que chega do celular (energia, com chão de ruído que se ajusta)."""

    def __init__(self, ao_terminar):
        self.fim = ao_terminar
        self.buf: list[np.ndarray] = []
        self.falando = False
        self.chao = 300.0
        self.ultimo_som = 0.0
        self.inicio = 0.0
        self.pre: list[np.ndarray] = []

    def receber(self, pcm: np.ndarray) -> None:
        agora = time.time()
        for i in range(0, len(pcm), 320):
            q = pcm[i:i + 320]
            if not len(q):
                continue
            rms = float(np.sqrt(np.mean(q.astype(np.float32) ** 2)))
            limiar = max(self.chao * 3.0, 450.0)
            if not self.falando:
                self.chao = self.chao * 0.97 + rms * 0.03 if rms < limiar else self.chao
                self.pre = (self.pre + [q])[-15:]       # 300 ms antes da fala
                if rms > limiar:
                    self.falando, self.inicio, self.ultimo_som = True, agora, agora
                    self.buf = list(self.pre)
                continue
            self.buf.append(q)
            if rms > limiar:
                self.ultimo_som = agora
            if agora - self.ultimo_som > 0.9 or agora - self.inicio > 15:
                audio = np.concatenate(self.buf)
                self.falando, self.buf, self.pre = False, [], []
                if len(audio) > 16000 * 0.45:
                    self.fim(audio)

    def limpar(self):
        self.falando, self.buf, self.pre = False, [], []


class Celular:
    def __init__(self, ao_texto, ao_audio, historico, nome, cor):
        """ao_texto(texto) / ao_audio(wav_bytes): o servidor responde (origem celular).
        historico() → [{speaker, text}], nome() → str, cor() → [r,g,b]."""
        self.ao_texto, self.ao_audio = ao_texto, ao_audio
        self.historico, self.nome, self.cor = historico, nome, cor
        self.clientes: dict = {}
        self.loop: asyncio.AbstractEventLoop | None = None
        self.ponte = None
        self.estado_ponte = "desligada"
        self.url = ""
        self.ocupado = False
        self._srv_ok = threading.Event()
        threading.Thread(target=self._rodar_loop, daemon=True, name="celular-ws").start()

    # ── servidor WebSocket ──
    def _rodar_loop(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._servir())

    async def _servir(self):
        from websockets.asyncio.server import serve
        try:
            async with serve(self._cliente, "127.0.0.1", PORTA, max_size=4_000_000, ping_interval=25):
                self._srv_ok.set()
                await asyncio.Future()
        except OSError:
            self._srv_ok.set()

    async def _cliente(self, ws):
        if not ws.request.path.startswith("/cel/ws"):
            await ws.close(4004)
            return
        from core import ponte_celular
        try:
            primeira = json.loads(await asyncio.wait_for(ws.recv(), 10))
        except Exception:
            await ws.close(4001)
            return
        if primeira.get("t") != "entrar" or not ponte_celular.confere(str(primeira.get("chave", ""))):
            await ws.send(json.dumps({"t": "negado", "motivo": "chave"}))
            await asyncio.sleep(1.5)  # freio contra chute de chave
            await ws.close(4001)
            return
        fila: asyncio.Queue = asyncio.Queue(maxsize=600)
        c = {"fila": fila, "voz": False, "ouvido": _Ouvido(lambda a: self._fala_chegou(a))}
        self.clientes[ws] = c
        await ws.send(json.dumps({"t": "ola", "nome": self.nome(), "cor": self.cor(),
                                  "historico": self.historico()[-40:]}, ensure_ascii=False))

        async def remetente():
            while True:
                item = await fila.get()
                await ws.send(item)
        tarefa = asyncio.create_task(remetente())
        try:
            async for m in ws:
                if isinstance(m, (bytes, bytearray)):
                    if c["voz"] and not self.ocupado:
                        c["ouvido"].receber(ulaw_para_pcm(bytes(m)))
                    continue
                try:
                    d = json.loads(m)
                except Exception:
                    continue
                t = d.get("t")
                if t == "texto":
                    txt = str(d.get("texto", "")).strip()[:4000]
                    if txt:
                        threading.Thread(target=self.ao_texto, args=(txt,), daemon=True).start()
                elif t == "voz":
                    c["voz"] = bool(d.get("ligada"))
                    c["ouvido"].limpar()
                elif t == "ping":
                    self._por(c, {"t": "pong"})
                elif t == "parar":
                    c["ouvido"].limpar()
        except Exception:
            pass
        finally:
            tarefa.cancel()
            self.clientes.pop(ws, None)

    def _fala_chegou(self, audio: np.ndarray):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(audio.astype("<i2").tobytes())
        threading.Thread(target=self.ao_audio, args=(buf.getvalue(),), daemon=True).start()

    @staticmethod
    def _por(c, item):
        try:
            c["fila"].put_nowait(item if isinstance(item, (bytes, bytearray)) else json.dumps(item, ensure_ascii=False))
        except asyncio.QueueFull:
            pass

    def _todos(self, item, so_voz=False):
        if not self.loop or not self.clientes:
            return
        alvos = [c for c in list(self.clientes.values()) if c["voz"] or not so_voz]
        self.loop.call_soon_threadsafe(lambda: [self._por(c, item) for c in alvos])

    # ── chamados pelo servidor ──
    @property
    def conectados(self) -> int:
        return len(self.clientes)

    def ouvindo_voz(self) -> bool:
        return any(c["voz"] for c in self.clientes.values())

    def log(self, quem: str, texto: str):
        self._todos({"t": "log", "speaker": "user" if quem == "eu" else "jarvis", "text": texto})

    def estado(self, modo: str):
        mapa = {"ouvindo": "LISTENING", "pensando": "THINKING", "falando": "SPEAKING"}
        self.ocupado = modo in ("pensando", "falando")
        self._todos({"t": "estado", "estado": mapa.get(modo, "")})

    def falar(self, mp3: str) -> bool:
        """Manda a fala para os celulares com voz ligada. True se mandou."""
        if not self.ouvindo_voz():
            return False
        pcm = mp3_para_pcm24(mp3)
        if pcm is None or not len(pcm):
            return False
        seg = 24000  # 1 s por pedaço
        for i in range(0, len(pcm), seg):
            parte = pcm[i:i + seg]
            ul = pcm24_para_ulaw16(parte)
            # boca: amplitude a cada 20 ms
            janelas = [parte[j:j + 480] for j in range(0, len(parte), 480)]
            f = [[round(min(1.0, float(np.sqrt(np.mean(w.astype(np.float32) ** 2))) / 6000), 3), 0, 0, None]
                 for w in janelas if len(w)]
            self._todos({"t": "voz", "hop": 0.02, "n": len(ul), "f": f}, so_voz=True)
            self._todos(ul, so_voz=True)
        return True

    # ── túnel (acesso de fora de casa) ──
    def ligar_acesso(self, log=print):
        from core import ponte_celular
        if self.ponte is None:
            self.ponte = ponte_celular.Ponte(f"http://127.0.0.1:{PORTA}", log=log)

            def mudou(estado, url):
                self.estado_ponte, self.url = estado, url
                if self.ao_mudar:
                    self.ao_mudar(estado)
            self.ponte.on_mudou = mudou
        self.ponte.ligar()

    ao_mudar = None

    def desligar_acesso(self):
        if self.ponte:
            self.ponte.desligar()
        self.estado_ponte = "desligada"

    @staticmethod
    def chave() -> str:
        from core import ponte_celular
        return ponte_celular.chave()

    @staticmethod
    def link() -> str:
        from core import ponte_celular
        return ponte_celular.link_app()

    @staticmethod
    def qr_svg(texto: str) -> str:
        import qrcode
        import qrcode.image.svg
        img = qrcode.make(texto, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=1)
        return img.to_string(encoding="unicode")


def jarvis_x_aberto() -> bool:
    """O Jarvis X usa a mesma chave: se ele estiver aberto, os dois disputam o celular."""
    import ctypes
    h = ctypes.windll.kernel32.OpenMutexW(0x00100000, False, "Local\\JarvisAssistente")
    if h:
        ctypes.windll.kernel32.CloseHandle(h)
        return True
    return False

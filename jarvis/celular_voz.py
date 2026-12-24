# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Voz do celular dentro da ilha: o portão (no núcleo) manda o microfone e recebe a voz de volta, por HTTP local.

    POST /api/cel_voz/comecar {texto, voz}   -> {sid}      texto vazio = vem voz
    POST /api/cel_voz/audio?sid=             corpo = PCM 16 kHz, 16 bits, mono
    POST /api/cel_voz/fim?sid=   ·   /calar?sid=
    GET  /api/cel_voz/sair?sid=              fluxo de pacotes até acabar: 1 letra + 4 bytes de tamanho + dados
                                             J = evento em JSON · A = PCM 24 kHz · M = mp3 inteiro
"""
from __future__ import annotations

import io
import json
import queue
import struct
import threading
import time
import uuid
import wave

TAXA = 16_000
MAX_SEG = 90
SILENCIO_REDE = 12           # sem áudio nem "fim" por esse tempo: a ligação caiu
_sessoes: dict[str, "Sessao"] = {}
_trava = threading.Lock()


class Sessao:
    def __init__(self, texto: str = "", quer_voz: bool = True):
        self.id = uuid.uuid4().hex[:12]
        self.texto, self.quer_voz = texto.strip(), quer_voz
        self.parar = threading.Event()
        self.mic: queue.Queue = queue.Queue()
        self.saida: queue.Queue = queue.Queue()
        self.nasceu = time.time()

    # do celular
    def gravar(self, ao_bloco) -> bytes | None:
        blocos, total = [], 0
        while total < MAX_SEG * TAXA * 2 and not self.parar.is_set():
            try:
                b = self.mic.get(timeout=SILENCIO_REDE)
            except queue.Empty:
                break
            if b is None:
                break
            blocos.append(b)
            total += len(b)
            ao_bloco(b)
        if self.parar.is_set() or total < TAXA * 2 * 0.25:
            return None
        s = io.BytesIO()
        with wave.open(s, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(TAXA)
            w.writeframes(b"".join(blocos))
        return s.getvalue()

    # para o celular
    def evento(self, tipo: str, texto: str = "", **mais) -> None:
        self.saida.put((b"J", json.dumps({"e": tipo, "texto": texto, **mais}, ensure_ascii=False).encode("utf-8")))

    def audio(self, pcm: bytes) -> None:
        if self.quer_voz and not self.parar.is_set():
            self.saida.put((b"A", bytes(pcm)))

    def mp3(self, dados: bytes) -> None:
        self.saida.put((b"M", dados))

    def acabar(self) -> None:
        self.saida.put(None)


def _pegar(q: dict) -> Sessao | None:
    with _trava:
        return _sessoes.get((q.get("sid") or [""])[0])


def post(acao: str, q: dict, corpo: bytes, conversar) -> dict:
    if acao == "comecar":
        c = json.loads(corpo or b"{}")
        s = Sessao(str(c.get("texto") or ""), bool(c.get("voz", True)))
        with _trava:
            for k in [k for k, v in _sessoes.items() if time.time() - v.nasceu > 600]:
                _sessoes.pop(k).parar.set()
            _sessoes[s.id] = s
        threading.Thread(target=conversar, args=(s,), daemon=True, name="conversa-celular").start()
        return {"ok": True, "sid": s.id}
    s = _pegar(q)
    if not s:
        return {"ok": False, "erro": "conversa acabou"}
    if acao == "audio":
        s.mic.put(corpo)
    elif acao == "fim":
        s.mic.put(None)
    elif acao == "calar":
        s.parar.set()
        s.mic.put(None)
    return {"ok": True}


def sair(tratador, q: dict) -> None:
    s = _pegar(q)
    if not s:
        return tratador._json({"erro": "conversa acabou"}, 404)
    tratador.send_response(200)
    tratador.send_header("Content-Type", "application/octet-stream")
    tratador.send_header("Connection", "close")
    tratador.end_headers()
    tratador.close_connection = True
    try:
        while True:
            try:
                p = s.saida.get(timeout=120)
            except queue.Empty:
                if time.time() - s.nasceu > 600:
                    break
                continue
            if p is None:
                break
            tratador.wfile.write(p[0] + struct.pack(">I", len(p[1])) + p[1])
            tratador.wfile.flush()
    except OSError:
        s.parar.set()
        s.mic.put(None)
    finally:
        with _trava:
            _sessoes.pop(s.id, None)

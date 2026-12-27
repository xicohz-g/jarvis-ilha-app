# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Ouvir (microfone com corte automático) e preparar a fala (Edge TTS).

A fala toca no host (Qt), que sabe quando o som acabou.
"""
from __future__ import annotations

import asyncio
import io
import tempfile
import threading
import time
import wave
from pathlib import Path

TAXA = 16_000


def aparelho(nome: str) -> int | None:
    """O número do microfone escolhido; None = o padrão do Windows."""
    import sounddevice as sd
    return next((i for i, d in enumerate(sd.query_devices()) if nome and d["name"] == nome and d["max_input_channels"] > 0), None)


def ouvir(nivel_cb, parar: threading.Event, max_seg: float = 14.0, silencio_fim: float = 1.1,
          microfone: str = "", ao_bloco=None, chamada=None) -> bytes | None:
    """Grava até a pessoa parar de falar (ou `parar` ser ligado). Devolve WAV ou None se não houve fala.

    chamada (escuta.Chamada): ele me chamou pelo nome e o som vem de lá, com o que já foi dito.

    nivel_cb(0..1) é chamado ~20x por segundo para as barrinhas da ilha.
    """
    import numpy as np
    import sounddevice as sd

    blocos: list = []
    falou = False
    inicio = agora = ultimo_som = 0.0       # conto o tempo pelo som, não pelo relógio: a chamada entrega de uma vez o que já foi dito
    base = None  # ruído do ambiente, medido no primeiro meio segundo
    ganho = 1.0

    if chamada:
        base, ganho = chamada.base, chamada.ganho
    with chamada or sd.InputStream(samplerate=TAXA, channels=1, dtype="int16", blocksize=800, device=aparelho(microfone)) as st:
        while not parar.is_set():
            dados, _ = st.read(800)
            bloco = dados[:, 0].copy()
            blocos.append(bloco)
            rms = float(np.sqrt(np.mean(bloco.astype(np.float32) ** 2)) + 1e-6)
            agora += 0.05
            if agora - inicio < 0.45 and not chamada:
                base = rms if base is None else (base * 0.7 + rms * 0.3)
                nivel_cb(0.05)
                continue
            # mic baixo (o dele chega quase mudo): ganho automático até 20x
            alvo = max(base * 3.2, 120.0)
            if rms * ganho < alvo and not falou:
                ganho = min(20.0, ganho * 1.02)
            if ao_bloco:   # ao vivo: manda já com o ganho (até 8x, igual ao WAV final)
                ao_bloco(np.clip(bloco.astype(np.float32) * min(ganho, 8.0), -32768, 32767).astype("int16").tobytes())
            n = min(1.0, (rms * ganho) / 2500.0)
            nivel_cb(n)
            if rms * ganho > alvo:
                falou = True
                ultimo_som = agora
            if falou and agora - ultimo_som > silencio_fim:
                break
            if not falou and agora - inicio > 6.0:
                break
            if agora - inicio > max_seg:
                break
    nivel_cb(0.0)
    if not falou:
        return None
    import numpy as np  # noqa: F811
    audio = np.concatenate(blocos).astype(np.float32) * min(ganho, 8.0)
    audio = np.clip(audio, -32768, 32767).astype("int16")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(audio.tobytes())
    return buf.getvalue()


def tem_fala(wav_bytes: bytes) -> bool:
    """Tem voz de gente nesta gravação? Local e rápido (~50 ms). Na dúvida, diz que sim."""
    try:
        import numpy as np
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        with wave.open(io.BytesIO(wav_bytes)) as w:
            if w.getframerate() != 16_000:
                return True
            som = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
        topo = float(np.abs(som).max()) if len(som) else 0.0
        if topo < 40:
            return False
        som = som / 32768.0 * min(20.0, 16000 / topo)        # microfone baixo não pode parecer silêncio
        return bool(get_speech_timestamps(som, VadOptions(threshold=0.3, min_speech_duration_ms=120)))
    except Exception:  # noqa: BLE001
        return True


def preparar_fala(texto: str, voz: str = "pt-BR-AntonioNeural") -> Path | None:
    """Gera o mp3 da fala. None se não der (sem internet)."""
    if not texto.strip():
        return None
    try:
        import edge_tts
    except Exception:
        return None
    destino = Path(tempfile.gettempdir()) / f"jarvis-ilha-fala-{int(time.time()*1000)}.mp3"

    async def _gerar():
        await edge_tts.Communicate(texto, voz, rate="+6%").save(str(destino))

    try:
        asyncio.run(_gerar())
        return destino if destino.exists() and destino.stat().st_size > 0 else None
    except Exception:
        return None


VOZES = [
    {"id": "pt-BR-AntonioNeural", "nome": "Antônio", "tipo": "grave, calmo"},
    {"id": "pt-BR-FranciscaNeural", "nome": "Francisca", "tipo": "clara, simpática"},
    {"id": "pt-BR-ThalitaMultilingualNeural", "nome": "Thalita", "tipo": "jovem, natural"},
    {"id": "pt-PT-DuarteNeural", "nome": "Duarte", "tipo": "português de Portugal"},
]

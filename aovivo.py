"""Cérebro ao vivo do Jarvis Ilha: Gemini Live.

A fala dele vai direto para o Gemini, e a resposta volta já em voz, em pedaços,
tocando enquanto chega (começa a falar em ~0,5 s). Ações e consultas viram
ferramentas (function calling) que o servidor executa no meio da conversa.

    r = conversar(estado, ativas, texto="...")          # ou audio_wav=b"RIFF..."
    r -> {"ouvi", "resposta", "humor", "modelo"}

Quem chama passa os ganchos:
    ao_consultar(dict) -> str     busca WhatsApp, e-mail, clima…
    ao_agir(dict)                 executa uma ação (tarefa, abrir, música…)
    ao_falar(texto_ate_agora)     chamado quando a voz começa a sair
    tocar=False                   não toca o áudio (o texto é falado por outro caminho)
"""
from __future__ import annotations

import asyncio
import io
import threading
import time
import wave

import cerebro
import ferramentas

# 3.8 primeiro: nos testes de 15/12 foi o mais rápido e o que melhor usou o resultado das ferramentas
MODELOS_LIVE = ("models/gemini-3.8-live", "models/gemini-4-live", "models/gemini-3.1-flash-live-preview")
VOZ_PADRAO = "Charon"
TAXA_SAIDA = 24_000
_descanso: dict[str, float] = {}

def _pcm_de_wav(wav_bytes: bytes) -> tuple[bytes, int]:
    with wave.open(io.BytesIO(wav_bytes)) as w:
        return w.readframes(w.getnframes()), w.getframerate()


class _Alto:
    """Toca PCM de 24 kHz enquanto chega, num stream do sounddevice."""

    def __init__(self):
        import sounddevice as sd
        self._st = sd.RawOutputStream(samplerate=TAXA_SAIDA, channels=1, dtype="int16", blocksize=0)
        self._st.start()
        self.tocado = 0.0

    def tocar(self, pcm: bytes) -> None:
        self._st.write(pcm)           # bloqueia só o necessário: o resto fica no buffer
        self.tocado += len(pcm) / 2 / TAXA_SAIDA

    def fechar(self) -> None:
        try:
            time.sleep(0.15)
            self._st.stop()
            self._st.close()
        except Exception:
            pass


class Gravacao:
    """Microfone que vai sendo enviado enquanto a pessoa fala.

    gravar(ao_bloco) roda numa thread, chama ao_bloco(pcm16k) a cada pedaço e devolve o WAV (ou None).
    Os pedaços ficam guardados: se um modelo cair na conexão, o próximo recebe tudo desde o começo.
    """
    TAXA = 16_000

    def __init__(self, gravar):
        self.blocos: list[bytes] = []
        self.acabou = threading.Event()
        self.wav: bytes | None = None
        self._t = threading.Thread(target=self._rodar, args=(gravar,), daemon=True)
        self._t.start()

    def _rodar(self, gravar):
        try:
            self.wav = gravar(self.blocos.append)
        finally:
            self.acabou.set()


class SemFala(Exception):
    """Abriu o microfone e ninguém falou."""


def conversar(estado: dict, ativas: set[str], texto: str = "", audio_wav: bytes | None = None,
              ao_consultar=None, ao_agir=None, ao_falar=None, tocar: bool = True,
              microfone: "Gravacao | None" = None, ao_ferramenta=None, ao_audio=None, ao_texto=None,
              parar=None) -> dict:
    """ao_audio(pcm 24k) recebe a voz em pedaços (celular); ao_texto(quem, trecho) a legenda ao vivo;
    parar (Event) corta a resposta no meio (ele interrompeu)."""
    ks = cerebro.chaves()
    if not ks:
        raise RuntimeError("Sem chave do Gemini. Coloque a chave em dados/chave.txt.")
    ultimo = ""
    for chave in ks:
        for modelo in MODELOS_LIVE:
            slot = chave[-6:] + modelo
            if _descanso.get(slot, 0) > time.time():
                continue
            try:
                return asyncio.run(_sessao(chave, modelo, estado, ativas, texto, audio_wav,
                                           ao_consultar, ao_agir, ao_falar, tocar, microfone, ao_ferramenta,
                                           ao_audio, ao_texto, parar))
            except (_JaFalou, SemFala):
                raise
            except Exception as e:
                ultimo = f"{type(e).__name__}: {str(e)[:180]}"
                low = ultimo.lower()
                if "quota" in low or "429" in ultimo or "resource_exhausted" in low:
                    _descanso[slot] = time.time() + 300
                elif "not found" in low or "404" in ultimo or "not supported" in low:
                    _descanso[slot] = time.time() + 6 * 3600
                elif "free tier" in low or "billing" in low:
                    _descanso[slot] = time.time() + 1800
                else:
                    _descanso[slot] = time.time() + 60
    raise RuntimeError("O Gemini ao vivo não respondeu. " + ultimo)


class _JaFalou(RuntimeError):
    """Caiu depois de começar a falar: não adianta tentar outro modelo (repetiria a fala)."""


async def _mandar_microfone(s, mic: Gravacao) -> None:
    from google.genai import types
    i = 0
    while True:
        while i < len(mic.blocos):
            await s.send_realtime_input(audio=types.Blob(data=mic.blocos[i], mime_type=f"audio/pcm;rate={mic.TAXA}"))
            i += 1
        if mic.acabou.is_set() and i >= len(mic.blocos):
            break
        await asyncio.sleep(0.02)
    if mic.wav is None:
        raise SemFala()
    await s.send_realtime_input(audio_stream_end=True)


async def _sessao(chave, modelo, estado, ativas, texto, audio_wav, ao_consultar, ao_agir, ao_falar, tocar,
                  microfone=None, ao_ferramenta=None, ao_audio=None, ao_texto=None, parar=None) -> dict:
    from google import genai
    from google.genai import types

    ctx = cerebro._contexto(estado, ativas)
    cfg = {
        "response_modalities": ["AUDIO"],
        "system_instruction": ferramentas.SISTEMA.format(**ctx),
        "tools": ferramentas.para_gemini(ferramentas.lista(ativas)),
        "input_audio_transcription": {},
        "output_audio_transcription": {},
        "speech_config": {"voice_config": {"prebuilt_voice_config": {
            "voice_name": estado.get("cerebro", {}).get("voz_live") or VOZ_PADRAO}}},
    }
    cli = genai.Client(api_key=chave)
    ouvi, resposta = [], []
    alto = None
    falou = False
    esperando_ferramenta = False   # mandou resultado de ferramenta e a resposta ainda não veio
    loop = asyncio.get_running_loop()
    async with cli.aio.live.connect(model=modelo, config=cfg) as s:
        # conversa recente, para ele lembrar do assunto
        hist = []
        for m in estado.get("conversa", [])[-10:]:
            hist.append({"role": "user" if m["de"] == "eu" else "model", "parts": [{"text": m["texto"]}]})
        if microfone:
            if hist:
                await s.send_client_content(turns=hist, turn_complete=False)
            await _mandar_microfone(s, microfone)
        elif audio_wav:
            if hist:
                await s.send_client_content(turns=hist, turn_complete=False)
            pcm, taxa = _pcm_de_wav(audio_wav)
            passo = taxa // 5 * 2       # 200 ms por pedaço
            for i in range(0, len(pcm), passo):
                await s.send_realtime_input(audio=types.Blob(data=pcm[i:i + passo], mime_type=f"audio/pcm;rate={taxa}"))
            await s.send_realtime_input(audio_stream_end=True)
        else:
            await s.send_client_content(turns=hist + [{"role": "user", "parts": [{"text": texto}]}],
                                        turn_complete=True)
        try:
            while True:
                terminou = False
                async for r in s.receive():
                    sc = r.server_content
                    if parar is not None and parar.is_set():
                        terminou = True
                        break
                    if r.tool_call:
                        respostas = []
                        for fc in r.tool_call.function_calls:
                            args = dict(fc.args or {})
                            if fc.name == "ver":
                                args["_junto"] = True       # quero a imagem, não a descrição
                            res = await loop.run_in_executor(None, ferramentas.despachar, fc.name, args,
                                                             ao_consultar, ao_agir, ao_ferramenta)
                            jpg = getattr(res, "jpg", b"")
                            respostas.append(types.FunctionResponse(id=fc.id, name=fc.name, **({"parts": [types.FunctionResponsePart(
                                inline_data=types.FunctionResponseBlob(data=jpg, mime_type="image/jpeg"))]} if jpg else {}),
                                                                    response={"resultado": str(res)[:12000]}))
                        await s.send_tool_response(function_responses=respostas)
                        esperando_ferramenta = True
                    if sc:
                        if sc.input_transcription and sc.input_transcription.text:
                            ouvi.append(sc.input_transcription.text)
                            if ao_texto:
                                ao_texto("eu", sc.input_transcription.text)
                        if sc.output_transcription and sc.output_transcription.text:
                            resposta.append(sc.output_transcription.text)
                            if ao_texto:
                                ao_texto("jarvis", sc.output_transcription.text)
                    if r.data or (sc and sc.output_transcription and sc.output_transcription.text):
                        esperando_ferramenta = False
                    if r.data:
                        if not falou:
                            falou = True
                            if ao_falar:
                                ao_falar("".join(resposta))
                            if tocar:
                                alto = await loop.run_in_executor(None, _Alto)
                        if ao_audio:
                            ao_audio(r.data)
                        if alto:
                            await loop.run_in_executor(None, alto.tocar, r.data)
                    if sc and sc.turn_complete and not esperando_ferramenta:
                        terminou = True
                        break
                if terminou:
                    break
        except Exception as e:
            if falou:
                raise _JaFalou(str(e)) from e
            raise
        finally:
            if alto:
                await loop.run_in_executor(None, alto.fechar)
    return {
        "ouvi": ("".join(ouvi).strip() or texto or "").strip(),
        "tocou": bool(alto) or bool(ao_audio and falou),
        "resposta": " ".join("".join(resposta).split()),
        "humor": "feliz",
        "modelo": modelo.split("/")[-1],
    }

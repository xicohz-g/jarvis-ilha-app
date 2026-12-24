# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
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

    def tocar(self, pcm: bytes, parar=None) -> None:
        passo = TAXA_SAIDA // 10 * 2      # 100 ms por vez: ele fala por cima e eu calo na hora
        for i in range(0, len(pcm), passo):
            if parar is not None and parar.is_set():
                return
            self._st.write(pcm[i:i + passo])
        self.tocado += len(pcm) / 2 / TAXA_SAIDA

    def fechar(self, ja: bool = False) -> None:
        try:
            if ja:
                self._st.abort()
            else:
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
        self.fim_em = 0.0
        self._t = threading.Thread(target=self._rodar, args=(gravar,), daemon=True)
        self._t.start()

    def _rodar(self, gravar):
        try:
            self.wav = gravar(self.blocos.append)
        finally:
            self.fim_em = time.time()
            self.acabou.set()


class SemFala(Exception):
    """Abriu o microfone e ninguém falou."""


class Parou(Exception):
    """Ele falou por cima ou cancelou: esta conversa não vale mais."""


class SemResposta(RuntimeError):
    """O Gemini ficou mudo além do prazo."""


class SemVoz(RuntimeError):
    """As ferramentas já rodaram, mas a IA não falou o resultado. Recomeçar repetiria as ações."""

    def __init__(self, ouvi: str, feitos: list):
        super().__init__("a IA calou depois de agir")
        self.ouvi, self.feitos = ouvi, feitos          # feitos = [(ferramenta, argumentos, resultado)]


# quanto espero o Gemini, em segundos, antes de desistir dele
LIGAR, PRIMEIRO_SINAL, ENTRE_SINAIS, DEPOIS_DA_FERRAMENTA, MAX_RODADAS = 7, 6, 8, 10, 8
SEM_VOZ = 1.8                # só barulho na gravação: não vale esperar mais que isto


class _Relogio:
    """O prazo de agora e o que já aconteceu nesta sessão."""

    def __init__(self):
        self.fim: float | None = None
        self.barulho = 0.0             # até quando espero, se a gravação não tem voz de gente
        self.mandou = self.falou = self.esperando = False
        self.ouvi: list[str] = []
        self.feitos: list[tuple] = []

    def ate(self, seg: float) -> None:
        self.fim = time.monotonic() + seg

    def solto(self) -> None:
        self.fim = None

    def queda(self, motivo: str) -> Exception:
        """Parou no meio: que tipo de fim é este?"""
        if self.feitos and (self.esperando or not self.falou):
            return SemVoz("".join(self.ouvi).strip(), self.feitos)
        return _JaFalou(motivo) if self.falou else SemResposta(motivo)


def _rodar(coro, rel: _Relogio, parar) -> dict:
    """Roda a sessão noutra thread e volta assim que houver resposta, prazo estourado ou interrupção.
    O fechamento da ligação (que pode demorar) termina sozinho por trás."""
    caixa: dict = {}
    pronto = threading.Event()

    async def vigiar():
        t = asyncio.ensure_future(coro)
        while not t.done():
            await asyncio.wait({t}, timeout=0.05)
            if t.done():
                break
            if parar is not None and parar.is_set():
                caixa["e"] = Parou()
            elif rel.barulho and not rel.ouvi and not rel.falou and not rel.feitos and time.monotonic() > rel.barulho:
                caixa["e"] = SemFala()
            elif rel.fim is not None and time.monotonic() > rel.fim:
                caixa["e"] = rel.queda("não respondeu a tempo")
            else:
                continue
            pronto.set()
            t.cancel()
            await asyncio.wait({t}, timeout=2)
            return
        try:
            caixa["r"] = t.result()
        except BaseException as e:  # noqa: BLE001
            caixa["e"] = e
        pronto.set()

    def thread():
        try:
            asyncio.run(vigiar())
        except BaseException as e:  # noqa: BLE001
            caixa.setdefault("e", e)
        finally:
            pronto.set()
    threading.Thread(target=thread, daemon=True, name="ao-vivo").start()
    pronto.wait()
    if "e" in caixa:
        raise caixa["e"]
    return caixa["r"]


def conversar(estado: dict, ativas: set[str], texto: str = "", audio_wav: bytes | None = None,
              ao_consultar=None, ao_agir=None, ao_falar=None, tocar: bool = True,
              microfone: "Gravacao | None" = None, ao_ferramenta=None, ao_audio=None, ao_texto=None,
              parar=None) -> dict:
    """ao_audio(pcm 24k) recebe a voz em pedaços (celular); ao_texto(quem, trecho) a legenda ao vivo;
    parar (Event) corta a resposta no meio (ele interrompeu)."""
    ks = cerebro.chaves()
    if not ks:
        raise RuntimeError("Sem chave do Gemini. Coloque a chave em dados/chave.txt.")
    ultimo, comeco = "", time.time()
    for chave in ks:
        for modelo in MODELOS_LIVE:
            devendo = comeco if microfone is None else microfone.fim_em
            if ultimo and devendo and time.time() - devendo > 9:      # ele já esperou demais por este caminho
                raise SemResposta(ultimo)
            slot = chave[-6:] + modelo
            if _descanso.get(slot, 0) > time.time():
                continue
            try:
                rel = _Relogio()
                return _rodar(_sessao(chave, modelo, estado, ativas, texto, audio_wav, ao_consultar, ao_agir, ao_falar,
                                      tocar, microfone, ao_ferramenta, ao_audio, ao_texto, parar, rel), rel, parar)
            except (_JaFalou, SemFala, Parou, SemVoz):
                raise
            except Exception as e:
                if isinstance(e, SemResposta) and rel.mandou:
                    raise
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
                  microfone=None, ao_ferramenta=None, ao_audio=None, ao_texto=None, parar=None, rel=None) -> dict:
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
    rel = rel or _Relogio()
    ouvi, resposta = rel.ouvi, []
    rodadas = 0
    rel.ate(LIGAR)
    alto = None
    falou = False
    inicio, som = 0.0, 0            # quando a fala começou e quantos bytes já vieram
    esperando_ferramenta = False   # mandou resultado de ferramenta e a resposta ainda não veio
    loop = asyncio.get_running_loop()
    async with cli.aio.live.connect(model=modelo, config=cfg) as s:
        # conversa recente, para ele lembrar do assunto
        rel.solto()
        hist = []
        for m in estado.get("conversa", [])[-10:]:
            hist.append({"role": "user" if m["de"] == "eu" else "model", "parts": [{"text": m["texto"]}]})
        if microfone:
            if hist:
                await s.send_client_content(turns=hist, turn_complete=False)
            await _mandar_microfone(s, microfone)

            def conferir():
                import voz
                if microfone.wav and not voz.tem_fala(microfone.wav):
                    rel.barulho = time.monotonic() + SEM_VOZ
            threading.Thread(target=conferir, daemon=True).start()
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
        rel.mandou = True
        rel.ate(PRIMEIRO_SINAL)
        try:
            while True:
                terminou = False
                async for r in s.receive():
                    sc = r.server_content
                    if parar is not None and parar.is_set():
                        raise Parou()
                    # a voz chega mais rápido que o tempo de falar, e o "terminei" só vem quando a fala acabaria
                    resta = lambda: max(0.0, inicio + som / 48000 - time.monotonic()) if som else 0.0
                    rel.ate(ENTRE_SINAIS + resta())
                    if r.tool_call:
                        rodadas += 1
                        if rodadas > MAX_RODADAS:
                            raise RuntimeError("muitas etapas seguidas")
                        rel.solto()                 # o prazo da ferramenta é de quem a executa
                        respostas = []
                        for fc in r.tool_call.function_calls:
                            args = dict(fc.args or {})
                            if fc.name == "ver":
                                args["_junto"] = True       # quero a imagem, não a descrição
                            res = await loop.run_in_executor(None, ferramentas.despachar, fc.name, args,
                                                             ao_consultar, ao_agir, ao_ferramenta)
                            rel.feitos.append((fc.name, args, res))
                            jpg = getattr(res, "jpg", b"")
                            respostas.append(types.FunctionResponse(id=fc.id, name=fc.name, **({"parts": [types.FunctionResponsePart(
                                inline_data=types.FunctionResponseBlob(data=jpg, mime_type="image/jpeg"))]} if jpg else {}),
                                                                    response={"resultado": str(res)[:12000]}))
                        rel.ate(DEPOIS_DA_FERRAMENTA)
                        rel.esperando = esperando_ferramenta = True
                        await s.send_tool_response(function_responses=respostas)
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
                        rel.esperando = esperando_ferramenta = False
                    if r.data:
                        rel.solto()                 # tocar leva o tempo da fala
                        inicio, som = (inicio, som) if resta() else (time.monotonic(), 0)
                        som += len(r.data)
                        if not falou:
                            falou = rel.falou = True
                            if ao_falar:
                                ao_falar("".join(resposta))
                            if tocar:
                                alto = await loop.run_in_executor(None, _Alto)
                        if ao_audio:
                            ao_audio(r.data)
                        if alto:
                            await loop.run_in_executor(None, alto.tocar, r.data, parar)
                        rel.ate(ENTRE_SINAIS + resta())
                    if sc and sc.turn_complete and not esperando_ferramenta:
                        terminou = True
                        rel.solto()                 # já tenho tudo: fechar a ligação não é silêncio
                        break
                if terminou:
                    break
        except Parou:
            raise
        except Exception as e:
            q = rel.queda(str(e))
            if isinstance(q, SemResposta):
                raise
            raise q from e
        finally:
            if alto:
                await loop.run_in_executor(None, alto.fechar, parar is not None and parar.is_set())
    return {
        "ouvi": ("".join(ouvi).strip() or texto or "").strip(),
        "tocou": bool(alto) or bool(ao_audio and falou),
        "resposta": " ".join("".join(resposta).split()),
        "humor": "feliz",
        "modelo": modelo.split("/")[-1],
    }

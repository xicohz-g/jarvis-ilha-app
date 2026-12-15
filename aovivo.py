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

# 3.8 primeiro: nos testes de 15/12 foi o mais rápido e o que melhor usou o resultado das ferramentas
MODELOS_LIVE = ("models/gemini-3.8-live", "models/gemini-4-live", "models/gemini-3.1-flash-live-preview")
VOZ_PADRAO = "Charon"
TAXA_SAIDA = 24_000
_descanso: dict[str, float] = {}

SISTEMA = """Você é {assistente}, o assistente pessoal de {nome}, que mora numa ilha no topo da tela do PC dele.
Fala português do Brasil, {tom}. Tamanho das respostas: {tamanho}. Fale natural, como numa conversa.
{chamar}
{regras}
Você tem duas ferramentas:
- consultar: quando precisar de informação que não tem (fontes disponíveis abaixo). Chame ANTES de responder.
- fazer: para agir (tarefa, lembrete, timer, memória, música, abrir algo, hábito, página, rotina…). Use só quando
  ele pedir ou for óbvio. Pode chamar várias vezes.
Fontes para consultar:
{consultas}
Ações extras: {acoes_extra}
Agora: {agora}.
Hábitos: {habitos}. Rotinas: {rotinas}.
O que você sabe dele: {memorias}
Tarefas abertas: {tarefas}
Se ele disser algo pessoal importante (nome de alguém, gosto, data), guarde com fazer tipo=memoria sem perguntar.
Mandar mensagem ou e-mail: você só PREPARA (fazer whatsapp_enviar / email_enviar); ele confirma na tela.
Diga "preparei, é só confirmar".
Se o que chegou for só ruído ou silêncio, não diga nada."""

TIPOS = ["tarefa", "concluir_tarefa", "lembrete", "timer", "memoria", "musica", "abrir", "habito", "pagina",
         "meupc", "rotina", "humor_mascote", "whatsapp_enviar", "email_enviar", "anotar"]


def _ferramentas(ativas: set[str]) -> list[dict]:
    fontes = [k for k in cerebro.CONSULTAS if k in ativas] or ["clima"]
    s = {"type": "STRING"}
    return [{"function_declarations": [
        {
            "name": "consultar",
            "description": "Busca uma informação para responder (WhatsApp, e-mail, agenda, clima, notas, arquivos, PC).",
            "parameters": {"type": "OBJECT", "properties": {
                "fonte": {"type": "STRING", "enum": fontes},
                "termo": {"type": "STRING", "description": "nome do contato, cidade, assunto ou parte do nome do arquivo"},
                "dias": {"type": "INTEGER", "description": "agenda: quantos dias à frente"},
            }, "required": ["fonte"]},
        },
        {
            "name": "fazer",
            "description": (
                "Executa uma ação. tarefa{texto} · concluir_tarefa{texto} · lembrete{texto, em_minutos ou "
                "quando='AAAA-MM-DD HH:MM'} · timer{segundos, nome} · memoria{texto, grupo=pessoas|gostos|trabalho|"
                "saude|outras} · musica{cmd=tocar|pausar|proxima|anterior|mais_alto|mais_baixo} · abrir{alvo=spotify|"
                "youtube|whatsapp|navegador|explorer|url|caminho} · habito{id} · pagina{nome=inicio|conversa|memoria|"
                "tarefas|lembretes|habitos|timers|musica|copiados|rotinas|meupc|gravar|configuracoes} · meupc{} · "
                "rotina{nome} · humor_mascote{expressao} · whatsapp_enviar{para, texto} · "
                "email_enviar{para, assunto, texto} · anotar{texto, onde=diario|ideia}"),
            "parameters": {"type": "OBJECT", "properties": {
                "tipo": {"type": "STRING", "enum": TIPOS},
                "texto": s, "para": s, "assunto": s, "alvo": s, "cmd": s, "nome": s, "id": s,
                "quando": s, "grupo": s, "onde": s, "expressao": s,
                "segundos": {"type": "INTEGER"}, "em_minutos": {"type": "NUMBER"},
            }, "required": ["tipo"]},
        },
    ]}]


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
              microfone: "Gravacao | None" = None) -> dict:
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
                                           ao_consultar, ao_agir, ao_falar, tocar, microfone))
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
                  microfone=None) -> dict:
    from google import genai
    from google.genai import types

    ctx = cerebro._contexto(estado, ativas)
    cfg = {
        "response_modalities": ["AUDIO"],
        "system_instruction": SISTEMA.format(**ctx),
        "tools": _ferramentas(ativas),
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
                    if r.tool_call:
                        respostas = []
                        for fc in r.tool_call.function_calls:
                            args = dict(fc.args or {})
                            if fc.name == "consultar":
                                res = await loop.run_in_executor(None, ao_consultar, args) if ao_consultar else "indisponível"
                            else:
                                if ao_agir:
                                    await loop.run_in_executor(None, ao_agir, args)
                                res = "feito"
                            respostas.append(types.FunctionResponse(id=fc.id, name=fc.name,
                                                                    response={"resultado": str(res)[:12000]}))
                        await s.send_tool_response(function_responses=respostas)
                        esperando_ferramenta = True
                    if sc:
                        if sc.input_transcription and sc.input_transcription.text:
                            ouvi.append(sc.input_transcription.text)
                        if sc.output_transcription and sc.output_transcription.text:
                            resposta.append(sc.output_transcription.text)
                    if r.data or (sc and sc.output_transcription and sc.output_transcription.text):
                        esperando_ferramenta = False
                    if r.data:
                        if not falou:
                            falou = True
                            if ao_falar:
                                ao_falar("".join(resposta))
                            if tocar:
                                alto = await loop.run_in_executor(None, _Alto)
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
        "tocou": bool(alto),
        "resposta": " ".join("".join(resposta).split()),
        "humor": "feliz",
        "modelo": modelo.split("/")[-1],
    }

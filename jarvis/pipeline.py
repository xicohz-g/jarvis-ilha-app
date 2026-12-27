# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Cérebros que não falam ao vivo: ouvir (Whisper local) → IA com ferramentas → texto (a voz sai pelo Edge TTS).

    r = conversar("claude", estado, ativas, texto="...", ao_consultar=..., ao_agir=..., ao_ferramenta=...)
    r -> {"ouvi", "resposta", "humor", "modelo", "tocou": False}

Provedores: claude (Anthropic), openai (ChatGPT) e ollama (Llama no PC), os dois últimos no formato da OpenAI.
"""
from __future__ import annotations

import io
import json
import threading
import wave

import cerebro
import ferramentas

MAX_VOLTAS = 6
MODELOS = {"claude": "claude-haiku-5-5", "openai": "gpt-5-mini", "ollama": ""}
BASES = {"openai": "https://api.openai.com/v1", "ollama": "http://127.0.0.1:11434/v1"}

_whisper = None
_whisper_trava = threading.Lock()


def whisper():
    """O ouvido que mora no PC (480 MB, baixa sozinho na primeira vez). Um só para todo mundo."""
    global _whisper
    with _whisper_trava:
        if _whisper is None:
            from faster_whisper import WhisperModel
            try:
                _whisper = WhisperModel("small", device="cpu", compute_type="int8", local_files_only=True)
            except Exception:  # noqa: BLE001 — ainda não foi baixado
                _whisper = WhisperModel("small", device="cpu", compute_type="int8")
        return _whisper


def transcrever(wav_bytes: bytes) -> str:
    import numpy as np
    m = whisper()
    with wave.open(io.BytesIO(wav_bytes)) as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    partes, _ = m.transcribe(pcm, language="pt", beam_size=1, vad_filter=True)
    return " ".join(p.text.strip() for p in partes).strip()


# ---------------- provedores: (sistema, mensagens, ferramentas) -> (texto, [chamadas]) ----------------
# chamada = {"id", "nome", "args"}; o histórico fica no formato de cada um

class _Claude:
    def __init__(self, chave: str, modelo: str):
        import anthropic
        self.cli = anthropic.Anthropic(api_key=chave, timeout=30, max_retries=1)
        self.modelo = modelo or MODELOS["claude"]
        self.msgs: list[dict] = []

    def comecar(self, historico, texto):
        self.msgs = [{"role": "user" if m["de"] == "eu" else "assistant", "content": m["texto"]} for m in historico]
        while self.msgs and self.msgs[0]["role"] != "user":
            self.msgs.pop(0)
        self.msgs.append({"role": "user", "content": texto})

    def pedir(self, sistema, fs):
        r = self.cli.messages.create(model=self.modelo, max_tokens=1024, system=sistema,
                                     tools=ferramentas.para_anthropic(fs), messages=self.msgs)
        self.msgs.append({"role": "assistant", "content": [b.model_dump() for b in r.content]})
        texto = "".join(b.text for b in r.content if b.type == "text")
        chamadas = [{"id": b.id, "nome": b.name, "args": dict(b.input or {})} for b in r.content if b.type == "tool_use"]
        return texto, chamadas

    def resultados(self, pares):
        self.msgs.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": c["id"], "content": res} for c, res in pares]})


class _OpenAI:
    def __init__(self, chave: str, modelo: str, base: str):
        self.chave, self.modelo, self.base = chave, modelo, base
        self.msgs: list[dict] = []

    def comecar(self, historico, texto):
        self.msgs = [{"role": "user" if m["de"] == "eu" else "assistant", "content": m["texto"]} for m in historico]
        self.msgs.append({"role": "user", "content": texto})

    def pedir(self, sistema, fs):
        import httpx
        cab = {"Authorization": f"Bearer {self.chave}"} if self.chave else {}
        r = httpx.post(self.base + "/chat/completions", headers=cab, timeout=30, json={
            "model": self.modelo, "messages": [{"role": "system", "content": sistema}] + self.msgs,
            "tools": ferramentas.para_openai(fs)})
        if r.status_code >= 400:
            raise RuntimeError(f"{r.status_code}: {r.text[:200]}")
        m = r.json()["choices"][0]["message"]
        self.msgs.append({k: v for k, v in m.items() if k in ("role", "content", "tool_calls")})
        chamadas = []
        for tc in m.get("tool_calls") or []:
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            chamadas.append({"id": tc["id"], "nome": tc["function"]["name"], "args": args})
        return (m.get("content") or ""), chamadas

    def resultados(self, pares):
        for c, res in pares:
            self.msgs.append({"role": "tool", "tool_call_id": c["id"], "content": res})


def _ollama_modelo() -> str:
    import httpx
    ms = [m["name"] for m in httpx.get("http://127.0.0.1:11434/api/tags", timeout=2).json().get("models", [])]
    if not ms:
        raise RuntimeError("O Ollama não tem nenhum modelo baixado.")
    return ms[0]


def criar(provedor: str, chaves: dict, modelo: str = ""):
    if provedor == "claude":
        return _Claude(chaves.get("claude", ""), modelo)
    if provedor == "openai":
        return _OpenAI(chaves.get("openai", ""), modelo or MODELOS["openai"], BASES["openai"])
    if provedor == "ollama":
        return _OpenAI("", modelo or _ollama_modelo(), BASES["ollama"])
    raise RuntimeError(f"Cérebro desconhecido: {provedor}")


def conversar(provedor: str, estado: dict, ativas: set[str], texto: str = "", audio_wav: bytes | None = None,
              microfone=None, ao_consultar=None, ao_agir=None, ao_falar=None, ao_ferramenta=None,
              chaves: dict | None = None, ia=None, parar=None, ao_texto=None, **_) -> dict:
    import aovivo
    if microfone is not None:
        microfone.acabou.wait()
        if not microfone.wav:
            raise aovivo.SemFala()
        audio_wav = microfone.wav
    if audio_wav:
        texto = transcrever(audio_wav)
    if not texto.strip():
        return {"ouvi": "", "resposta": "", "humor": "feliz", "modelo": provedor, "tocou": False}
    if ao_texto and audio_wav:
        ao_texto("eu", texto)
    ia = ia or criar(provedor, chaves or {}, estado.get("cerebro", {}).get("modelo_" + provedor, ""))
    fs = ferramentas.lista(ativas)
    sistema = ferramentas.SISTEMA.format(**cerebro._contexto(estado, ativas))
    ia.comecar(estado.get("conversa", [])[-10:], texto)
    resposta = ""
    for _volta in range(MAX_VOLTAS):
        if parar is not None and parar.is_set():
            raise aovivo.Parou()
        resposta, chamadas = ia.pedir(sistema, fs)
        if not chamadas:
            break
        pares = [(c, ferramentas.despachar(c["nome"], c["args"], ao_consultar, ao_agir, ao_ferramenta)) for c in chamadas]
        ia.resultados(pares)
    else:
        resposta = resposta or "Fiz o que deu, mas precisei parar no meio (muitas etapas seguidas)."
    resposta = " ".join((resposta or "").split())
    if ao_falar and resposta:
        ao_falar(resposta)
    return {"ouvi": texto, "resposta": resposta, "humor": "feliz", "modelo": provedor, "tocou": False}

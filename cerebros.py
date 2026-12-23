# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Qual IA pensa pelo Jarvis, e a reserva quando ela falha.

    cerebros.conversar(estado, ativas, texto=..., microfone=..., ao_consultar=..., ...)

Ordem: o escolhido em Configurações → Gemini ao vivo. Se tudo falhar, o servidor ainda tenta o Gemini por pedido.
Chaves do Claude/ChatGPT ficam em dados/chaves.json (fora do git).
"""
from __future__ import annotations

import json

import aovivo
import cerebro
import dados
import pipeline

ARQ_CHAVES = dados.PASTA / "chaves.json"

CEREBROS = [
    {"id": "gemini_live", "nome": "Gemini ao vivo", "desc": "Grátis. Voz direta, o mais rápido (responde em menos de 1 s).",
     "precisa_chave": False},
    {"id": "claude", "nome": "Claude", "desc": "O mais esperto para pensar e escrever. Pago, pela chave da Anthropic.",
     "precisa_chave": True},
    {"id": "openai", "nome": "ChatGPT", "desc": "Bom em tudo. Pago, pela chave da OpenAI.", "precisa_chave": True},
    {"id": "ollama", "nome": "Llama no PC", "desc": "Grátis e sem internet, roda no seu PC. Mais fraco.",
     "precisa_chave": False},
]


def chaves() -> dict:
    try:
        return json.loads(ARQ_CHAVES.read_text(encoding="utf-8"))
    except Exception:
        return {}


def salvar_gemini(chave: str) -> None:
    """Confere com o Google antes de guardar: chave errada descoberta aqui, não na primeira conversa."""
    k = "".join((chave or "").split())
    if not 20 <= len(k) <= 200:
        raise ValueError("Isso não parece uma chave do Gemini. Copie de novo no site, inteira.")
    import urllib.error
    import urllib.request
    try:
        urllib.request.urlopen(urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                                                      headers={"x-goog-api-key": k}), timeout=12).read()
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            raise ValueError("O Google não aceitou essa chave. Confira se copiou inteira.") from e
    except OSError as e:
        raise ValueError("Sem internet para conferir a chave. Tente de novo.") from e
    arq = dados.PASTA / "chave.txt"
    arq.parent.mkdir(parents=True, exist_ok=True)
    velhas = [l for l in arq.read_text(encoding="utf-8-sig").splitlines() if l.strip() and l.strip() != k] if arq.exists() else []
    arq.write_text("\n".join([k, *velhas]), encoding="utf-8")


def salvar_chaves(novas: dict) -> None:
    if novas.get("gemini"):
        salvar_gemini(novas["gemini"])
    atual = chaves()
    for k in ("claude", "openai"):
        if k in novas:
            v = (novas[k] or "").strip()
            if v:
                atual[k] = v
            else:
                atual.pop(k, None)
    ARQ_CHAVES.parent.mkdir(parents=True, exist_ok=True)
    ARQ_CHAVES.write_text(json.dumps(atual), encoding="utf-8")


def _pronto(cid: str, ks: dict) -> tuple[bool, str]:
    if cid == "gemini_live":
        return (True, "pronto") if cerebro.tem_chave() else (False, "sem chave do Gemini")
    if cid in ("claude", "openai"):
        return (True, "pronto") if ks.get(cid) else (False, "sem chave")
    if cid == "ollama":
        try:
            import recursos
            ol = recursos.mapear()["ias"]["ollama"]
        except Exception:
            ol = {}
        if ol.get("ok") and ol.get("modelos"):
            return True, "pronto"
        return (False, "Ollama desligado") if ol.get("instalado") else (False, "Ollama não instalado")
    return False, "desconhecido"


def estado_lista(principal: str = "") -> list[dict]:
    ks = chaves()
    out = []
    for c in CEREBROS:
        ok, motivo = _pronto(c["id"], ks)
        out.append({**c, "pronto": ok, "motivo": motivo, "em_uso": c["id"] == (principal or "gemini_live"),
                    "chave_salva": bool(ks.get(c["id"])) or (c["id"] == "gemini_live" and cerebro.tem_chave())})
    return out


def ordem(principal: str) -> list[str]:
    principal = principal or "gemini_live"
    return [principal] + (["gemini_live"] if principal != "gemini_live" else [])


def conversar(estado: dict, ativas: set[str], **kw) -> dict:
    ks = chaves()
    ultimo: Exception | None = None
    for cid in ordem(estado.get("cerebro", {}).get("principal", "gemini_live")):
        ok, motivo = _pronto(cid, ks)
        if not ok:
            ultimo = RuntimeError(f"{cid}: {motivo}")
            continue
        try:
            if cid == "gemini_live":
                return aovivo.conversar(estado, ativas, **kw)
            kw2 = {k: v for k, v in kw.items() if k != "tocar"}
            return pipeline.conversar(cid, estado, ativas, chaves=ks, **kw2)
        except (aovivo.SemFala, aovivo._JaFalou, aovivo.Parou, aovivo.SemVoz):
            raise
        except Exception as e:  # noqa: BLE001 — tenta o próximo
            print(f"[cérebro {cid}] {e}")
            ultimo = e
    raise RuntimeError(f"Nenhum cérebro respondeu. {ultimo}")

"""Tudo que o Jarvis Ilha guarda: um JSON só, em dados/estado.json (fora do git).

Gravação atômica (.tmp + replace) e uma trava, porque o servidor responde em
várias threads ao mesmo tempo.
"""
from __future__ import annotations

import copy
import json
import os
import threading
import time
import uuid
from pathlib import Path

PASTA = Path(__file__).resolve().parent / "dados"
ARQ = PASTA / "estado.json"
_trava = threading.RLock()

PADRAO = {
    "perfil": {"nome": "Você", "assistente": "Jarvis", "xp": 0},
    "mascote": {
        "corpo": "#F2F4F7", "visor": "#14161A", "olhos": "#5CE1FF",
        "formato": "redondos", "acessorio": "gorro", "expressao": "repouso",
    },
    "ajustes": {
        "tema": "escuro", "voz": "pt-BR-AntonioNeural", "falar": True,
        "atalho": "ctrl+space", "modo_voz": "apertar", "iniciativa": True, "copiados": True, "cidade": "São Paulo", "volume": 100, "microfone": "",
    },
    "conversar": {"tom": "amigo", "tamanho": "curto", "apelido": "", "regras": "", "usar_memoria": True},
    "cerebro": {"modelo": "auto", "velocidade": "esperto", "principal": "gemini_live"},
    "contas": [],
    "funcoes": {"memoria": True, "tarefas": True, "lembretes": True, "habitos": True, "timers": True,
                "musica": True, "copiados": True, "rotinas": True, "meupc": True, "gravar": True},
    "entalho": {"hora": True, "musica": True, "clique": "abrir", "esconder_tela_cheia": True, "tamanho": "normal"},
    "conexoes_on": {"whatsapp": True, "email": True, "agenda": True, "clima": True, "obsidian": True,
                    "arquivos": True, "pc": True},
    "celular": {"acesso": False},
    "rosto": {"ligado": False},
    "rotinas": [
        {"id": "bomdia", "nome": "Bom dia", "ligada": False, "gatilho": {"tipo": "hora", "hora": "07:30", "dias": [0, 1, 2, 3, 4]},
         "passos": [{"tipo": "resumo_dia"}, {"tipo": "musica", "cmd": "tocar"}], "ultima": ""},
        {"id": "foco", "nome": "Modo foco", "ligada": True, "gatilho": {"tipo": "manual"},
         "passos": [{"tipo": "timer", "minutos": 25}, {"tipo": "falar", "texto": "Foco ligado. Te aviso em 25 minutos."}], "ultima": ""},
    ],
    "conversa": [],
    "tarefas": [],
    "lembretes": [],
    "habitos": [
        {"id": "agua", "nome": "Água", "icone": "gota", "meta": 8, "unidade": "copos", "feitos": {}},
        {"id": "ler", "nome": "Ler", "icone": "livro", "meta": 1, "unidade": "vez", "feitos": {}},
        {"id": "treino", "nome": "Treino", "icone": "raio", "meta": 1, "unidade": "vez", "feitos": {}},
    ],
    "timers": [],
    "memorias": [],
    "copiados": [],
    "gaveta": [],
}

_cache: dict | None = None


def _carregar() -> dict:
    global _cache
    if _cache is None:
        d = copy.deepcopy(PADRAO)
        if ARQ.exists():
            try:
                lido = json.loads(ARQ.read_text(encoding="utf-8-sig"))
                for k, v in lido.items():
                    if isinstance(v, dict) and isinstance(d.get(k), dict):
                        d[k].update(v)
                    else:
                        d[k] = v
            except Exception:
                pass
        _cache = d
    return _cache


def ler() -> dict:
    with _trava:
        return copy.deepcopy(_carregar())


def salvar() -> None:
    with _trava:
        PASTA.mkdir(parents=True, exist_ok=True)
        tmp = ARQ.with_suffix(".tmp")
        tmp.write_text(json.dumps(_carregar(), ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, ARQ)


def mudar(fn):
    """Roda fn(estado) com a trava e grava. Devolve o que fn devolver."""
    with _trava:
        r = fn(_carregar())
        salvar()
        return r


def novo_id() -> str:
    return uuid.uuid4().hex[:10]


def agora() -> float:
    return time.time()


def ganhar_xp(d: dict, pontos: int) -> None:
    d["perfil"]["xp"] = max(0, int(d["perfil"].get("xp", 0)) + pontos)

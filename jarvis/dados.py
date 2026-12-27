# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Tudo que o Jarvis Ilha guarda: um JSON só, estado.json, na pasta que a pessoa escolheu (veja onde.py).

Gravação atômica (.tmp + replace) e uma trava, porque o servidor responde em
várias threads ao mesmo tempo.
"""
from __future__ import annotations

import copy
import json
import os
import threading
import time
import unicodedata
import uuid
from pathlib import Path

import onde

PASTA = onde.DADOS
ARQ = PASTA / "estado.json"
_trava = threading.RLock()

PADRAO = {
    "perfil": {"nome": "Você", "assistente": "Jarvis"},
    "mascote": {
        "corpo": "#F2F4F7", "visor": "#14161A", "olhos": "#5CE1FF",
        "formato": "redondos", "acessorio": "gorro", "expressao": "repouso",
    },
    "ajustes": {
        "tema": "escuro", "voz": "pt-BR-AntonioNeural", "falar": True,
        "atalho": "ctrl+space", "modo_voz": "apertar", "iniciativa": True, "vigia": True, "cidade": "São Paulo", "volume": 100, "microfone": "",
    },
    "obsidian": {"pasta": ""},
    "boas": {"passo": 0, "visto": False},       # boas-vindas da primeira vez
    "conversar": {"tom": "amigo", "tamanho": "curto", "apelido": "", "regras": "", "usar_memoria": True},
    "cerebro": {"modelo": "auto", "velocidade": "esperto", "principal": "gemini_live"},
    "contas": [],
    "entalho": {"ligada": True, "hora": True, "clique": "abrir", "esconder_tela_cheia": True, "tamanho": "normal"},
    "conexoes_on": {"whatsapp": True, "email": True, "agenda": True, "clima": True, "obsidian": True,
                    "arquivos": True, "pc": True, "drive": True, "outlook": True, "casa": True},
    "rosto": {"ligado": False},
    # ao vivo na tela (piloto.py): esconder = janelas que ele nunca vê, separadas por vírgula
    "piloto": {"velocidade": "normal", "voz": True, "microfone": True, "instrucoes": "", "esconder": "", "cor": ""},
    # ligações do WhatsApp: ele atende por você depois de tantos segundos tocando (ligacoes.py)
    "ligacoes": {"ligado": False, "atender": True, "segundos": 20, "instrucoes": ""},
    "rotinas": [
        {"id": "bomdia", "nome": "Bom dia", "ligada": False, "gatilho": {"tipo": "hora", "hora": "07:30", "dias": [0, 1, 2, 3, 4]},
         "passos": [{"tipo": "resumo_dia"}], "ultima": ""},
        {"id": "foco", "nome": "Modo foco", "ligada": True, "gatilho": {"tipo": "manual"},
         "passos": [{"tipo": "lembrete", "texto": "Acabou o foco", "minutos": 25}, {"tipo": "falar", "texto": "Foco ligado. Te aviso em 25 minutos."}], "ultima": ""},
    ],
    "conversa": [],
    "tarefas": [],
    "lembretes": [],
    "memorias": [],
}


def sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn").strip()


def pasta_agente() -> Path | None:
    """A pasta do Jarvis X, um projeto anterior do autor que não foi publicado. Se ele existe neste PC, a Ilha aproveita as
    chaves, o WhatsApp e o rosto dele; em qualquer outro PC isto devolve None e essas partes não aparecem.
    A versão instalada fica em outro lugar: lê o caminho em raiz.txt, que o instalador grava quando acha a antiga."""
    cs = list(Path(__file__).resolve().parents)
    try:
        cs.insert(0, Path((PASTA / "raiz.txt").read_text(encoding="utf-8-sig").strip()))
    except OSError:
        pass
    # o Jarvis X instalado de verdade tem a config E o .venv (um worktree do git não tem nenhum dos dois)
    return next((c for c in cs if (c / "jarvis-x/motor/config/api_keys.json").exists() and (c / "jarvis-x/nucleo/.venv").is_dir()), None)


_cache: dict | None = None
_visto = 0          # data do arquivo quando foi lido: se o outro processo gravou, lê de novo


def _data() -> int:
    try:
        return ARQ.stat().st_mtime_ns
    except OSError:
        return 0


def _ler_ou_recuperar() -> dict:
    """O estado.json. Se ele estragou (faltou luz no meio, disco cheio), guardo o estragado ao lado e volto a última cópia boa:
    antes eu começava do zero e a próxima gravação apagava tudo da pessoa."""
    for i in range(4):
        try:
            d = json.loads(ARQ.read_text(encoding="utf-8-sig"))
            if isinstance(d, dict):
                return d
            break
        except PermissionError:          # o outro processo está trocando o arquivo neste instante
            time.sleep(0.05)
        except ValueError:
            break
    else:
        raise RuntimeError("não consegui abrir o estado.json")
    global _visto
    import copia
    import registro
    ruim = ARQ.with_name(f"estado.estragado-{time.strftime('%Y%m%d-%H%M%S')}.json")
    ARQ.replace(ruim)
    bom = copia.ultimo_bom("estado.json")
    if bom is not None:
        ARQ.write_text(json.dumps(bom, ensure_ascii=False, indent=1), encoding="utf-8")
        _visto = _data()
    registro.anotar("erro", f"estado.json estragou; guardei como {ruim.name} e " + ("voltei a última cópia boa" if bom is not None else "comecei de novo, porque não havia cópia"))
    return bom or {}


def esquecer_cache() -> None:
    global _cache
    with _trava:
        _cache = None


def _carregar() -> dict:
    global _cache, _visto
    if _cache is None or _data() != _visto:
        _visto = _data()
        d = copy.deepcopy(PADRAO)
        if ARQ.exists():
            for k, v in _ler_ou_recuperar().items():
                if isinstance(v, dict) and isinstance(d.get(k), dict):
                    d[k].update(v)
                else:
                    d[k] = v
        for r in d["rotinas"]:       # os timers saíram do app: o passo vira um lembrete com o mesmo tempo
            for p in r.get("passos", []):
                if p.get("tipo") == "timer":
                    p.update(tipo="lembrete", texto="Acabou: " + r.get("nome", "tempo"))
        _cache = d
    return _cache


def ler() -> dict:
    with _trava:
        return copy.deepcopy(_carregar())


def salvar() -> None:
    with _trava:
        PASTA.mkdir(parents=True, exist_ok=True)
        tmp = ARQ.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(_cache if _cache is not None else _carregar(), ensure_ascii=False, indent=1), encoding="utf-8")
        for i in range(6):
            try:
                os.replace(tmp, ARQ)
                break
            except PermissionError:      # o outro processo está lendo neste instante
                if i == 5:
                    raise
                time.sleep(0.05)
        global _visto
        _visto = _data()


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

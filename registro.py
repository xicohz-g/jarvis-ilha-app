# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Registro de tudo o que o Jarvis fez: dados/registro.jsonl, uma linha por acontecimento. Só acrescenta.

    registro.anotar("tarefa_nova", "Site da academia", tarefa="a1b2", origem="celular")
    registro.ultimos(50)  -> lista do mais novo para o mais velho
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import onde

PASTA = onde.DADOS
_trava = threading.Lock()
_ouvintes: list = []   # funções chamadas a cada linha nova (o núcleo publica nos eventos)


def arquivo() -> Path:
    return PASTA / "registro.jsonl"


def anotar(tipo: str, texto: str = "", tarefa: str = "", **extra) -> dict:
    linha = {"ts": round(time.time(), 3), "tipo": tipo, "texto": str(texto)[:2000]}
    if tarefa:
        linha["tarefa"] = tarefa
    linha.update({k: v for k, v in extra.items() if v is not None})
    with _trava:
        PASTA.mkdir(parents=True, exist_ok=True)
        with arquivo().open("a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    for fn in list(_ouvintes):
        try:
            fn(linha)
        except Exception:
            pass
    return linha


def ultimos(n: int = 100, tarefa: str = "") -> list[dict]:
    try:
        linhas = arquivo().read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    out = []
    for l in reversed(linhas):
        try:
            d = json.loads(l)
        except Exception:
            continue
        if tarefa and d.get("tarefa") != tarefa:
            continue
        out.append(d)
        if len(out) >= n:
            break
    return out

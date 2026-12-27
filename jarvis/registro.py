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
MAX = 4 * 2**20            # passou disto, o arquivo vira registro.1.jsonl e começa outro (ficam os 3 últimos)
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
        _girar()
        with arquivo().open("a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    for fn in list(_ouvintes):
        try:
            fn(linha)
        except Exception:
            pass
    return linha


def _velho(i: int) -> Path:
    return PASTA / f"registro.{i}.jsonl"


def _girar() -> None:
    try:
        if arquivo().stat().st_size < MAX:
            return
        for i in (2, 1):
            if _velho(i).exists():
                _velho(i).replace(_velho(i + 1))
        arquivo().replace(_velho(1))
    except OSError:              # o outro processo está escrevendo agora: gira na próxima linha
        pass


def _de_tras(arq: Path):
    """As linhas da última para a primeira, sem ler o arquivo inteiro."""
    try:
        with arq.open("rb") as f:
            pos, resto = f.seek(0, 2), b""
            while pos:
                n = min(65536, pos)
                pos -= n
                f.seek(pos)
                linhas = (f.read(n) + resto).split(b"\n")
                resto = linhas[0]
                yield from reversed(linhas[1:])
            yield resto
    except OSError:
        return


def ultimos(n: int = 100, tarefa: str = "") -> list[dict]:
    out = []
    for l in (l for a in (arquivo(), _velho(1), _velho(2), _velho(3)) for l in _de_tras(a)):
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

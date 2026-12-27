# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Fila de tarefas e aprovações do Jarvis, em SQLite (dados/fila.db). Sobrevive a reinício do PC.

Estados da tarefa:
  nova → perguntando → aguardando_sim → na_fila → rodando ⇄ esperando_resposta → pronta | falhou | cancelada
Estados da aprovação: pendente → sim | nao | expirou
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path

import onde

PASTA = onde.DADOS
ABERTOS = ("nova", "perguntando", "aguardando_sim", "na_fila", "rodando", "esperando_resposta")
FINAIS = ("pronta", "falhou", "cancelada")
_JSON = ("perguntas", "respostas", "entrega", "habilidades", "todos", "suposicoes", "anexos", "depende")
_trava = threading.RLock()
_con: sqlite3.Connection | None = None
_con_arq: Path | None = None

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS tarefas (
  id TEXT PRIMARY KEY, criada REAL, atualizada REAL, origem TEXT, ideia TEXT, titulo TEXT, pasta TEXT,
  estado TEXT, prompt TEXT, perguntas TEXT, respostas TEXT, habilidades TEXT, sessao TEXT, iniciada INTEGER DEFAULT 0,
  progresso INTEGER DEFAULT 0, passo TEXT, todos TEXT, resultado TEXT, pergunta_claude TEXT, entrega TEXT,
  custo REAL DEFAULT 0, erro TEXT, tentativas INTEGER DEFAULT 0, pid INTEGER DEFAULT 0, proximo TEXT,
  suposicoes TEXT, por TEXT, lembrado REAL DEFAULT 0, quem TEXT DEFAULT 'claude_code', anexos TEXT,
  projeto TEXT DEFAULT '', depende TEXT, limite_min REAL DEFAULT 0, limite_usd REAL DEFAULT 0, comecou REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS aprovacoes (
  id TEXT PRIMARY KEY, tarefa TEXT, tipo TEXT, titulo TEXT, detalhe TEXT, estado TEXT, resposta TEXT,
  criada REAL, respondida REAL, lembrado REAL DEFAULT 0
);
"""


def arquivo() -> Path:
    return PASTA / "fila.db"


def _db() -> sqlite3.Connection:
    global _con, _con_arq
    if _con is None or _con_arq != arquivo():
        PASTA.mkdir(parents=True, exist_ok=True)
        _con = sqlite3.connect(arquivo(), check_same_thread=False, timeout=10)
        _con.row_factory = sqlite3.Row
        _con.execute("PRAGMA journal_mode=WAL")
        _con.executescript(_ESQUEMA)
        tem = {r[1] for r in _con.execute("PRAGMA table_info(tarefas)")}
        for col, tipo in (("quem", "TEXT DEFAULT 'claude_code'"), ("anexos", "TEXT"), ("projeto", "TEXT DEFAULT ''"), ("depende", "TEXT"),
                          ("limite_min", "REAL DEFAULT 0"), ("limite_usd", "REAL DEFAULT 0"), ("comecou", "REAL DEFAULT 0")):   # bancos mais antigos
            if col not in tem:
                _con.execute(f"ALTER TABLE tarefas ADD COLUMN {col} {tipo}")
        _con.commit()
        _con_arq = arquivo()
    return _con


def fechar() -> None:
    global _con, _con_arq
    with _trava:
        if _con is not None:
            _con.close()
        _con, _con_arq = None, None


def _dict(r: sqlite3.Row | None) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in _JSON:
        if k in d:
            try:
                d[k] = json.loads(d[k]) if d[k] else ([] if k != "entrega" else {})
            except Exception:
                d[k] = [] if k != "entrega" else {}
    return d


def _valor(k: str, v):
    return json.dumps(v, ensure_ascii=False) if k in _JSON else v


# ---------------- tarefas ----------------
def criar(ideia: str, origem: str = "pc", pasta: str = "", quem: str = "jarvis",
          anexos: list[str] | None = None) -> dict:
    agora = time.time()
    tid = uuid.uuid4().hex[:8]
    with _trava:
        _db().execute("INSERT INTO tarefas (id, criada, atualizada, origem, ideia, titulo, pasta, estado, perguntas, "
                      "respostas, habilidades, todos, entrega, quem, anexos) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (tid, agora, agora, origem, ideia, ideia[:60], pasta, "nova", "[]", "[]", "[]", "[]", "{}", quem, _valor("anexos", anexos or [])))
        _db().commit()
    return pegar(tid)


def pegar(tid: str) -> dict | None:
    with _trava:
        return _dict(_db().execute("SELECT * FROM tarefas WHERE id=?", (tid,)).fetchone())


def mudar(tid: str, **campos) -> dict | None:
    if not campos:
        return pegar(tid)
    campos["atualizada"] = time.time()
    sets = ", ".join(f"{k}=?" for k in campos)
    with _trava:
        _db().execute(f"UPDATE tarefas SET {sets} WHERE id=?", [_valor(k, v) for k, v in campos.items()] + [tid])
        _db().commit()
    return pegar(tid)


def listar(estados: tuple[str, ...] | None = None, limite: int = 50) -> list[dict]:
    with _trava:
        if estados:
            q = f"SELECT * FROM tarefas WHERE estado IN ({','.join('?' * len(estados))}) ORDER BY criada DESC LIMIT ?"
            rs = _db().execute(q, (*estados, limite)).fetchall()
        else:
            rs = _db().execute("SELECT * FROM tarefas ORDER BY criada DESC LIMIT ?", (limite,)).fetchall()
    return [_dict(r) for r in rs]


def espera_de(t: dict) -> list[dict]:
    """Os trabalhos de que este depende e que ainda não deram certo."""
    return [x for x in (pegar(i) for i in t.get("depende") or []) if x and x["estado"] != "pronta"]


def do_projeto(nome: str) -> list[dict]:
    with _trava:
        return [_dict(r) for r in _db().execute("SELECT * FROM tarefas WHERE projeto=? AND projeto!='' ORDER BY criada, rowid", (nome,)).fetchall()]


def proxima_na_fila(maos: bool | None = None) -> dict | None:
    """maos=True: só as que o próprio Jarvis faz (PC e outras IAs); False: só as do Claude Code; None: qualquer uma."""
    filtro = {None: "", True: " AND quem!='claude_code'", False: " AND quem='claude_code'"}[maos]
    with _trava:
        rs = [_dict(r) for r in _db().execute(f"SELECT * FROM tarefas WHERE estado='na_fila'{filtro} ORDER BY criada LIMIT 200").fetchall()]
    return next((t for t in rs if not espera_de(t)), None)


def rodando() -> list[dict]:
    return listar(("rodando",))


def recuperar_apos_reinicio() -> list[dict]:
    """O núcleo caiu ou o PC reiniciou: o que estava rodando volta para a fila (a sessão fica guardada para retomar)."""
    voltas = listar(("rodando",))
    for t in voltas:
        mudar(t["id"], estado="na_fila", passo="Retomando depois de reiniciar", pid=0)
    return voltas


# ---------------- aprovações ----------------
def pedir_aprovacao(tarefa: str, tipo: str, titulo: str, detalhe: str = "") -> dict:
    aid = uuid.uuid4().hex[:8]
    with _trava:
        _db().execute("INSERT INTO aprovacoes (id, tarefa, tipo, titulo, detalhe, estado, criada) VALUES (?,?,?,?,?,?,?)",
                      (aid, tarefa, tipo, titulo[:300], detalhe[:3000], "pendente", time.time()))
        _db().commit()
    return aprovacao(aid)


def aprovacao(aid: str) -> dict | None:
    with _trava:
        r = _db().execute("SELECT * FROM aprovacoes WHERE id=?", (aid,)).fetchone()
    return dict(r) if r else None


def responder_aprovacao(aid: str, sim: bool, resposta: str = "") -> dict | None:
    with _trava:
        a = aprovacao(aid)
        if not a or a["estado"] != "pendente":
            return a
        _db().execute("UPDATE aprovacoes SET estado=?, resposta=?, respondida=? WHERE id=?",
                      ("sim" if sim else "nao", resposta[:2000], time.time(), aid))
        _db().commit()
    return aprovacao(aid)


def expirar(aid: str) -> None:
    with _trava:
        _db().execute("UPDATE aprovacoes SET estado='expirou', respondida=? WHERE id=? AND estado='pendente'",
                      (time.time(), aid))
        _db().commit()


def marcar_lembrado(aid: str) -> None:
    with _trava:
        _db().execute("UPDATE aprovacoes SET lembrado=? WHERE id=?", (time.time(), aid))
        _db().commit()


def aprovacoes_pendentes(tarefa: str = "") -> list[dict]:
    with _trava:
        if tarefa:
            rs = _db().execute("SELECT * FROM aprovacoes WHERE estado='pendente' AND tarefa=? ORDER BY criada",
                               (tarefa,)).fetchall()
        else:
            rs = _db().execute("SELECT * FROM aprovacoes WHERE estado='pendente' ORDER BY criada").fetchall()
    return [dict(r) for r in rs]

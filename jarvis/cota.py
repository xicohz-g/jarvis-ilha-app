# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Quanto do Gemini grátis já foi usado hoje, quem está descansando e as respostas que dá para repetir sem gastar.

    cota.livre(chave, modelo)            -> este modelo pode ser chamado agora?
    cota.usou(chave, modelo, resposta)   -> conta o pedido e os tokens
    cota.falhou(chave, modelo, erro)     -> segundos de descanso (o tempo que o próprio Google pediu, quando ele diz)
    cota.lembrar(texto, segundos, fn)    -> mesma pergunta, mesma resposta: não chama a IA de novo
    cota.hoje()                          -> para a tela e para o Jarvis falar

Fica em dados/uso.db e vale para os dois processos (ilha e núcleo): fechar o Jarvis não apaga o descanso. O limite do plano
grátis muda e depende da conta, então eu não invento um número: aprendo quando o Google diz qual é.
A chave nunca é gravada, só os 6 últimos caracteres, para saber qual delas acabou.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
from contextlib import contextmanager

import dados

PASTA = None                  # os testes trocam; fora deles é a pasta dos dados
_trava = threading.RLock()
_prontos: set[str] = set()
_ESQUEMA = """
CREATE TABLE IF NOT EXISTS uso (dia TEXT, modelo TEXT, chave TEXT, pedidos INTEGER DEFAULT 0, entrada INTEGER DEFAULT 0,
  saida INTEGER DEFAULT 0, falhas INTEGER DEFAULT 0, PRIMARY KEY (dia, modelo, chave));
CREATE TABLE IF NOT EXISTS descanso (slot TEXT PRIMARY KEY, ate REAL, motivo TEXT);
CREATE TABLE IF NOT EXISTS limite (modelo TEXT PRIMARY KEY, valor INTEGER, visto REAL);
CREATE TABLE IF NOT EXISTS resposta (id TEXT PRIMARY KEY, texto TEXT, ate REAL);
"""


@contextmanager
def _db():
    arq = (PASTA or dados.PASTA) / "uso.db"
    with _trava:
        arq.parent.mkdir(parents=True, exist_ok=True)
        novo = str(arq) not in _prontos or not arq.exists()
        c = sqlite3.connect(arq, timeout=5)
        try:
            if novo:
                c.executescript(_ESQUEMA)
                _prontos.add(str(arq))
            yield c
            c.commit()
        finally:
            c.close()


def slot(chave: str, modelo: str) -> str:
    return chave[-6:] + modelo.split("/")[-1]


def dia(t: float | None = None) -> str:
    """O dia da cota vira à meia-noite da Califórnia (conto UTC-8; no horário de verão de lá, erra por uma hora)."""
    return time.strftime("%Y-%m-%d", time.gmtime((t or time.time()) - 8 * 3600))


def ate_virar(t: float | None = None) -> float:
    t = t or time.time()
    return 86400 - (t - 8 * 3600) % 86400


def ate(chave: str, modelo: str) -> float:
    try:
        with _db() as c:
            r = c.execute("SELECT ate FROM descanso WHERE slot=?", (slot(chave, modelo),)).fetchone()
        return r[0] if r else 0.0
    except sqlite3.Error:
        return 0.0          # sem o contador o Jarvis continua falando


def livre(chave: str, modelo: str) -> bool:
    return ate(chave, modelo) <= time.time()


def usou(chave: str, modelo: str, resposta=None, entrada: int = 0, saida: int = 0) -> None:
    m = getattr(resposta, "usage_metadata", None)
    if m is not None:
        entrada, saida = getattr(m, "prompt_token_count", 0) or 0, getattr(m, "candidates_token_count", None) or getattr(m, "response_token_count", None) or 0
    _somar(chave, modelo, 1, int(entrada or 0), int(saida or 0), 0)


def somar_tokens(chave: str, modelo: str, entrada: int, saida: int) -> None:
    """A voz ao vivo só diz quanto gastou no fim; o pedido já foi contado quando a ligação abriu."""
    if entrada or saida:
        _somar(chave, modelo, 0, entrada, saida, 0)


def _somar(chave: str, modelo: str, pedidos: int, entrada: int, saida: int, falhas: int) -> None:
    try:
        with _db() as c:
            c.execute("INSERT INTO uso VALUES (?,?,?,?,?,?,?) ON CONFLICT(dia, modelo, chave) DO UPDATE SET pedidos=pedidos+excluded.pedidos, "
                      "entrada=entrada+excluded.entrada, saida=saida+excluded.saida, falhas=falhas+excluded.falhas",
                      (dia(), modelo.split("/")[-1], chave[-6:], pedidos, entrada, saida, falhas))
    except sqlite3.Error:
        pass


def _entender(erro: str) -> tuple[float, str, int]:
    """(segundos de descanso, motivo, limite do dia que o Google contou)"""
    b = erro.lower()
    if "429" in erro or "quota" in b or "resource_exhausted" in b:
        por_dia = re.search(r"per ?day|requestsperday|daily", b)
        n = re.search(r"quota_?value['\": ]+(\d+)", b) or re.search(r"limit: (\d+)", b)
        if por_dia:
            return ate_virar(), "cota do dia", int(n[1]) if n else 0
        s = re.search(r"retry_?delay['\": {]+(?:seconds['\": ]+)?(\d+)", b) or re.search(r"retry in (\d+)", b)
        return min(3600.0, float(s[1]) + 2) if s else 120.0, "muitos pedidos seguidos", 0
    if "404" in erro or "not found" in b or "not supported" in b:
        return 6 * 3600.0, "não existe mais", 0
    if "free tier" in b or "billing" in b:
        return 1800.0, "fora do plano grátis", 0
    if "api key" in b and ("invalid" in b or "expired" in b or "not valid" in b):
        return 6 * 3600.0, "chave recusada", 0
    if re.search(r"50[0234]", erro) or "unavailable" in b or "overloaded" in b:
        return 90.0, "fora do ar", 0
    return 45.0, "falhou", 0


def falhou(chave: str, modelo: str, erro) -> float:
    seg, motivo, lim = _entender(str(erro))
    _somar(chave, modelo, 0, 0, 0, 1)
    descansar(chave, modelo, seg, motivo)
    if lim:
        try:
            with _db() as c:
                c.execute("INSERT OR REPLACE INTO limite VALUES (?,?,?)", (modelo.split("/")[-1], lim, time.time()))
        except sqlite3.Error:
            pass
    return seg


def descansar(chave: str, modelo: str, segundos: float, motivo: str = "lento") -> None:
    try:
        with _db() as c:        # nunca encurta um descanso maior que já valia
            c.execute("INSERT INTO descanso VALUES (?,?,?) ON CONFLICT(slot) DO UPDATE SET motivo=CASE WHEN excluded.ate>ate THEN excluded.motivo ELSE motivo END, "
                      "ate=MAX(ate, excluded.ate)", (slot(chave, modelo), time.time() + segundos, motivo))
    except sqlite3.Error:
        pass


def lembrar(texto: str, segundos: float, fn, vale=lambda r: bool(r)):
    """Só para pergunta que não depende da hora nem de dado da pessoa que muda. `vale` diz se a resposta presta para guardar."""
    k = hashlib.sha256(texto.encode("utf-8")).hexdigest()
    try:
        with _db() as c:
            r = c.execute("SELECT texto FROM resposta WHERE id=? AND ate>?", (k, time.time())).fetchone()
        if r:
            return json.loads(r[0])
    except (sqlite3.Error, ValueError):
        pass
    v = fn()
    if vale(v):
        try:
            with _db() as c:
                c.execute("DELETE FROM resposta WHERE ate<?", (time.time(),))
                c.execute("INSERT OR REPLACE INTO resposta VALUES (?,?,?)", (k, json.dumps(v, ensure_ascii=False), time.time() + segundos))
        except (sqlite3.Error, TypeError):
            pass
    return v


def folga() -> bool:
    """Dá para gastar com o que não é urgente (resumir conversa)? Não, se algum modelo já esgotou o dia."""
    try:
        with _db() as c:
            return not c.execute("SELECT 1 FROM descanso WHERE ate>? AND motivo='cota do dia'", (time.time(),)).fetchone()
    except sqlite3.Error:
        return False


def hoje() -> dict:
    try:
        with _db() as c:
            us = c.execute("SELECT modelo, SUM(pedidos), SUM(entrada), SUM(saida), SUM(falhas) FROM uso WHERE dia=? GROUP BY modelo ORDER BY 2 DESC", (dia(),)).fetchall()
            ds = c.execute("SELECT slot, ate, motivo FROM descanso WHERE ate>? ORDER BY ate", (time.time(),)).fetchall()
            ls = dict(c.execute("SELECT modelo, valor FROM limite").fetchall())
    except sqlite3.Error:
        us, ds, ls = [], [], {}
    return {"pedidos": sum(u[1] for u in us), "tokens": sum(u[2] + u[3] for u in us), "vira": time.time() + ate_virar(),
            "modelos": [{"modelo": m, "pedidos": p, "tokens": e + s, "falhas": f, "limite": ls.get(m, 0)} for m, p, e, s, f in us],
            "descansando": [{"modelo": s[6:], "chave": s[:6][-4:], "ate": a, "motivo": m} for s, a, m in ds]}


def texto() -> str:
    h = hoje()
    t = f"Hoje foram {h['pedidos']} pedidos ao Gemini grátis"
    t += " (" + ", ".join(f"{m['modelo']} {m['pedidos']}" + (f" de {m['limite']}" if m["limite"] else "") for m in h["modelos"][:5]) + ")." if h["modelos"] else "."
    fim = [d for d in h["descansando"] if d["motivo"] == "cota do dia"]
    if fim:
        t += f" Acabou por hoje em: {', '.join(sorted({d['modelo'] for d in fim}))}; volta às {time.strftime('%H:%M', time.localtime(h['vira']))}."
    return t

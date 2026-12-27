# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""A memória do Jarvis, separada por assunto, em dados/memoria.db.

    memoria.guardar("A mãe dele se chama Ana", "pessoal")
    memoria.procurar("que dia é o aniversário da minha mãe")   -> só o que tem a ver com a pergunta
    memoria.contexto("...")                                    -> o pedaço que vai para a IA (com tamanho limitado)
    memoria.trabalho(tarefa, ok, texto)                        -> histórico, erros e soluções entram sozinhos

Áreas: pessoal, preferencias, projetos, decisoes, procedimentos, erros, historico, operacional.
As notas do Obsidian (notas.py) continuam à parte: lá é o que a pessoa escreve, aqui é o que o Jarvis aprendeu.
Senha não entra aqui, porque daqui sai texto para a IA. Senha é no Cofre.
"""
from __future__ import annotations

import math
import re
import sqlite3
import threading
import time
from collections import Counter
from contextlib import contextmanager

import dados
import notas

AREAS = {"pessoal": "Sobre você", "preferencias": "Do que você gosta", "projetos": "Projetos", "decisoes": "Decisões",
         "procedimentos": "Como fazer", "erros": "Erros e soluções", "historico": "Trabalhos feitos", "operacional": "Seu PC e o Jarvis"}
_DE_GRUPO = {"pessoas": "pessoal", "gostos": "preferencias", "trabalho": "projetos", "saude": "pessoal", "outras": "pessoal"}
_MAX = {"historico": 1500, "erros": 400, "procedimentos": 300, "operacional": 200}
_SEGREDO = re.compile(r"\b(senha|password|pin|token|cvv|chave (pix|da api|de api)|api[ _-]?key|codigo de seguranca)\b[^.\n]{0,24}?((:|=|\bé\b|\beh\b|\bis\b)\s*\S{3,}|\be\s+\S*\d\S*)"
                      r"|\b(sk-|ghp_|AIza)[\w-]{12,}|\b(?:\d[ -]?){15,16}\b")
_trava = threading.RLock()
_prontos: set[str] = set()
_ESQUEMA = """
CREATE TABLE IF NOT EXISTS itens (id TEXT PRIMARY KEY, area TEXT, grupo TEXT, texto TEXT, detalhe TEXT, projeto TEXT, origem TEXT,
  criada REAL, usada REAL, vezes INTEGER DEFAULT 0, chave TEXT);
CREATE INDEX IF NOT EXISTS por_area ON itens(area, criada);
"""


@contextmanager
def _db():
    arq = dados.PASTA / "memoria.db"
    with _trava:
        arq.parent.mkdir(parents=True, exist_ok=True)
        novo = str(arq) not in _prontos or not arq.exists()
        c = sqlite3.connect(arq, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            if novo:
                c.executescript(_ESQUEMA)
                _prontos.add(str(arq))
            yield c
            c.commit()
        finally:
            c.close()


def _trazer_antigas() -> None:
    """A lista única que ficava no estado.json passa para cá uma vez, com os mesmos ids."""
    velhas = dados.ler().get("memorias") or []
    if not velhas:
        return
    with _trava:
        with _db() as c:
            for m in velhas:
                g = m.get("grupo") or "outras"
                c.execute("INSERT OR IGNORE INTO itens VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                          (m.get("id") or dados.novo_id(), _DE_GRUPO.get(g, "pessoal"), g, m["texto"], "", "", "conversa", m.get("t") or time.time(), 0, 0, _norma(m["texto"])))
            ids = {r[0] for r in c.execute("SELECT id FROM itens")}
        dados.mudar(lambda d: d.__setitem__("memorias", [m for m in d["memorias"] if m.get("id") not in ids]))


def _norma(t: str) -> str:
    return " ".join(re.findall(r"\w+", notas.limpo(t)))


def area_de(nome: str) -> str:
    n = notas.limpo(nome or "").strip()
    return n if n in AREAS else _DE_GRUPO.get(n, "pessoal")


def tem_segredo(texto: str) -> bool:
    return bool(_SEGREDO.search(texto) or _SEGREDO.search(texto.lower().replace("ó", "o")))


def guardar(texto: str, area: str = "pessoal", detalhe: str = "", projeto: str = "", origem: str = "conversa") -> str:
    texto = " ".join((texto or "").split())[:600]
    if not texto:
        raise ValueError("faltou dizer o que guardar")
    if tem_segredo(texto) or tem_segredo(detalhe):
        raise ValueError("isso parece uma senha ou número secreto; guarde no Cofre, onde nenhuma IA vê")
    grupo, area = (area if area in _DE_GRUPO else ""), area_de(area)
    _trazer_antigas()
    with _db() as c:
        k = _norma(texto)
        r = c.execute("SELECT id FROM itens WHERE area=? AND chave=?", (area, k)).fetchone()
        if r:
            c.execute("UPDATE itens SET detalhe=CASE WHEN ?!='' THEN ? ELSE detalhe END, criada=?, vezes=vezes+1 WHERE id=?", (detalhe, detalhe[:3000], time.time(), r["id"]))
            return r["id"]
        i = dados.novo_id()
        c.execute("INSERT INTO itens VALUES (?,?,?,?,?,?,?,?,?,?,?)", (i, area, grupo, texto, detalhe[:3000], projeto[:80], origem, time.time(), 0, 0, k))
        if area in _MAX:
            c.execute("DELETE FROM itens WHERE area=? AND id NOT IN (SELECT id FROM itens WHERE area=? ORDER BY criada DESC LIMIT ?)", (area, area, _MAX[area]))
        return i


def apagar(ident: str) -> bool:
    _trazer_antigas()
    with _db() as c:
        return c.execute("DELETE FROM itens WHERE id=?", (ident,)).rowcount > 0


def mudar(ident: str, texto: str = "", area: str = "") -> bool:
    if texto and tem_segredo(texto):
        raise ValueError("isso parece uma senha; guarde no Cofre")
    with _db() as c:
        r = c.execute("SELECT * FROM itens WHERE id=?", (ident,)).fetchone()
        if not r:
            return False
        texto = " ".join(texto.split())[:600] or r["texto"]
        c.execute("UPDATE itens SET texto=?, chave=?, area=? WHERE id=?", (texto, _norma(texto), area_de(area) if area else r["area"], ident))
    return True


def listar(areas=None, limite: int = 3000) -> list[dict]:
    """Da mais velha para a mais nova, no formato que a tela já conhece."""
    _trazer_antigas()
    with _db() as c:
        q = f"WHERE area IN ({','.join('?' * len(areas))})" if areas else ""
        rs = c.execute(f"SELECT * FROM itens {q} ORDER BY criada DESC, rowid DESC LIMIT ?", (*(areas or ()), limite)).fetchall()
    return [{"id": r["id"], "texto": r["texto"], "detalhe": r["detalhe"], "area": r["area"], "grupo": r["grupo"], "projeto": r["projeto"], "t": r["criada"]} for r in reversed(rs)]


def contar() -> dict[str, int]:
    _trazer_antigas()
    with _db() as c:
        tem = dict(c.execute("SELECT area, COUNT(*) FROM itens GROUP BY area").fetchall())
    return {a: tem.get(a, 0) for a in AREAS}


def procurar(pergunta: str, maximo: int = 8, areas=None, marcar: bool = True) -> list[dict]:
    """Pontua pelas palavras em comum (com sinônimos, sem acento); palavra rara vale mais; o mais novo desempata."""
    itens = listar(areas)
    sacos = [set(notas.palavras(f"{m['texto']} {m['projeto']}")) for m in itens]
    fundos = [set(notas.palavras(m["detalhe"][:1500])) if m["detalhe"] else set() for m in itens]
    n = len(itens)
    df = Counter(p for s, f in zip(sacos, fundos) for p in s | f)
    termos = notas._termos(pergunta, df)
    agora, out = time.time(), []
    for m, s, f in zip(itens, sacos, fundos):
        p = sum(w * math.log(1 + n / (1 + df[t])) * (1.0 if t in s else 0.35) for t, w in termos.items() if t in s or t in f)
        if p > 0:
            out.append((p * (1 + 0.15 * math.exp(-(agora - m["t"]) / (90 * 86400))), m))
    if not out:
        return []
    out.sort(key=lambda x: -x[0])
    achados = [m for p, m in out[:maximo] if p >= out[0][0] * 0.3]
    if achados and marcar:
        with _db() as c:
            c.executemany("UPDATE itens SET usada=?, vezes=vezes+1 WHERE id=?", [(agora, m["id"]) for m in achados])
    return achados


def _linha(m: dict, longo: bool = False) -> str:
    d = m["detalhe"].strip()
    return m["texto"] + (f" ({d[:900 if longo else 160]})" if d else "")


def contexto(pergunta: str = "", limite: int = 2600) -> str:
    """O que vai em toda conversa: o que tem a ver com a pergunta, os gostos e o que há de mais novo dele. O resto ele consulta."""
    escolhidos, vistos, gasto = [], set(), 0

    def por(ms):
        nonlocal gasto
        for m in ms:
            t = _linha(m)
            if m["id"] in vistos or gasto + len(t) > limite:
                continue
            vistos.add(m["id"])
            escolhidos.append(t)
            gasto += len(t) + 2
    if pergunta:
        por(procurar(pergunta, 8))
    por(listar(("preferencias",))[::-1][:20])
    por(listar(("pessoal", "decisoes", "projetos"))[::-1][:45])
    n = contar()
    resto = sum(n.values()) - len(escolhidos)
    if not escolhidos and resto <= 0:
        return "nada ainda"
    return "; ".join(escolhidos) + (f". Tem mais {resto} coisas guardadas ({', '.join(f'{AREAS[a].lower()}: {q}' for a, q in n.items() if q)}): consultar fonte=memoria" if resto > 0 else "")


def responder(pergunta: str) -> str:
    """Para o cérebro, quando ele consulta a memória."""
    ms = procurar(pergunta, 10)
    if not ms:
        return f"Não tenho nada guardado sobre “{pergunta[:80]}”. Procure também em fonte=obsidian."
    return "\n".join(f"[{AREAS[m['area']]}, {time.strftime('%d/%m/%Y', time.localtime(m['t']))}] {_linha(m, True)}" for m in ms)


# ---------------- o que entra sozinho ----------------
def _curto(t: str, n: int = 90) -> str:
    t = " ".join((t or "").split())
    return t if len(t) <= n else t[:n - 1].rsplit(" ", 1)[0] + "…"


def trabalho(t: dict, ok: bool, texto: str = "", passos: str = "") -> None:
    """Acabou um trabalho: vira histórico; se falhou, vira erro; se antes tinha falhado, a solução entra no mesmo erro."""
    try:
        quem = {"claude_code": "Claude Code", "pc": "mãos no PC", "jarvis": "mim, com o Gemini"}.get(t.get("quem"), t.get("quem") or "")
        proj, erro = t.get("projeto") or "", f"{_curto(t.get('titulo') or t.get('ideia', ''))}: "
        if not ok:
            _guardar_calado(erro + _curto(texto, 200), "erros", f"feito por {quem}", proj)
            return
        with _db() as c:
            r = c.execute("SELECT id, detalhe FROM itens WHERE area='erros' AND texto LIKE ? ESCAPE '\\' ORDER BY criada DESC", (_like(erro) + "%",)).fetchone()
        if r and "Resolvido" not in r["detalhe"]:
            with _db() as c:
                c.execute("UPDATE itens SET detalhe=? WHERE id=?", (f"Resolvido: {_curto(texto, 400)}", r["id"]))
        _guardar_calado(erro + _curto(texto, 240), "historico", " ".join(x for x in (f"feito por {quem}.", f"Pasta: {t['pasta']}" if t.get("pasta") else "") if x), proj)
        if passos:
            _guardar_calado("Como fiz: " + _curto(t.get("ideia", ""), 160), "procedimentos", passos, proj)
    except Exception as e:  # noqa: BLE001 — lembrar é um extra: nunca derruba o trabalho
        import registro
        registro.anotar("erro", f"memória: {e}")


def _like(t: str) -> str:
    return t.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _guardar_calado(texto: str, area: str, detalhe: str = "", projeto: str = "") -> None:
    if tem_segredo(detalhe):
        detalhe = ""
    if not tem_segredo(texto):
        guardar(texto, area, detalhe, projeto, "sozinho")


def para_trabalho(ideia: str) -> str:
    """O que já aprendi que ajuda este trabalho: decisões, projetos parecidos, como fazer e erros já resolvidos."""
    ms = procurar(ideia, 6, ("projetos", "decisoes", "procedimentos", "erros", "historico"), marcar=False)
    return "\n".join(f"- [{AREAS[m['area']]}] {_linha(m, True)[:500]}" for m in ms)


def como_fazer(ideia: str) -> str:
    return "\n".join(f"- {_linha(m, True)}" for m in procurar(ideia, 2, ("procedimentos",)))[:1600]

# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Tarefas que se repetem: "todo dia útil às 8 abre o e-mail, põe o volume em 30 e me diz o tempo".

    montar({"nome": "Trabalho", "hora": "08:00", "dias": "dias úteis", "passos": "abrir: gmail\\npc: volume 30\\nclima"})
    conferir(rotina)      -> a mesma rotina só com o que é seguro rodar sozinho, sem ninguém olhando
    na_hora(rotina, agora, ultima_vez)   -> está na hora de rodar?

Uma rotina roda sem a pessoa por perto, então aqui só entra o que não manda, não paga, não publica e não apaga. Trabalho para o
Claude Code pode: ele pede o sim quando precisar.
"""
from __future__ import annotations

import re
import time
from datetime import datetime

import celular_mao
import dados
import rapido

PC = rapido.SEGURAS | {"organizar_pasta", "configuracao", "tema"}
SEM_NADA = {"resumo_dia", "clima"}
PEDE = {"falar": "texto", "abrir": "alvo", "lembrete": "texto", "trabalho": "texto"}
_DIAS = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")
_CEL = celular_mao.SIMPLES - {"achar", "bateria"}


def dias_de(t: str) -> list[int]:
    t = rapido.limpo(str(t or ""))
    if not t or "todo" in t or "diari" in t:
        return list(range(7))
    if "uteis" in t or "util" in t or "semana" in t and "fim" not in t:
        return [0, 1, 2, 3, 4]
    if "fim" in t or "fins" in t:
        return [5, 6]
    out = [i for i, d in enumerate(_DIAS) if re.search(rf"\b{d}", t)]
    if not out:
        raise ValueError("não entendi os dias; diga todo dia, dias úteis, fim de semana ou os nomes dos dias")
    return out


def _passo(p: dict) -> dict:
    t = str(p.get("tipo") or "")
    if t in SEM_NADA:
        return {"tipo": t}
    if t in PEDE:
        v = str(p.get(PEDE[t]) or "").strip()[:600]
        if not v:
            raise ValueError(f"faltou o que {t}")
        return {"tipo": t, PEDE[t]: v, **({"minutos": max(1, int(float(p.get("minutos") or 30)))} if t == "lembrete" else {})}
    if t == "musica":
        return {"tipo": t, "cmd": p.get("cmd") if p.get("cmd") in ("tocar", "pausar", "proxima", "anterior") else "tocar"}
    if t in ("pc", "celular"):
        if p.get("acao") not in (PC if t == "pc" else _CEL):
            raise ValueError(f"“{p.get('acao')}” não roda sozinho numa rotina")
        return {"tipo": t, **{k: str(p[k])[:200] for k in ("acao", "alvo", "valor", "tela") if p.get(k) not in (None, "")}}
    if t == "minha":
        import extensoes
        f = extensoes.pegar(extensoes.PREFIXO + str(p.get("nome") or "").removeprefix(extensoes.PREFIXO))
        if f.confirmar:
            raise ValueError(f"{f.nome} pede confirmação, então não roda sozinha")
        return {"tipo": t, "nome": f.nome}
    raise ValueError(f"não conheço o passo “{t}”")


def ler_passos(texto: str) -> list[dict]:
    """Uma linha por passo, do jeito que a IA escreve: "abrir: spotify", "pc: volume 30", "celular: nao_perturbe sim", "clima"."""
    out = []
    for l in re.split(r"[\n;]+", str(texto or "")):
        l = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", l).strip()
        if not l:
            continue
        t, _, r = l.partition(":")
        t, r = rapido.limpo(t).replace(" ", "_"), r.strip()
        if t in ("pc", "celular"):
            acao, _, resto = r.partition(" ")
            resto = resto.strip()
            p = {"tipo": t, "acao": acao}
            if resto:
                p["valor" if acao in ("volume", "brilho", "mudo", "lanterna", "nao_perturbe", "timer", "midia", "tema") else "alvo"] = resto
        elif t == "musica":
            p = {"tipo": t, "cmd": r or "tocar"}
        elif t in ("minha", "funcao"):
            p = {"tipo": "minha", "nome": r}
        elif t == "lembrete":
            m = re.search(r"\bem (\d+) ?min\w*", r)
            p = {"tipo": t, "texto": (r[:m.start()] + r[m.end():] if m else r).strip(" ,"), "minutos": m[1] if m else 30}
        else:
            p = {"tipo": t, PEDE.get(t, "texto"): r}
        out.append(_passo(p))
    if not out:
        raise ValueError("faltaram os passos")
    return out[:12]


def gatilho(hora: str = "", dias: str = "", cada=0) -> dict:
    if cada and float(cada) > 0:
        return {"tipo": "cada", "minutos": max(5, min(1440, int(float(cada))))}
    if hora:
        m = re.fullmatch(r"(\d{1,2})(?:[:h](\d{2}))?h?", str(hora).strip().lower())
        if not m or int(m[1]) > 23 or int(m[2] or 0) > 59:
            raise ValueError("não entendi a hora")
        return {"tipo": "hora", "hora": f"{int(m[1]):02d}:{int(m[2] or 0):02d}", "dias": dias_de(dias)}
    return {"tipo": "manual"}


def montar(a: dict, velha: dict | None = None) -> dict:
    nome = str(a.get("nome") or "").strip()[:40]
    if not nome:
        raise ValueError("faltou o nome da rotina")
    v = velha or {}
    return {"id": v.get("id") or dados.novo_id(), "nome": v.get("nome") or nome, "ligada": True, "ultima": v.get("ultima", ""),
            "gatilho": gatilho(a.get("hora"), a.get("dias"), a.get("cada_minutos") or 0) if a.get("hora") or a.get("cada_minutos") or not velha else v["gatilho"],
            "passos": ler_passos(a["passos"]) if a.get("passos") or not velha else v["passos"]}


def conferir(r: dict) -> dict:
    """O que vem da tela passa pela mesma peneira. Passo ainda em branco sai."""
    g, ps = r.get("gatilho") or {}, []
    for p in (r.get("passos") or [])[:12]:
        if p.get("tipo") in PEDE and not str(p.get(PEDE[p["tipo"]]) or "").strip():
            continue
        ps.append(_passo(p))
    t = g.get("tipo")
    g = {"tipo": "cada", "minutos": max(5, min(1440, int(float(g.get("minutos") or 60))))} if t == "cada" else \
        {"tipo": "hora", "hora": g.get("hora") or "07:30", "dias": sorted({int(d) for d in g.get("dias") or [] if 0 <= int(d) <= 6})} if t == "hora" else {"tipo": "manual"}
    return {**r, "nome": str(r.get("nome") or "Rotina")[:40], "gatilho": g, "passos": ps}


def na_hora(r: dict, agora: datetime, comecou: float) -> bool:
    """comecou: quando o Jarvis abriu; a rotina de tempo em tempo conta daí até rodar a primeira vez."""
    g = r.get("gatilho") or {}
    if not r.get("ligada"):
        return False
    if g.get("tipo") == "hora":
        return (g.get("hora") == agora.strftime("%H:%M") and agora.weekday() in (g.get("dias") or list(range(7)))
                and not str(r.get("ultima", "")).startswith(agora.strftime("%Y-%m-%d")))
    if g.get("tipo") == "cada":
        try:
            ult = datetime.strptime(str(r.get("ultima")), "%Y-%m-%d %H:%M").timestamp()
        except ValueError:
            ult = 0.0
        return agora.timestamp() - max(ult, comecou) >= int(g.get("minutos") or 60) * 60
    return False


def texto(r: dict) -> str:
    g = r.get("gatilho") or {}
    q = (f"às {g['hora']}, " + ("todo dia" if len(g.get("dias") or []) in (0, 7) else ", ".join(_DIAS[d] for d in g["dias"])) if g.get("tipo") == "hora"
         else f"a cada {g.get('minutos')} minutos" if g.get("tipo") == "cada" else "quando você pedir")
    return f"{r['nome']} ({q}{'' if r.get('ligada') else ', desligada'}): " + "; ".join(
        " ".join(str(v) for k, v in p.items() if k != "minutos") for p in r.get("passos") or [])


INICIO = time.time()

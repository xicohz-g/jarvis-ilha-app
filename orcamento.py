# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Orçamento mensal para recursos pagos (APIs, serviços), em US$, guardado em dados/orcamento.json.

    orcamento.verificar(0.50)  -> {"ok": True|False, "nivel": "ok"|"aviso"|"passa", "texto": ...}
    orcamento.gastar(0.12, "claude_code", tarefa="a1b2")
    orcamento.situacao()       -> {"mes", "limite", "gasto", "resta", "pct", "nivel", ...}

"passa" quer dizer que precisa do sim dele antes; "aviso" é a partir de aviso_pct do limite.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import onde

PASTA = onde.DADOS
PADRAO = {"limite": 10.0, "aviso_pct": 80, "contar_claude_code": False, "gastos": {}}
_trava = threading.Lock()


def arquivo() -> Path:
    return PASTA / "orcamento.json"


def mes_atual() -> str:
    return time.strftime("%Y-%m")


def ler() -> dict:
    try:
        d = json.loads(arquivo().read_text(encoding="utf-8"))
    except Exception:
        d = {}
    return {**PADRAO, **d, "gastos": dict(d.get("gastos") or {})}


def _salvar(d: dict) -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    tmp = arquivo().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(arquivo())


def configurar(**novos) -> dict:
    with _trava:
        d = ler()
        if "limite" in novos:
            d["limite"] = max(0.0, float(novos["limite"]))
        if "aviso_pct" in novos:
            d["aviso_pct"] = min(100, max(1, int(novos["aviso_pct"])))
        if "contar_claude_code" in novos:
            d["contar_claude_code"] = bool(novos["contar_claude_code"])
        _salvar(d)
    return situacao()


def conta(fonte: str) -> bool:
    """Esse gasto entra no orçamento? (Claude Code pela assinatura não entra, a menos que ele mande contar.)"""
    return fonte != "claude_code" or bool(ler().get("contar_claude_code"))


def gastar(valor: float, fonte: str, tarefa: str = "") -> dict:
    valor = max(0.0, float(valor or 0))
    if valor <= 0 or not conta(fonte):
        return situacao()
    with _trava:
        d = ler()
        m = d["gastos"].setdefault(mes_atual(), {"total": 0.0, "itens": []})
        m["total"] = round(m["total"] + valor, 6)
        m["itens"] = (m["itens"] + [{"ts": time.time(), "valor": valor, "fonte": fonte, "tarefa": tarefa}])[-300:]
        _salvar(d)
    return situacao()


def situacao() -> dict:
    d = ler()
    gasto = float(d["gastos"].get(mes_atual(), {}).get("total", 0.0))
    limite = float(d["limite"])
    pct = round(gasto / limite * 100) if limite > 0 else (100 if gasto > 0 else 0)
    nivel = "passa" if gasto >= limite and limite >= 0 and gasto > 0 else ("aviso" if pct >= d["aviso_pct"] else "ok")
    return {"mes": mes_atual(), "limite": limite, "gasto": round(gasto, 4), "resta": round(max(0.0, limite - gasto), 4),
            "pct": pct, "nivel": nivel, "aviso_pct": d["aviso_pct"], "contar_claude_code": d["contar_claude_code"]}


def verificar(valor: float = 0.0) -> dict:
    """Antes de gastar: dá para gastar `valor` sem passar do limite?"""
    s = situacao()
    depois = s["gasto"] + max(0.0, float(valor or 0))
    if depois > s["limite"] or (s["limite"] > 0 and s["gasto"] >= s["limite"]) or (s["limite"] == 0 and valor > 0):
        return {"ok": False, "nivel": "passa", "situacao": s,
                "texto": f"Isso passa do orçamento do mês (US$ {s['gasto']:.2f} de US$ {s['limite']:.2f}). Pode?"}
    pct_depois = depois / s["limite"] * 100 if s["limite"] > 0 else 0
    if pct_depois >= s["aviso_pct"]:
        return {"ok": True, "nivel": "aviso", "situacao": s,
                "texto": f"Atenção: o orçamento do mês vai a {round(pct_depois)}% (limite US$ {s['limite']:.2f})."}
    return {"ok": True, "nivel": "ok", "situacao": s, "texto": ""}

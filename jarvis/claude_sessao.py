# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Uma sessão do Claude Code aberta pelo Jarvis: monta o comando, lê o andamento ao vivo e entende o fim.

    cmd = comando("claude", sessao, nova=True, mcp_config="...json")
    a = novo_andamento()
    for linha in processo.stdout: ler_evento(linha, a)   # a["progresso"], a["passo"], a["resultado"], a["custo"]…

O stream é o do `claude -p --output-format stream-json --verbose`: system/init, assistant (texto e ferramentas),
user (resultados) e result (fim, custo, sessão).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

APPEND = ("Você está sendo comandado pelo Jarvis, o gerente de IA do dono deste PC. Ações que publicam, mandam "
          "mensagem, compram ou apagam pedem o sim do dono automaticamente: quando uma for negada, não tente "
          "contornar; explique no fim. Mantenha a lista de tarefas (TodoWrite) atualizada.")
FERRAMENTA_APROVAR = "mcp__jarvis__aprovar"


PASSOU_GASTO = "Passou do limite de gasto deste trabalho. Está tudo guardado: aumente o limite ou toque em Tentar de novo para continuar."


def comando(exe: str, sessao: str, nova: bool, mcp_config: str = "", modelo: str = "", limite_usd: float = 0) -> list[str]:
    c = [exe, "-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "acceptEdits",
         "--append-system-prompt", APPEND]
    if mcp_config:
        c += ["--mcp-config", mcp_config, "--permission-prompt-tool", FERRAMENTA_APROVAR]
    if modelo:
        c += ["--model", modelo]
    if limite_usd > 0:
        c += ["--max-budget-usd", f"{limite_usd:.2f}"]
    c += ["--session-id", sessao] if nova else ["--resume", sessao]
    return c


def novo_andamento() -> dict:
    return {"sessao": "", "progresso": 0, "estimado": True, "passo": "Começando", "passos": 0, "todos": [],
            "texto": "", "resultado": "", "custo": 0.0, "erro": "", "terminou": False, "mudou": False}


def _nome(caminho: str) -> str:
    return Path(str(caminho)).name or str(caminho)


def descrever(ferramenta: str, entrada: dict) -> str:
    e = entrada or {}
    if ferramenta in ("Edit", "MultiEdit"):
        return "Editando " + _nome(e.get("file_path", ""))
    if ferramenta == "Write":
        return "Criando " + _nome(e.get("file_path", ""))
    if ferramenta == "Read":
        return "Lendo " + _nome(e.get("file_path", ""))
    if ferramenta in ("Bash", "PowerShell"):
        return "Rodando: " + str(e.get("description") or e.get("command") or "")[:60]
    if ferramenta in ("Grep", "Glob", "LS"):
        return "Procurando nos arquivos"
    if ferramenta == "WebSearch":
        return "Pesquisando: " + str(e.get("query", ""))[:60]
    if ferramenta == "WebFetch":
        return "Lendo um site"
    if ferramenta in ("Task", "Agent"):
        return "Chamando um ajudante: " + str(e.get("description", ""))[:50]
    return "Usando " + ferramenta.replace("mcp__", "").replace("__", " ")


def _todos(a: dict, todos: list) -> None:
    validos = [t for t in todos if isinstance(t, dict)]
    a["todos"] = [{"texto": t.get("content", ""), "estado": t.get("status", "pending")} for t in validos]
    if validos:
        feitos = sum(1 for t in validos if t.get("status") == "completed")
        a["progresso"] = round(feitos / len(validos) * 100)
        a["estimado"] = False
        atual = next((t for t in validos if t.get("status") == "in_progress"), None)
        if atual:
            a["passo"] = atual.get("activeForm") or atual.get("content") or a["passo"]


def ler_evento(linha: str, a: dict) -> str:
    """Atualiza o andamento `a` com uma linha do stream. Devolve o tipo do evento ('' se não entendeu)."""
    try:
        ev = json.loads(linha)
    except Exception:
        return ""
    if not isinstance(ev, dict):
        return ""
    tipo = ev.get("type", "")
    a["mudou"] = False
    if tipo == "system" and ev.get("subtype") == "init":
        a["sessao"] = ev.get("session_id") or a["sessao"]
        a["passo"], a["mudou"] = "Claude Code ligado", True
    elif tipo == "assistant":
        for item in (ev.get("message") or {}).get("content") or []:
            if item.get("type") == "tool_use":
                a["passos"] += 1
                nome, entrada = item.get("name", ""), item.get("input") or {}
                if nome == "TodoWrite":
                    _todos(a, entrada.get("todos") or [])
                else:
                    a["passo"] = descrever(nome, entrada)
                if a["estimado"]:
                    a["progresso"] = min(90, 5 + a["passos"] * 3)
                a["mudou"] = True
            elif item.get("type") == "text" and item.get("text", "").strip():
                a["texto"] = item["text"].strip()[-1500:]
    elif tipo == "result":
        a["terminou"], a["mudou"] = True, True
        a["sessao"] = ev.get("session_id") or a["sessao"]
        a["resultado"] = str(ev.get("result") or "")
        a["custo"] = float(ev.get("total_cost_usd") or 0)
        if ev.get("is_error") or ev.get("subtype", "success") != "success":
            a["erro"] = a["resultado"] or ev.get("subtype", "erro")
        else:
            a["progresso"] = 100
    return tipo


def pergunta(resultado: str) -> str:
    """A última linha 'PERGUNTA: …' do resultado, se o Claude parou para perguntar."""
    achadas = re.findall(r"^\s*\**PERGUNTA\**\s*:\s*(.+)$", resultado or "", re.M | re.I)
    return achadas[-1].strip() if achadas else ""


def links(resultado: str) -> list[str]:
    urls = re.findall(r"https?://[^\s)>\]\"'`]+", resultado or "")
    vistos = []
    for u in urls:
        u = u.rstrip(".,;")
        if u not in vistos and "127.0.0.1" not in u and "localhost" not in u:
            vistos.append(u)
    return vistos[:10]


def erro_amigavel(texto: str) -> str:
    t = (texto or "").lower()
    if "not logged in" in t or "/login" in t or "invalid api key" in t:
        return ("O Claude Code deste PC não está logado. Abra o terminal, digite claude e depois /login; "
                "depois é só mandar retomar.")
    if "credit" in t or "usage limit" in t or "rate limit" in t or "limit reached" in t:
        return "O Claude Code bateu no limite de uso agora. Eu tento de novo no próximo batimento."
    if "budget" in t:
        return PASSOU_GASTO
    if "no conversation found" in t or "session" in t and "not found" in t:
        return "sessão perdida"
    return (texto or "O Claude Code parou com erro.").strip()[:400]

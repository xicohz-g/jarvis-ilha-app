# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Servidor MCP mínimo (stdio, JSON-RPC por linha) com uma ferramenta: aprovar.

O Claude Code chama `mcp__jarvis__aprovar` antes de usar uma ferramenta que precisa de permissão
(--permission-prompt-tool). Aqui só repassamos ao núcleo do Jarvis, que decide pela política ou pergunta ao dono,
e devolvemos {"behavior": "allow", "updatedInput": …} ou {"behavior": "deny", "message": …}.

Variáveis: JARVIS_NUCLEO (http://127.0.0.1:8795), JARVIS_TAREFA (id), JARVIS_TOKEN_TAREFA (só serve para perguntar).
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

FERRAMENTA = {
    "name": "aprovar",
    "description": "Pede ao Jarvis permissão para o Claude usar uma ferramenta.",
    "inputSchema": {"type": "object", "properties": {
        "tool_name": {"type": "string"}, "input": {"type": "object"}, "tool_use_id": {"type": "string"}},
        "required": ["tool_name", "input"]},
}


def perguntar_ao_nucleo(tool_name: str, entrada: dict, tool_use_id: str = "") -> dict:
    url = os.environ.get("JARVIS_NUCLEO", "http://127.0.0.1:8795") + "/aprovar"
    corpo = json.dumps({"tarefa": os.environ.get("JARVIS_TAREFA", ""), "tool_name": tool_name, "input": entrada,
                        "tool_use_id": tool_use_id}).encode("utf-8")
    req = urllib.request.Request(url, data=corpo, method="POST", headers={
        "Content-Type": "application/json", "X-Jarvis-Tarefa-Token": os.environ.get("JARVIS_TOKEN_TAREFA", "")})
    try:
        with urllib.request.urlopen(req, timeout=7 * 3600) as r:
            d = json.loads(r.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        return {"behavior": "deny", "message": f"O Jarvis não respondeu ({str(e)[:120]}). Não faça isso agora."}
    if d.get("behavior") == "allow":
        return {"behavior": "allow", "updatedInput": d.get("updatedInput", entrada)}
    return {"behavior": "deny", "message": str(d.get("message") or "O dono não autorizou.")}


def responder(msg: dict) -> dict | None:
    metodo, mid = msg.get("method", ""), msg.get("id")
    if mid is None:          # notificação: não responde
        return None
    if metodo == "initialize":
        versao = (msg.get("params") or {}).get("protocolVersion") or "2025-06-18"
        res = {"protocolVersion": versao, "capabilities": {"tools": {}},
               "serverInfo": {"name": "jarvis", "version": "1.0"}}
    elif metodo == "tools/list":
        res = {"tools": [FERRAMENTA]}
    elif metodo == "tools/call":
        p = msg.get("params") or {}
        if p.get("name") != "aprovar":
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": "ferramenta desconhecida"}}
        a = p.get("arguments") or {}
        d = perguntar_ao_nucleo(str(a.get("tool_name", "")), a.get("input") or {}, str(a.get("tool_use_id", "")))
        res = {"content": [{"type": "text", "text": json.dumps(d, ensure_ascii=False)}]}
    elif metodo == "ping":
        res = {}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"método {metodo} não existe"}}
    return {"jsonrpc": "2.0", "id": mid, "result": res}


def main(entrada=sys.stdin, saida=sys.stdout) -> None:
    for linha in entrada:
        linha = linha.strip()
        if not linha:
            continue
        try:
            msg = json.loads(linha)
        except Exception:
            continue
        r = responder(msg)
        if r is not None:
            saida.write(json.dumps(r, ensure_ascii=False) + "\n")
            saida.flush()


if __name__ == "__main__":
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()

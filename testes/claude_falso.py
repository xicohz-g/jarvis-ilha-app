"""Um "Claude Code" de mentira para os testes: fala o stream-json de verdade e usa o MCP de aprovação de verdade.

Comportamento pela palavra no prompt: PUBLICAR (pede para rodar git push pelo MCP), PERGUNTAR (para com PERGUNTA:),
LOGIN (erro de não logado). Sem palavra: cria index.html e termina com ENTREGA.
"""
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path


def sai(d):
    print(json.dumps(d, ensure_ascii=False), flush=True)


def aprovar_pelo_mcp(cfg_arq, tool, entrada):
    s = json.loads(Path(cfg_arq).read_text(encoding="utf-8"))["mcpServers"]["jarvis"]
    exe = s["command"].replace("pythonw.exe", "python.exe")
    p = subprocess.Popen([exe] + s["args"], env={**os.environ, **s["env"]}, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def rpc(msg):
        p.stdin.write(json.dumps(msg) + "\n")
        p.stdin.flush()
        return json.loads(p.stdout.readline()) if "id" in msg else None
    rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
    rpc({"jsonrpc": "2.0", "method": "notifications/initialized"})
    r = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "aprovar", "arguments": {"tool_name": tool, "input": entrada}}})
    p.stdin.close()
    p.wait()
    return json.loads(r["result"]["content"][0]["text"])


def main():
    a = sys.argv[1:]
    prompt = sys.stdin.read()
    sessao = a[a.index("--session-id") + 1] if "--session-id" in a else a[a.index("--resume") + 1]
    retomando = "--resume" in a
    cfg = a[a.index("--mcp-config") + 1] if "--mcp-config" in a else ""
    sai({"type": "system", "subtype": "init", "session_id": sessao})
    if "LOGIN" in prompt:
        sai({"type": "result", "subtype": "success", "is_error": True, "result": "Not logged in · Please run /login",
             "session_id": sessao, "total_cost_usd": 0})
        return
    sai({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "TodoWrite", "input": {
        "todos": [{"content": "Fazer", "status": "in_progress", "activeForm": "Fazendo a página"},
                  {"content": "Testar", "status": "pending", "activeForm": "Testando"}]}}]}})
    Path("index.html").write_text("<h1>ok</h1>", encoding="utf-8")
    sai({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t2", "name": "Write",
                                                       "input": {"file_path": str(Path("index.html").resolve())}}]}})
    if "PERGUNTAR" in prompt and not retomando:
        sai({"type": "result", "subtype": "success", "result": "Parei.\nPERGUNTA: Qual a cor principal?",
             "session_id": sessao, "total_cost_usd": 0.01})
        return
    final = "Feito.\nEstá na pasta.\nNada falta."
    if "PUBLICAR" in prompt:
        d = aprovar_pelo_mcp(cfg, "Bash", {"command": "git push origin main"})
        final += "\nPublicação: " + d["behavior"]
        if d["behavior"] == "allow":
            final += "\nENTREGA: https://exemplo-teste.vercel.app"
    if retomando:
        final += "\nRetomado com: " + prompt[:80].replace("\n", " ")
    sai({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t3", "name": "TodoWrite", "input": {
        "todos": [{"content": "Fazer", "status": "completed"}, {"content": "Testar", "status": "completed"}]}}]}})
    sai({"type": "result", "subtype": "success", "result": final, "session_id": sessao, "total_cost_usd": 0.02,
         "is_error": False})


if __name__ == "__main__":
    main()

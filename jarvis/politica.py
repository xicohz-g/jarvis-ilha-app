# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Quem decide o que o Claude Code pode fazer sozinho: o Jarvis, não a IA.

    politica.decidir("Bash", {"command": "git push"}, pasta="C:/proj")
      -> {"decisao": "perguntar", "motivo": "publicar", "titulo": "O Claude quer publicar: git push"}

Decisões: liberar (segue sozinho) · perguntar (pede o sim do dono) · repassar (é uma pergunta do Claude para o dono)
· negar (nunca: mexer no Jarvis por dentro).
Regra: antes de mandar, comprar, publicar ou apagar, sempre pede o sim.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import onde

PORTA_NUCLEO = 8795
PASTA_DADOS = onde.DADOS

# quanto ele faz sozinho. Publicar, comprar, mandar, apagar e mexer no Windows pedem o sim em TODOS os níveis
NIVEIS = {
    "olhar": "Só olha e planeja: não cria, não muda e não roda nada.",
    "perguntar": "Pergunta antes de começar cada trabalho e antes de rodar cada comando.",
    "equilibrado": "Trabalha sozinho dentro da pasta do projeto e pergunta no que é importante.",
    "solto": "Também mexe nas suas pastas (Área de Trabalho, Documentos, Downloads) e usa outras ferramentas sem perguntar.",
}
ORDEM = list(NIVEIS)

LEITURA = {"Read", "Glob", "Grep", "LS", "TodoWrite", "TodoRead", "WebSearch", "WebFetch", "NotebookRead", "Task",
           "Agent", "BashOutput", "KillShell", "KillBash", "Skill", "ToolSearch", "ExitPlanMode", "EnterPlanMode",
           "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "TaskOutput", "TaskStop", "ListMcpResourcesTool",
           "ReadMcpResourceTool", "Monitor"}
EDICAO = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
COMANDO = {"Bash", "PowerShell"}
PERGUNTA = {"AskUserQuestion"}

_LIXO_OK = {"node_modules", "dist", "build", ".next", "out", "__pycache__", ".cache", "coverage", ".turbo",
            ".parcel-cache", ".pytest_cache", "tmp", "temp"}

_VERCEL_SEGURO = {"whoami", "ls", "list", "inspect", "logs", "--version", "-v", "help", "--help", "link", "pull",
                  "env", "dev", "build", "login", "project", "projects", "teams", "switch"}

_RISCOS = [  # (motivo, expressão) — testadas em minúsculas
    ("publicar", r"\bgit\s+push\b"),
    ("publicar", r"\b(npm|yarn|pnpm|bun)\s+publish\b"),
    ("publicar", r"\bgh\s+(release\s+create|pr\s+(create|merge)|repo\s+(create|delete|edit)|gist\s+create)\b"),
    ("publicar", r"\b(netlify|firebase|surge|wrangler|fly|railway|heroku)\b.*\b(deploy|publish|up)\b"),
    ("publicar", r"\bdocker\s+push\b"),
    ("publicar", r"\btwine\s+upload\b"),
    ("publicar", r"--prod\b"),
    ("apagar", r"(^|[\s;&|(])(rm|rmdir|del|erase|rd|shred|unlink)\s"),
    ("apagar", r"\bremove-item\b|\bri\s|\bclear-content\b"),
    ("apagar", r"\bgit\s+(clean|reset\s+--hard|branch\s+-d|checkout\s+--\s|restore\s)"),
    ("apagar", r"\bgit\s+push\s+.*(--force|-f)\b"),
    ("apagar", r"(^|[\s;&|(])(format(\.com)?\s+[a-z]:|diskpart\b)"),
    ("apagar", r"\bdrop\s+(table|database)\b|\btruncate\s+table\b"),
    ("mandar", r"\b(curl|wget|http|https)\b.*(\s-x\s*(post|put|delete|patch)|\s-d\s|--data|--form|\s-f\s)"),
    ("mandar", r"\binvoke-(webrequest|restmethod)\b.*-method\s+(post|put|delete|patch)"),
    ("mandar", r"\bsend-mailmessage\b|\bsendmail\b|\bmailx?\s"),
    ("comprar", r"\b(buy|purchase|checkout|comprar|pagar|payment)\b"),
    ("mexer no sistema", r"\b(shutdown|restart-computer|stop-computer|bcdedit|takeown|icacls|netsh|"
                         r"set-executionpolicy)\b"),
    ("mexer no sistema", r"\breg(\.exe)?\s+(add|delete|import)\b|\bschtasks\b.*/(create|delete|change)\b|"
                         r"\bsc(\.exe)?\s+(delete|config|create)\b"),
]
_SO_OLHA = re.compile(r"^\s*(ls|dir|cat|type|head|tail|pwd|tree|wc|rg|grep|findstr|get-childitem|get-content|select-string|test-path|"
                      r"git\s+(status|log|diff|show|branch)|(node|npm|python|git|pip)\s+(-v|--version))\b[^;&|<>`$()\n]*$", re.I)
_MCP_FORA = re.compile(r"send|enviar|post|publish|deploy|delete|remove|trash|pay|buy|purchase|transfer|share|invite|create_(event|issue|pull|comment)|reply|forward|merge|execute_sql|apply")
_MCP_LEITURA = re.compile(r"(^|_)(get|list|search|read|query|fetch|describe|find|count|aggregate|status|whoami)")


# nem as portas do Jarvis (núcleo, trava, celular, ilha) nem as senhas do Windows
_PORTAS = re.compile(r"(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]):(8790|879[5-9])\b")
_COFRE = re.compile(r"\bcmdkey\b|\bvaultcmd\b|\bvaultcli\b|credread|credenumerate|jarvisilha/cofre|\bget-storedcredential\b|"
                    r"passwordvault|import\s+keyring|keyring\.get_|keyring\s+get\b")


def _norm(p: str) -> str:
    return os.path.normcase(os.path.normpath(str(p))).replace("\\", "/").rstrip("/")


def _dentro(arquivo: str, pasta: str) -> bool:
    if not arquivo or not pasta:
        return False
    a, b = _norm(os.path.abspath(arquivo)), _norm(os.path.abspath(pasta))
    return a == b or a.startswith(b + "/")


def _protegido(texto: str) -> bool:
    t = _norm(texto).lower() if texto else ""
    bruto = (texto or "").lower()
    dados = _norm(PASTA_DADOS).lower()
    if _COFRE.search(bruto) or _PORTAS.search(bruto):
        return True
    return (dados in t or dados in bruto.replace("\\", "/") or "nucleo.token" in bruto
            or f":{PORTA_NUCLEO}" in bruto or "jarvis-ilha/dados" in bruto.replace("\\", "/"))


def _vercel_publica(cmd: str) -> bool:
    """`vercel` sozinho já publica; só subcomandos de olhar/configurar local passam."""
    for m in re.finditer(r"(?:^|[\s;&|(])(?:npx\s+)?vercel(?:\.cmd)?((?:\s+[^\s;&|]+)*)", cmd):
        sub = next((x for x in m.group(1).split() if not x.startswith("-")), "")
        if sub not in _VERCEL_SEGURO:
            return True
    return False


def _so_lixo(cmd: str) -> bool:
    """rm/Remove-Item só de pastas de build/cache (node_modules, dist…) não precisa perguntar."""
    m = re.match(r"^\s*(rm|rmdir|rd|remove-item|del)\b(.*)$", cmd.strip(), re.I)
    if not m or re.search(r"[;&|]", cmd):
        return False
    alvos = [x.strip("'\"") for x in m.group(2).split() if not x.startswith("-") and not x.startswith("/")]
    return bool(alvos) and all(Path(a.rstrip("/\\")).name.lower() in _LIXO_OK for a in alvos)


def classificar_comando(cmd: str) -> str:
    """'' se pode rodar sozinho; senão o motivo (publicar, apagar, mandar, comprar, mexer no sistema)."""
    baixo = (cmd or "").lower()
    if "vercel" in baixo and _vercel_publica(baixo):
        return "publicar"
    for motivo, rx in _RISCOS:
        if re.search(rx, baixo):
            if motivo == "apagar" and _so_lixo(cmd):
                continue
            return motivo
    return ""


def _titulo(motivo: str, detalhe: str) -> str:
    verbo = {"publicar": "publicar", "apagar": "apagar", "mandar": "mandar dados para fora",
             "comprar": "comprar ou pagar", "mexer no sistema": "mexer no Windows",
             "fora da pasta": "mexer fora da pasta do projeto", "ferramenta": "usar", "comando": "rodar"}.get(motivo, motivo)
    return f"O Claude quer {verbo}: {detalhe[:140]}"


def _pasta_dele(arquivo: str) -> bool:
    """Área de Trabalho, Documentos e afins, sem nada escondido no caminho (.ssh, .claude…)."""
    casa = Path.home()
    return any(_dentro(arquivo, str(casa / n)) for n in ("Desktop", "Documents", "Downloads", "Pictures", "Videos")) and \
        not any(p.startswith(".") for p in Path(os.path.abspath(arquivo)).relative_to(casa).parts)


def decidir(ferramenta: str, entrada: dict | None, pasta: str = "", nivel: str = "equilibrado") -> dict:
    d = _decidir(ferramenta, entrada, pasta, nivel)
    if nivel == "olhar" and d["motivo"] not in ("leitura", "pergunta", "protegido"):
        return {"decisao": "negar", "motivo": "só olhar", "titulo": "O Jarvis está no modo só olhar: não crie, não mude e não rode nada. Termine escrevendo o plano."}
    return d


def _decidir(ferramenta: str, entrada: dict | None, pasta: str, nivel: str) -> dict:
    entrada = entrada or {}
    if ferramenta in PERGUNTA:
        qs = entrada.get("questions") or []
        texto = " / ".join(q.get("question", "") for q in qs if isinstance(q, dict)) or str(entrada)[:300]
        return {"decisao": "repassar", "motivo": "pergunta", "titulo": "O Claude pergunta: " + texto[:240]}
    tudo = " ".join(str(v) for v in entrada.values())
    if _protegido(tudo):
        return {"decisao": "negar", "motivo": "protegido",
                "titulo": "Isso mexe no próprio Jarvis (dados, chave ou porta do núcleo). Não é permitido."}
    if ferramenta in LEITURA:
        return {"decisao": "liberar", "motivo": "leitura", "titulo": ""}
    if ferramenta in EDICAO:
        arq = entrada.get("file_path") or entrada.get("notebook_path") or entrada.get("path") or ""
        if _dentro(arq, pasta):
            return {"decisao": "liberar", "motivo": "na pasta", "titulo": ""}
        if nivel == "solto" and _pasta_dele(arq):
            return {"decisao": "liberar", "motivo": "nas pastas dele", "titulo": ""}
        return {"decisao": "perguntar", "motivo": "fora da pasta", "titulo": _titulo("fora da pasta", arq)}
    if ferramenta in COMANDO:
        cmd = str(entrada.get("command") or "")
        motivo = classificar_comando(cmd)
        if not motivo and _SO_OLHA.match(cmd):
            return {"decisao": "liberar", "motivo": "leitura", "titulo": ""}
        if not motivo and nivel == "perguntar":
            return {"decisao": "perguntar", "motivo": "comando", "titulo": _titulo("comando", cmd)}
        if not motivo:
            return {"decisao": "liberar", "motivo": "comando comum", "titulo": ""}
        return {"decisao": "perguntar", "motivo": motivo, "titulo": _titulo(motivo, cmd)}
    if ferramenta.startswith("mcp__"):
        acao = ferramenta.split("__")[-1].lower()
        if _MCP_LEITURA.search(acao):
            return {"decisao": "liberar", "motivo": "leitura", "titulo": ""}
        if nivel == "solto" and not _MCP_FORA.search(acao):
            return {"decisao": "liberar", "motivo": "ferramenta comum", "titulo": ""}
        return {"decisao": "perguntar", "motivo": "ferramenta", "titulo": _titulo("ferramenta", ferramenta)}
    return {"decisao": "perguntar", "motivo": "ferramenta", "titulo": _titulo("ferramenta", ferramenta)}

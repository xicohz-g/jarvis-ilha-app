# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""O que o Jarvis tem à disposição: o PC, os programas, as IAs instaladas, as contas e as conexões.

    mapa = mapear()          # usa o cache de dados/recursos.json (6 h) ou refaz
    texto = resumo(mapa)     # vai para o prompt de qualquer cérebro

Não lê cookies nem histórico do navegador: as contas são as que a pessoa declara em Configurações.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import time
from pathlib import Path

import dados

ARQ = dados.PASTA / "recursos.json"
VALIDADE = 6 * 3600
OLLAMA = "http://127.0.0.1:11434"
_IGNORAR = ("desinstal", "uninstall", "leia-me", "leiame", "readme", "help", "ajuda", "manual", "website", "site da web")
_NAVEGADORES = ("chrome", "edge", "brave", "firefox", "opera", "vivaldi")
# não vale a pena gastar espaço do prompt com isso (continuam abríveis pelo nome)
_TECNICOS = ("documentation", "faq", "release notes", "example", "command prompt", "administrative", "verifier",
             "debuggable", "component services", "computer management", "event viewer", "dfrgui", "character map",
             "disk cleanup", "immersive control", "powershell", "git cmd", "git gui", "idle (", "odbc", "iscsi",
             "recovery drive", "registry", "resource monitor", "services", "system configuration", "task scheduler",
             "windows fax", "windows media player legacy", "memory diagnostic", "performance monitor", "print management",
             "security configuration", "quick assist", "steps recorder", "math input", "wordpad", "magnifier", "narrator",
             "on-screen keyboard", "xps viewer", "defragment", "cfx.re development")


def _pastas_menu() -> list[Path]:
    out = []
    for base in (os.environ.get("ProgramData"), os.environ.get("APPDATA")):
        if base:
            p = Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            if p.is_dir():
                out.append(p)
    return out


def listar_apps(pastas: list[Path]) -> list[dict]:
    vistos: dict[str, dict] = {}
    for pasta in pastas:
        for arq in Path(pasta).rglob("*"):
            if arq.suffix.lower() not in (".lnk", ".url") or not arq.is_file():
                continue
            nome = arq.stem.strip()
            if not nome or any(x in nome.lower() for x in _IGNORAR):
                continue
            vistos.setdefault(nome.lower(), {"nome": nome, "caminho": str(arq)})
    return sorted(vistos.values(), key=lambda a: a["nome"].lower())


def _apps_do_windows() -> list[dict]:
    """Get-StartApps: tudo que está no Menu Iniciar, inclusive apps da Microsoft Store (abre por AppID)."""
    import subprocess
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"],
                           capture_output=True, text=True, encoding="utf-8", timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        itens = json.loads(r.stdout or "[]")
        if isinstance(itens, dict):
            itens = [itens]
        return [{"nome": i["Name"].strip(), "id": i["AppID"]} for i in itens
                if i.get("Name") and not any(x in i["Name"].lower() for x in _IGNORAR)]
    except Exception:
        return []


def _juntar(*listas: list[dict]) -> list[dict]:
    vistos: dict[str, dict] = {}
    for lista in listas:
        for a in lista:
            atual = vistos.setdefault(a["nome"].lower(), dict(a))
            for k, v in a.items():
                atual.setdefault(k, v)
    return sorted(vistos.values(), key=lambda a: a["nome"].lower())


def achar_app(nome: str) -> dict | None:
    alvo = nome.lower().strip()
    apps = mapear()["apps"]
    for a in apps:
        if a["nome"].lower() == alvo:
            return a
    for a in apps:
        if alvo and alvo in a["nome"].lower():
            return a
    return None


def _ollama() -> dict:
    try:
        import httpx
        r = httpx.get(OLLAMA + "/api/tags", timeout=1.5)
        modelos = [m["name"] for m in r.json().get("models", [])]
        return {"ok": True, "modelos": modelos}
    except Exception:
        instalado = bool(shutil.which("ollama")) or (
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe").exists()
        return {"ok": False, "modelos": [], "instalado": instalado}


def _pc() -> dict:
    info = {"nome": platform.node(), "windows": platform.release()}
    try:
        import psutil
        info["ram_gb"] = round(psutil.virtual_memory().total / 2**30)
    except Exception:
        pass
    try:
        import mss
        with mss.mss() as m:
            info["monitores"] = len(m.monitors) - 1
    except Exception:
        pass
    return info


def _conexoes(estado: dict) -> list[str]:
    nomes = {"email": "e-mail", "agenda": "agenda", "whatsapp": "WhatsApp", "obsidian": "Obsidian (as notas dele)"}
    return [nomes[k] for k, v in (estado.get("conexoes_on") or {}).items() if v and k in nomes]


def mapear(forcar: bool = False) -> dict:
    if not forcar and ARQ.exists():
        try:
            m = json.loads(ARQ.read_text(encoding="utf-8"))
            if time.time() - m.get("atualizado", 0) < VALIDADE:
                m["contas"] = dados.ler().get("contas", [])   # contas mudam na hora, não esperam o cache
                return m
        except Exception:
            pass
    estado = dados.ler()
    apps = _juntar(_apps_do_windows(), listar_apps(_pastas_menu()))
    claude = shutil.which("claude")
    m = {
        "pc": _pc(),
        "apps": apps,
        "navegadores": [a["nome"] for a in apps if any(n in a["nome"].lower() for n in _NAVEGADORES)][:6],
        "ias": {"claude_code": {"ok": bool(claude), "caminho": claude or ""}, "ollama": _ollama()},
        "conexoes": _conexoes(estado),
        "contas": estado.get("contas", []),
        "atualizado": time.time(),
    }
    try:
        ARQ.parent.mkdir(parents=True, exist_ok=True)
        ARQ.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return m


def resumo(mapa: dict, limite: int = 1400) -> str:
    pc, ias = mapa.get("pc", {}), mapa.get("ias", {})
    linhas = [f"- PC dele: Windows {pc.get('windows', '')}, {pc.get('ram_gb', '?')} GB de RAM, "
              f"{pc.get('monitores', 1)} monitor(es). Você controla esse PC."]
    cc, ol = ias.get("claude_code", {}), ias.get("ollama", {})
    ia_txt = []
    if cc.get("ok"):
        ia_txt.append("Claude Code (programa, mexe em arquivos e pastas, pesquisa e resolve tarefas longas no PC)")
    if ol.get("ok") and ol.get("modelos"):
        ia_txt.append(f"Ollama no PC, sem internet ({', '.join(ol['modelos'][:3])})")
    elif ol.get("instalado"):
        ia_txt.append("Ollama instalado (desligado agora; eu ligo se precisar)")
    if ia_txt:
        linhas.append("- IAs no PC que você pode usar com pedir_ia: " + "; ".join(ia_txt) + ".")
    if mapa.get("navegadores"):
        linhas.append("- Navegadores: " + ", ".join(mapa["navegadores"]) + " (as contas dele já ficam logadas lá).")
    if mapa.get("conexoes"):
        linhas.append("- Conectado: " + ", ".join(mapa["conexoes"]) + ".")
    if mapa.get("contas"):
        linhas.append("- Contas que ele tem: " + "; ".join(
            f"{c.get('site', '')}" + (f" ({c['para']})" if c.get("para") else "") for c in mapa["contas"][:15]) + ".")
    linhas.append("- Celular: ele tem um celular com o app do Jarvis (quando conectado, você fala por lá também).")
    cabeca = "\n".join(linhas)
    apps = [a["nome"] for a in mapa.get("apps", []) if not any(x in a["nome"].lower() for x in _TECNICOS)]
    resto = limite - len(cabeca) - 40
    lista = []
    for nome in apps:
        if sum(len(x) + 2 for x in lista) + len(nome) > resto:
            break
        lista.append(nome)
    if lista:
        cabeca += f"\n- Programas instalados ({len(apps)}): " + ", ".join(lista) + ("…" if len(lista) < len(apps) else ".")
    return cabeca[:limite]

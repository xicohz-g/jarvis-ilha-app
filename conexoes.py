# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Conexões: e-mail, agenda, clima, notas e arquivos. O que é do Jarvis X só aparece em quem tem ele (dados.pasta_agente).

- WhatsApp ...... a Secretária do Jarvis X (jarvis-x/secretaria, Baileys) pela porta dela
                  (registro em %APPDATA%\\Xico\\agentes\\whatsapp.json, com token)
- E-mail, agenda, LG ThinQ ...... contas.py (segredos no Gerenciador de Credenciais do Windows)
- Google Drive e Outlook ........ contas_web.py (a pessoa entra uma vez no navegador do Jarvis)
- Ligações de voz ............... ligacoes.py (WhatsApp Web)
- Obsidian ...... seu cofre (caminho em api_keys.json do Jarvis X ou pasta "Cofre" ao lado)
- Arquivos ...... procura por nome nas pastas do usuário
- Clima ......... Open-Meteo (grátis, sem chave)

Mandar mensagem/e-mail SEMPRE passa por confirmação na tela (servidor.pendentes).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import contas
import dados


RAIZ = dados.pasta_agente()
MOTOR = RAIZ / "jarvis-x" / "motor" if RAIZ else None
if MOTOR and str(MOTOR) not in sys.path:
    sys.path.append(str(MOTOR))  # no FIM: os módulos do Jarvis Ilha têm prioridade


def _cfg_x() -> dict:
    try:
        return json.loads((MOTOR / "config" / "api_keys.json").read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


_cache: dict[str, tuple[float, object]] = {}


def _cacheado(chave: str, seg: float, fn):
    agora = time.time()
    if chave in _cache and agora - _cache[chave][0] < seg:
        return _cache[chave][1]
    v = fn()
    _cache[chave] = (agora, v)
    return v


# ───────────────────────── WhatsApp (Secretária do Jarvis X) ─────────────────────────
REG_WPP = Path(os.environ.get("APPDATA", "")) / "Xico" / "agentes" / "whatsapp.json"


def _wpp_reg() -> dict:
    try:
        return json.loads(REG_WPP.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _wpp(metodo: str, caminho: str, corpo: dict | None = None, timeout: float = 8):
    r = _wpp_reg()
    if not r.get("url"):
        raise RuntimeError("A Secretária do WhatsApp nunca foi ligada neste PC.")
    req = urllib.request.Request(r["url"] + caminho, method=metodo,
                                 data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Authorization": "Bearer " + r.get("token", ""),
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def whatsapp_estado() -> dict:
    reg = _wpp_reg()
    if not reg:
        return {"instalado": False, "rodando": False}
    try:
        e = _wpp("GET", "/dono/estado", timeout=3)
        return {"instalado": True, "rodando": True, **{k: v for k, v in e.items() if k != "ok"}}
    except Exception:
        return {"instalado": True, "rodando": False}


def whatsapp_ligar() -> bool:
    reg = _wpp_reg()
    ini = reg.get("iniciar") or {}
    if not ini.get("cmd"):
        return False
    try:
        subprocess.Popen(ini["cmd"], cwd=ini.get("cwd"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=0x08000000)
        return True
    except Exception:
        return False


def whatsapp_acao(acao: str, **args) -> str:
    r = _wpp("POST", "/dono/acao", {"acao": acao, "args": args}, timeout=20)
    if not r.get("ok"):
        raise RuntimeError(r.get("erro") or "a secretária não respondeu")
    return r.get("resultado", "")


def whatsapp_qr() -> Path | None:
    if not RAIZ:
        return None
    p = RAIZ / "jarvis-x" / "secretaria" / "dados" / "qr.png"
    return p if p.exists() else None


# ───────────────────────── E-mail e agenda (as contas moram em contas.py) ─────────────────────────
def email_estado() -> dict:
    try:
        return {"conectado": contas.ligada("gmail"), "conta": contas.ler("gmail").get("email", "")}
    except Exception as e:
        return {"conectado": False, "erro": str(e)[:120]}


def email_novos(n: int = 8) -> dict:
    return contas.gmail_novos(n)


def email_texto(termo: str = "") -> str:
    """Os não lidos do Gmail, ou a busca pelo assunto."""
    try:
        if termo.strip():
            return contas.gmail_buscar(termo.strip())
        d = email_novos()
    except Exception as e:
        return f"E-mail indisponível: {e}"
    itens, total = d["emails"], d["nao_lidos"]
    if not total:
        return "Nenhum e-mail não lido."
    return "\n".join([f"{total} e-mails não lidos. Os mais recentes:"]
                     + [f"- {e['de']} <{e['email']}>: {e['assunto']}" for e in itens])


def email_enviar(para: str, assunto: str, texto: str, por: str = "") -> str:
    if por == "outlook" or (contas.ligada("outlook") and not contas.ligada("gmail")):
        import contas_web
        return contas_web.outlook_mandar(para, assunto, texto)
    return contas.gmail_mandar(para, assunto, texto)


def agenda_estado() -> dict:
    return {"conectado": contas.ligada("agenda")}


def agenda_itens(dias: int = 7) -> list[dict]:
    return [{**e, "inicio": e["inicio"].timestamp()} for e in contas.agenda(dias)]


def agenda_texto(dias: int = 7) -> str:
    try:
        return contas.agenda_texto(dias)
    except Exception as e:
        return f"Agenda indisponível: {e}"


def ligar_conta(nome: str, c: dict) -> dict:
    """Pedido da tela Conexões. Nunca devolve segredo."""
    import contas_web
    try:
        if nome == "email":
            return contas.gmail_ligar(c.get("email", ""), c.get("senha", ""))
        if nome == "agenda":
            return contas.agenda_ligar(c.get("url", ""))
        if nome == "lg":
            return contas.lg_ligar_conta(c.get("token", ""))
        if nome in contas_web.SITES:
            return {"ok": True, "aviso": contas_web.entrar(nome)}
    except Exception as e:
        return {"ok": False, "erro": str(e)[:200]}
    return {"ok": False, "erro": "não conheço essa conta"}


def desligar_conta(nome: str) -> dict:
    contas.remover({"email": "gmail"}.get(nome, nome))
    return {"ok": True}


# ───────────────────────── Obsidian ─────────────────────────
def cofre() -> Path | None:
    import notas
    return notas.achar_pasta()


def obsidian_estado() -> dict:
    import notas
    return notas.estado()


def obsidian_buscar(termo: str) -> str:
    import notas
    return notas.buscar(termo)


def obsidian_anotar(texto: str, tipo: str = "diario") -> str:
    """Escreve no cofre: linha no diário de hoje ou nota de ideia nova."""
    c = cofre()
    if not c:
        return "Cofre do Obsidian não encontrado."
    from datetime import datetime
    agora = datetime.now()
    if tipo == "ideia":
        nome = "".join(ch for ch in texto[:50] if ch not in '\\/:*?"<>|#^[]').strip() or "Ideia"
        alvo = c / "Ideias" / f"{nome}.md"
        alvo.parent.mkdir(exist_ok=True)
        if not alvo.exists():
            alvo.write_text(f"---\ntipo: ideia\ncriado: {agora:%Y-%m-%d}\nstatus: nova\n---\n# {nome}\n\n{texto}\n\n"
                            f"## Ligações\n- [[Ideias]]\n", encoding="utf-8")
            idx = c / "Pessoal" / "Ideias.md"
            if idx.exists():
                with open(idx, "a", encoding="utf-8") as f:
                    f.write(f"\n- [[{nome}]]")
        return f"Ideia guardada no Obsidian: {nome}."
    alvo = c / "Diário" / f"{agora:%Y-%m-%d}.md"
    alvo.parent.mkdir(exist_ok=True)
    novo = not alvo.exists()
    with open(alvo, "a", encoding="utf-8") as f:
        if novo:
            f.write(f"---\ntipo: diario\ncriado: {agora:%Y-%m-%d}\n---\n# {agora:%Y-%m-%d}\n\n")
        f.write(f"- {agora:%H:%M} - {texto}\n")
    return "Anotei no diário de hoje."


# ───────────────────────── Arquivos do PC ─────────────────────────
def arquivos_buscar(nome: str, maximo: int = 8) -> list[dict]:
    casa = Path.home()
    pastas = [casa / p for p in ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music")]
    pastas.append(casa / "OneDrive")
    termo = nome.lower().strip()
    if not termo:
        return []
    achados, limite = [], time.time() + 4
    for raiz in pastas:
        if not raiz.is_dir():
            continue
        for dp, dirs, fs in os.walk(raiz):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__", ".venv", "AppData")]
            for f in fs:
                if termo in f.lower():
                    fp = os.path.join(dp, f)
                    try:
                        st = os.stat(fp)
                    except OSError:
                        continue
                    achados.append({"nome": f, "caminho": fp, "bytes": st.st_size, "quando": st.st_mtime})
            if time.time() > limite or len(achados) > 200:
                break
    achados.sort(key=lambda a: -a["quando"])
    return achados[:maximo]


def arquivos_texto(nome: str) -> str:
    a = arquivos_buscar(nome)
    if not a:
        return f"Não achei arquivo com “{nome}” nas suas pastas."
    return "\n".join(f"- {x['nome']} ({x['caminho']})" for x in a)


# ───────────────────────── Clima ─────────────────────────
CODIGOS = {0: "céu limpo", 1: "quase limpo", 2: "parcialmente nublado", 3: "nublado", 45: "neblina", 48: "neblina",
           51: "garoa", 53: "garoa", 55: "garoa forte", 61: "chuva fraca", 63: "chuva", 65: "chuva forte",
           80: "pancadas de chuva", 81: "pancadas de chuva", 82: "temporal", 95: "trovoada", 96: "trovoada", 99: "trovoada"}


def clima(cidade: str = "") -> dict:
    cidade = (cidade or dados.ler()["ajustes"].get("cidade") or "São Paulo").strip()

    def buscar():
        q = urllib.parse.urlencode({"name": cidade, "count": 1, "language": "pt"})
        with urllib.request.urlopen(f"https://geocoding-api.open-meteo.com/v1/search?{q}", timeout=8) as r:
            g = (json.loads(r.read()).get("results") or [None])[0]
        if not g:
            return {"erro": f"Não achei a cidade {cidade}."}
        q = urllib.parse.urlencode({"latitude": g["latitude"], "longitude": g["longitude"],
                                    "current": "temperature_2m,weather_code,apparent_temperature",
                                    "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset",
                                    "timezone": "auto", "forecast_days": 1})
        with urllib.request.urlopen(f"https://api.open-meteo.com/v1/forecast?{q}", timeout=8) as r:
            w = json.loads(r.read())
        cur, dia = w["current"], w["daily"]
        return {"cidade": g["name"], "temp": round(cur["temperature_2m"]), "sensacao": round(cur["apparent_temperature"]),
                "ceu": CODIGOS.get(cur["weather_code"], "tempo variado"), "max": round(dia["temperature_2m_max"][0]),
                "min": round(dia["temperature_2m_min"][0]), "chuva": dia["precipitation_probability_max"][0],
                "nasce": dia.get("sunrise", [""])[0][-5:], "poe": dia.get("sunset", [""])[0][-5:]}
    try:
        return _cacheado("clima:" + cidade.lower(), 900, buscar)
    except Exception as e:
        return {"erro": str(e)[:120]}


def clima_texto(cidade: str = "") -> str:
    c = clima(cidade)
    if c.get("erro"):
        return c["erro"]
    return (f"{c['cidade']}: {c['temp']}°C agora ({c['ceu']}, sensação {c['sensacao']}°C), "
            f"máxima {c['max']}°C, mínima {c['min']}°C, chance de chuva {c['chuva']}%.")


# ───────────────────────── resumo de todas ─────────────────────────
def estado_todas() -> dict:
    import contas_web
    return {
        "whatsapp": whatsapp_estado(),
        "email": email_estado(),
        "agenda": agenda_estado(),
        **{k: {"conectado": contas.ligada(k), "esperando": contas_web.esperando(k)} for k in ("drive", "outlook", "lg")},
        "obsidian": obsidian_estado(),
        "spotify": {"conectado": True},
        "arquivos": {"conectado": True},
        "clima": {"conectado": True, "cidade": dados.ler()["ajustes"].get("cidade", "São Paulo")},
    }

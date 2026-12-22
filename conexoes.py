"""Conexões do Jarvis Ilha — reaproveita o que o Jarvis X já tem.

- WhatsApp ...... a Secretária do Jarvis X (jarvis-x/secretaria, Baileys) pela porta dela
                  (registro em %APPDATA%\\Xico\\agentes\\whatsapp.json, com token)
- E-mail ........ Gmail por IMAP/SMTP com senha de app (mesmo cadastro do Jarvis X:
                  jarvis-x/motor/config/conexoes.json → conectar aqui vale lá também)
- Agenda ........ endereço secreto iCal do Google Agenda (idem)
- Obsidian ...... seu cofre (caminho em api_keys.json do Jarvis X ou pasta "Cofre" ao lado)
- Arquivos ...... procura por nome nas pastas do usuário
- Clima ......... Open-Meteo (grátis, sem chave)

Mandar mensagem/e-mail SEMPRE passa por confirmação na tela (servidor.pendentes).
"""
from __future__ import annotations

import json
import os
import smtplib
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from email.mime.text import MIMEText
from pathlib import Path

import dados


def _raiz_agente() -> Path | None:
    """A pasta "agente" de verdade: a que tem o Jarvis X configurado (chaves, rosto, celular).
    Um worktree também tem jarvis-x/motor/core (vem do git), mas não tem a config — ele é pulado."""
    for pai in Path(__file__).resolve().parents:
        # o Jarvis X instalado de verdade tem a config E o .venv (um worktree do git não tem nenhum dos dois)
        if ((pai / "jarvis-x" / "motor" / "config" / "api_keys.json").exists()
                and (pai / "jarvis-x" / "nucleo" / ".venv").is_dir()):
            return pai
    return None


RAIZ = _raiz_agente()
MOTOR = RAIZ / "jarvis-x" / "motor" if RAIZ else None
if MOTOR and str(MOTOR) not in sys.path:
    sys.path.append(str(MOTOR))  # no FIM: os módulos do Jarvis Ilha têm prioridade


def _cx():
    import core.conexoes as cx  # do Jarvis X
    return cx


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


# ───────────────────────── E-mail (Gmail) ─────────────────────────
def email_estado() -> dict:
    try:
        cx = _cx()
        c = cx.ler().get("gmail") or {}
        return {"conectado": cx.configurado("gmail"), "conta": c.get("email", "")}
    except Exception as e:
        return {"conectado": False, "erro": str(e)[:120]}


def email_conectar(email: str, senha_app: str) -> dict:
    """Testa o login IMAP antes de guardar."""
    import imaplib
    senha = senha_app.replace(" ", "").strip()
    try:
        m = imaplib.IMAP4_SSL("imap.gmail.com", timeout=15)
        m.login(email.strip(), senha)
        m.logout()
    except Exception as e:
        msg = str(e)
        if "AUTHENTICATIONFAILED" in msg or "Invalid credentials" in msg:
            msg = "O Google recusou. Use a senha de app (16 letras), não a senha normal."
        return {"ok": False, "erro": msg[:200]}
    _cx().salvar("gmail", {"email": email.strip(), "senha_app": senha})
    _cache.pop("email", None)
    return {"ok": True}


def email_desconectar() -> None:
    _cx().remover("gmail")
    _cache.pop("email", None)


def email_novos(n: int = 8) -> dict:
    return _cacheado("email", 90, lambda: _cx().gmail_nao_lidos(n))


def email_texto() -> str:
    try:
        d = email_novos()
    except Exception as e:
        return f"E-mail indisponível: {e}"
    itens = d.get("emails") or []
    total = d.get("nao_lidos", len(itens))
    if not total:
        return "Nenhum e-mail não lido."
    linhas = [f"{total} e-mails não lidos. Os mais recentes:"]
    for e in itens[:8]:
        linhas.append(f"- {e.get('de', '?')}: {e.get('assunto', '')}")
    return "\n".join(linhas)


def email_enviar(para: str, assunto: str, texto: str) -> str:
    c = _cx().ler().get("gmail") or {}
    if not (c.get("email") and c.get("senha_app")):
        raise RuntimeError("Gmail não conectado.")
    msg = MIMEText(texto, "plain", "utf-8")
    msg["Subject"], msg["From"], msg["To"] = assunto, c["email"], para
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=20) as s:
        s.login(c["email"], c["senha_app"])
        s.sendmail(c["email"], [para], msg.as_string())
    return f"E-mail enviado para {para}."


# ───────────────────────── Agenda (Google, iCal) ─────────────────────────
def agenda_estado() -> dict:
    try:
        cx = _cx()
        return {"conectado": cx.configurado("agenda")}
    except Exception:
        return {"conectado": False}


def agenda_conectar(url: str) -> dict:
    url = url.strip()
    if not url.startswith("https://") or ".ics" not in url:
        return {"ok": False, "erro": "Cole o “Endereço secreto no formato iCal” (termina em .ics)."}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Jarvis"}), timeout=15) as r:
            if b"BEGIN:VCALENDAR" not in r.read(4000):
                return {"ok": False, "erro": "Esse endereço não é de uma agenda."}
    except Exception as e:
        return {"ok": False, "erro": f"Não abriu: {str(e)[:120]}"}
    _cx().salvar("agenda", {"ics": [url]})
    _cache.pop("agenda", None)
    return {"ok": True}


def agenda_desconectar() -> None:
    _cx().remover("agenda")
    _cache.pop("agenda", None)


def agenda_itens(dias: int = 7) -> list[dict]:
    def buscar():
        out = []
        for e in _cx().agenda(dias):
            out.append({"titulo": e["titulo"], "inicio": e["inicio"].timestamp(), "dia_todo": e["dia_todo"],
                        "local": e.get("local", "")})
        return out
    return _cacheado("agenda", 300, buscar)


def agenda_texto(dias: int = 7) -> str:
    try:
        return _cx().agenda_texto(dias)
    except Exception as e:
        return f"Agenda indisponível: {e}"


# ───────────────────────── Obsidian ─────────────────────────
def cofre() -> Path | None:
    v = (_cfg_x().get("obsidian_vault") or "").strip()
    p = Path(v) if v else (RAIZ / "Cofre" if RAIZ else None)
    return p if p and p.is_dir() else None


def obsidian_estado() -> dict:
    c = cofre()
    if not c:
        return {"conectado": False}
    n = sum(1 for _ in c.rglob("*.md"))
    return {"conectado": True, "pasta": str(c), "notas": n}


def obsidian_buscar(termo: str, maximo: int = 6) -> str:
    c = cofre()
    if not c:
        return "Cofre do Obsidian não encontrado."
    t = termo.lower().strip()
    achados = []
    for f in c.rglob("*.md"):
        if ".obsidian" in f.parts or ".trash" in f.parts:
            continue
        try:
            texto = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        nome_bate = t in f.stem.lower()
        i = texto.lower().find(t)
        if nome_bate or i >= 0:
            trecho = texto[max(0, i - 120): i + 280] if i >= 0 else texto[:300]
            achados.append((0 if nome_bate else 1, f.stem, " ".join(trecho.split())))
    achados.sort()
    if not achados:
        return f"Nada sobre “{termo}” no Obsidian."
    return "\n".join(f"- [{n}] {tr}" for _, n, tr in achados[:maximo])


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
    return {
        "whatsapp": whatsapp_estado(),
        "email": email_estado(),
        "agenda": agenda_estado(),
        "obsidian": obsidian_estado(),
        "spotify": {"conectado": True},
        "arquivos": {"conectado": True},
        "clima": {"conectado": True, "cidade": dados.ler()["ajustes"].get("cidade", "São Paulo")},
    }

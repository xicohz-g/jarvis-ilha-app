# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""As contas que a pessoa liga no Jarvis: Gmail, agenda do Google e aparelhos LG ThinQ.

O que é segredo (senha de app, endereço secreto da agenda, token) vai para o Gerenciador de Credenciais do Windows.
Em dados/contas.json fica só o resto (e-mail, região). Drive e Outlook ficam em contas_web.py, ligações em ligacoes.py.
"""
from __future__ import annotations

import base64
import email
import email.utils
import imaplib
import json
import re
import smtplib
import ssl
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, datetime, timedelta, timezone
from email.header import decode_header, make_header
from email.mime.text import MIMEText

import cofre
import dados
import onde

PASTA = onde.DADOS
SERVICO = "JarvisIlha/contas"
SEGREDOS = {"gmail": ("senha_app",), "agenda": ("ics",), "lg": ("token",)}
_trava = threading.RLock()
_cache: dict[str, tuple[float, object]] = {}


# ───────────── guardar e ler ─────────────
def _tudo() -> dict:
    try:
        return json.loads((PASTA / "contas.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _do_jarvis_x()


def _do_jarvis_x() -> dict:
    """Só no PC do autor: aproveita as contas que ele já tinha ligado no projeto anterior."""
    raiz = dados.pasta_agente()
    if not raiz:
        return {}
    try:
        velho = json.loads((raiz / "jarvis-x" / "motor" / "config" / "conexoes.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    for nome, campos in SEGREDOS.items():
        c = dict(velho.get(nome) or {})
        if isinstance(c.get("ics"), list):
            c["ics"] = (c["ics"] or [""])[0]
        if any(c.get(k) for k in campos):
            salvar(nome, c, _base={})
    try:
        return json.loads((PASTA / "contas.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _escreve(d: dict) -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    tmp = PASTA / "contas.json.tmp"
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(PASTA / "contas.json")


def ler(nome: str) -> dict:
    """Tudo daquela conta, com o segredo junto. Só para uso interno: nunca vai para a tela nem para a IA."""
    with _trava:
        c = dict(_tudo().get(nome) or {})
    for k in SEGREDOS.get(nome, ()):
        c[k] = cofre._ch().get_password(SERVICO, f"{nome}:{k}") or ""
    return c


def salvar(nome: str, valores: dict, _base: dict | None = None) -> None:
    with _trava:
        if _base is None:
            d = _tudo()
        else:
            try:
                d = json.loads((PASTA / "contas.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                d = dict(_base)
        aberto = {k: v for k, v in valores.items() if k not in SEGREDOS.get(nome, ())}
        for k in SEGREDOS.get(nome, ()):
            if valores.get(k):
                cofre._ch().set_password(SERVICO, f"{nome}:{k}", str(valores[k]))
        d[nome] = {**d.get(nome, {}), **aberto, "ligada": True}
        _escreve(d)
    _cache.clear()


def remover(nome: str) -> None:
    with _trava:
        d = _tudo()
        d.pop(nome, None)
        _escreve(d)
        for k in SEGREDOS.get(nome, ()):
            try:
                cofre._ch().delete_password(SERVICO, f"{nome}:{k}")
            except Exception:  # noqa: BLE001  (já não estava lá)
                pass
    _cache.clear()


def ligada(nome: str) -> bool:
    with _trava:
        return bool((_tudo().get(nome) or {}).get("ligada"))


def _guardado(chave: str, seg: float, fn):
    v = _cache.get(chave)
    if v and time.time() - v[0] < seg:
        return v[1]
    r = fn()
    _cache[chave] = (time.time(), r)
    return r


# ───────────── Gmail (IMAP e SMTP com senha de app) ─────────────
def gmail_ligar(conta: str, senha_app: str) -> dict:
    conta, senha = conta.strip(), re.sub(r"\s", "", senha_app)
    try:
        _imap(conta, senha).logout()
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        if "AUTHENTICATIONFAILED" in msg or "Invalid credentials" in msg or "Application-specific" in msg:
            msg = "O Google recusou. Use a senha de app (16 letras), não a senha normal."
        return {"ok": False, "erro": msg[:200]}
    salvar("gmail", {"email": conta, "senha_app": senha})
    return {"ok": True}


def _imap(conta: str = "", senha: str = ""):
    if not conta:
        c = ler("gmail")
        conta, senha = c.get("email", ""), c.get("senha_app", "")
        if not (conta and senha):
            raise RuntimeError("o Gmail não está ligado (Configurações, Conexões)")
    m = imaplib.IMAP4_SSL("imap.gmail.com", timeout=15)
    m.login(conta, senha)
    return m


def _texto(v) -> str:
    try:
        return str(make_header(decode_header(v or ""))).strip()
    except Exception:  # noqa: BLE001
        return (v or "").strip()


def _cabecalhos(m, uids: list[bytes]) -> list[dict]:
    out = []
    for uid in uids:
        ok, d = m.uid("fetch", uid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
        if ok != "OK" or not d or not isinstance(d[0], tuple):
            continue
        msg = email.message_from_bytes(d[0][1])
        nome, ender = email.utils.parseaddr(_texto(msg.get("From")))
        try:
            quando = email.utils.parsedate_to_datetime(msg.get("Date")).astimezone().strftime("%d/%m %H:%M")
        except (TypeError, ValueError):
            quando = ""
        out.append({"id": uid.decode(), "de": nome or ender, "email": ender, "quando": quando,
                    "assunto": _texto(msg.get("Subject")) or "(sem assunto)"})
    return out


def _na_caixa(fn):
    m = _imap()
    try:
        m.select("INBOX", readonly=True)
        return fn(m)
    finally:
        try:
            m.logout()
        except Exception:  # noqa: BLE001
            pass


def gmail_novos(n: int = 8) -> dict:
    def buscar(m):
        ok, d = m.uid("search", None, "UNSEEN")
        uids = d[0].split() if ok == "OK" and d and d[0] else []
        return {"nao_lidos": len(uids), "emails": _cabecalhos(m, uids[-n:][::-1])}
    return _guardado(f"gmail{n}", 90, lambda: _na_caixa(buscar))


def gmail_buscar(termo: str, n: int = 6) -> str:
    """Acha pelo jeito de buscar do próprio Gmail e traz o texto do mais recente."""
    def buscar(m):
        m.literal = re.sub(r'["\r\n]', " ", termo).encode("utf-8")
        ok, d = m.uid("search", "CHARSET", "UTF-8", "X-GM-RAW")
        uids = d[0].split() if ok == "OK" and d and d[0] else []
        achados = _cabecalhos(m, uids[-n:][::-1])
        if not achados:
            return f"Nenhum e-mail com “{termo}”."
        ok, d = m.uid("fetch", achados[0]["id"].encode(), "(BODY.PEEK[])")
        corpo = _corpo(email.message_from_bytes(d[0][1])) if ok == "OK" and d and isinstance(d[0], tuple) else ""
        return ("\n".join(f"- {e['quando']} {e['de']}: {e['assunto']}" for e in achados)
                + f"\n\nO mais recente diz:\n{corpo[:3000]}")
    return _na_caixa(buscar)


def _corpo(msg) -> str:
    corpo = ""
    for parte in msg.walk():
        tipo = parte.get_content_type()
        if tipo not in ("text/plain", "text/html") or "attachment" in str(parte.get("Content-Disposition")):
            continue
        txt = (parte.get_payload(decode=True) or b"").decode(parte.get_content_charset() or "utf-8", "replace")
        if tipo == "text/html":
            txt = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", txt)
        corpo = re.sub(r"\s+", " ", txt).strip()
        if tipo == "text/plain" and corpo:
            break
    return corpo


def gmail_mandar(para: str, assunto: str, texto: str) -> str:
    c = ler("gmail")
    if not (c.get("email") and c.get("senha_app")):
        raise RuntimeError("o Gmail não está ligado (Configurações, Conexões)")
    if "@" not in para:
        raise RuntimeError("falta o endereço de e-mail da pessoa")
    msg = MIMEText(texto, "plain", "utf-8")
    msg["Subject"], msg["From"], msg["To"] = assunto, c["email"], para
    msg["Date"] = email.utils.formatdate(localtime=True)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=20) as s:
        s.login(c["email"], c["senha_app"])
        s.sendmail(c["email"], [para], msg.as_string())
    return f"E-mail enviado para {para}."


# ───────────── Agenda (endereço secreto iCal: só leitura) ─────────────
def _baixar(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Jarvis"}), timeout=15) as r:
        return r.read().decode("utf-8", "replace")


def agenda_ligar(url: str) -> dict:
    url = url.strip().replace("webcal://", "https://")
    if not url.startswith("https://") or ".ics" not in url:
        return {"ok": False, "erro": "Cole o “Endereço secreto no formato iCal” (termina em .ics)."}
    try:
        if "BEGIN:VCALENDAR" not in _baixar(url)[:4000]:
            return {"ok": False, "erro": "Esse endereço não é de uma agenda."}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "erro": f"Não abriu: {str(e)[:120]}"}
    salvar("agenda", {"ics": url})
    return {"ok": True}


def _data(valor: str, params: str = "") -> tuple[datetime, bool]:
    valor = valor.strip()
    if "VALUE=DATE" in params.replace("VALUE=DATE-TIME", "") or re.fullmatch(r"\d{8}", valor):
        return datetime.strptime(valor[:8], "%Y%m%d"), True
    d = datetime.strptime(valor[:15], "%Y%m%dT%H%M%S")
    if valor.endswith("Z"):
        d = d.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
    return d, False


def ler_ics(texto: str) -> list[dict]:
    eventos, ev = [], None
    limpo = lambda v: re.sub(r"\\([,;\\])", r"\1", v.replace("\\n", " ").replace("\\N", " "))
    for l in re.sub(r"\r?\n[ \t]", "", texto).splitlines():
        if l == "BEGIN:VEVENT":
            ev = {"fora": set()}
        elif l == "END:VEVENT" and ev is not None:
            if "inicio" in ev:
                eventos.append(ev)
            ev = None
        elif ev is not None and ":" in l:
            chave, valor = l.split(":", 1)
            nome, _, params = chave.partition(";")
            try:
                if nome == "DTSTART":
                    ev["inicio"], ev["dia_todo"] = _data(valor, params)
                elif nome == "DTEND":
                    ev["fim"] = _data(valor, params)[0]
                elif nome == "RRULE":
                    ev["regra"] = dict(p.split("=", 1) for p in valor.split(";") if "=" in p)
                elif nome == "EXDATE":
                    ev["fora"] |= {_data(v, params)[0].date() for v in valor.split(",")}
                elif nome == "RECURRENCE-ID":
                    ev["troca"] = _data(valor, params)[0].date()
                elif nome in ("SUMMARY", "LOCATION", "UID", "STATUS"):
                    ev[nome.lower()] = limpo(valor)
            except ValueError:
                pass
    return eventos


_DIAS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


def _cai(d: date, d0: date, r: dict) -> bool:
    """O evento que começou em d0 e se repete pela regra r acontece no dia d?"""
    k, freq = max(1, int(r.get("INTERVAL") or 1)), r.get("FREQ")
    dias = [x for x in r.get("BYDAY", "").split(",") if x[-2:] in _DIAS]
    if freq == "DAILY":
        return (d - d0).days % k == 0 and (not dias or d.weekday() in [_DIAS[x[-2:]] for x in dias])
    if freq == "WEEKLY":
        seg = lambda x: x - timedelta(days=x.weekday())
        return ((seg(d) - seg(d0)).days // 7) % k == 0 and d.weekday() in ([_DIAS[x[-2:]] for x in dias] or [d0.weekday()])
    if freq == "YEARLY":
        return (d.year - d0.year) % k == 0 and (d.month, d.day) == (d0.month, d0.day)
    if freq != "MONTHLY" or ((d.year - d0.year) * 12 + d.month - d0.month) % k:
        return False
    ultimo = (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    if r.get("BYMONTHDAY"):
        return d.day in [int(x) if int(x) > 0 else ultimo.day + 1 + int(x) for x in r["BYMONTHDAY"].split(",")]
    if dias:
        for x in dias:
            n = int(x[:-2] or 0)
            if d.weekday() == _DIAS[x[-2:]] and (n == 0 or n == (d.day - 1) // 7 + 1 or n == -((ultimo.day - d.day) // 7 + 1)):
                return True
        return False
    return d.day == d0.day


def _vezes(ev: dict, ini: datetime, fim: datetime) -> list[datetime]:
    d0, r = ev["inicio"], ev.get("regra")
    if not r:
        acaba = ev.get("fim") or d0
        return [d0] if ini <= d0 < fim or d0 < ini < acaba else []
    ate = _data(r["UNTIL"])[0] if r.get("UNTIL") else None
    if ate and len(r["UNTIL"]) == 8:
        ate += timedelta(days=1)
    resta = int(r["COUNT"]) if r.get("COUNT", "").isdigit() else None
    d = d0.date() if resta is not None else max(d0, ini).date()     # com contagem, preciso contar desde o começo
    out = []
    while d < fim.date() and (resta is None or resta > 0):
        q = datetime.combine(d, d0.time())
        if ate and q > ate:
            break
        if _cai(d, d0.date(), r):
            if resta is not None:
                resta -= 1
            if q >= ini and d not in ev["fora"]:
                out.append(q)
        d += timedelta(days=1)
    return out


def agenda(dias: int = 7) -> list[dict]:
    """Compromissos de hoje até `dias` à frente, em ordem."""
    url = ler("agenda").get("ics")
    if not url:
        raise RuntimeError("a agenda não está ligada (Configurações, Conexões)")
    eventos = _guardado("ics", 300, lambda: ler_ics(_baixar(url)))
    hoje = datetime.combine(date.today(), datetime.min.time())
    fim = hoje + timedelta(days=max(1, min(400, dias)))
    trocados = {(e.get("uid"), e["troca"]) for e in eventos if e.get("troca")}
    out = []
    for e in eventos:
        if e.get("status") == "CANCELLED":
            continue
        for q in _vezes(e, hoje, fim):
            if e.get("troca") or (e.get("uid"), q.date()) not in trocados:
                out.append({"titulo": e.get("summary") or "(sem título)", "inicio": q, "dia_todo": bool(e.get("dia_todo")),
                            "local": e.get("location", "")})
    return sorted(out, key=lambda x: (x["inicio"], not x["dia_todo"]))


def agenda_texto(dias: int = 7) -> str:
    itens = agenda(dias)
    if not itens:
        return "Nenhum compromisso na agenda nesse período."
    nomes = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")
    return "\n".join(f"- {nomes[e['inicio'].weekday()]} {e['inicio']:%d/%m}" + ("" if e["dia_todo"] else f" {e['inicio']:%H:%M}")
                     + f": {e['titulo']}" + (f" ({e['local']})" if e["local"] else "") for e in itens)


# ───────────── LG ThinQ (token pessoal de connect-pat.lgthinq.com) ─────────────
LG_CHAVE = "v6GFvkweNo7DK7yD3ylIZ9w52aKBU0eJ7wLXkSR3"     # chave pública do ThinQ Connect: é a mesma para todo mundo
LG_REGIAO = {"america": "https://api-aic.lgthinq.com", "europa": "https://api-eic.lgthinq.com", "asia": "https://api-kic.lgthinq.com"}
# tipo do aparelho -> (nome do campo, ligar, desligar). Os outros tipos a LG só deixa ler.
LG_LIGA = {"DEVICE_AIR_CONDITIONER": ("airConOperationMode", "POWER_ON", "POWER_OFF"),
           "DEVICE_AIR_PURIFIER": ("airPurifierOperationMode", "POWER_ON", "POWER_OFF"),
           "DEVICE_AIR_PURIFIER_FAN": ("airFanOperationMode", "POWER_ON", "POWER_OFF"),
           "DEVICE_DEHUMIDIFIER": ("dehumidifierOperationMode", "POWER_ON", "POWER_OFF"),
           "DEVICE_HUMIDIFIER": ("humidifierOperationMode", "POWER_ON", "POWER_OFF")}


def _lg(metodo: str, caminho: str, corpo: dict | None = None, conta: dict | None = None):
    c = conta or ler("lg")
    if not c.get("token"):
        raise RuntimeError("a LG não está ligada (Configurações, Conexões)")
    cab = {"Authorization": "Bearer " + c["token"], "x-country": (c.get("pais") or "BR").upper(), "x-client-id": c.get("client_id", ""),
           "x-message-id": base64.urlsafe_b64encode(uuid.uuid4().bytes).decode()[:22], "x-api-key": LG_CHAVE,
           "x-service-phase": "OP", "Content-Type": "application/json"}
    if metodo == "POST":
        cab["x-conditional-control"] = "true"
    req = urllib.request.Request(LG_REGIAO.get(c.get("regiao"), LG_REGIAO["america"]) + caminho, method=metodo, headers=cab,
                                 data=json.dumps(corpo).encode() if corpo is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            d = json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            erro = (json.loads(e.read()).get("error") or {}).get("message", "")
        except ValueError:
            erro = ""
        raise RuntimeError("a LG não aceitou o token" if e.code in (401, 403) else f"a LG respondeu {e.code} {erro}"[:160]) from None
    return d.get("response", d)


def _lg_lista(cru) -> list[dict]:
    out = []
    for d in cru or []:
        i = d.get("deviceInfo") or {}
        out.append({"id": d.get("deviceId"), "nome": i.get("alias") or i.get("modelName") or "Aparelho", "tipo": i.get("deviceType", "")})
    return out


def lg_ligar_conta(token: str) -> dict:
    c = {"token": token.strip(), "client_id": f"jarvis-{uuid.uuid4()}", "regiao": "america", "pais": "BR"}
    if len(c["token"]) < 20:
        return {"ok": False, "erro": "Cole o token inteiro que a LG mostrou."}
    try:
        n = len(_lg_lista(_lg("GET", "/devices", conta=c)))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "erro": str(e)[:160]}
    salvar("lg", c)
    return {"ok": True, "aparelhos": n}


def lg_aparelhos() -> list[dict]:
    return _guardado("lg", 120, lambda: _lg_lista(_lg("GET", "/devices")))


_COMUNS = {"o", "a", "os", "as", "do", "da", "de", "meu", "minha", "no", "na"}
_APELIDOS = {"ar condicionado": "air_conditioner", "ar": "air_conditioner", "geladeira": "refrigerator", "maquina de lavar": "washer",
             "maquina": "washer", "secadora": "dryer", "lava loucas": "dish_washer", "purificador de ar": "air_purifier",
             "purificador": "air_purifier", "umidificador": "_humidifier", "desumidificador": "dehumidifier"}


def _lg_acha(nome: str) -> dict:
    """Pelo nome que ela deu no app da LG ou pelo tipo do aparelho ("o ar condicionado da sala")."""
    lista = lg_aparelhos()
    if not lista:
        raise RuntimeError("não achei nenhum aparelho na sua conta da LG")
    limpo = lambda t: " ".join(re.sub(r"\W+", " ", dados.sem_acento(t)).split())
    tem = lambda ps, d: all(p in limpo(d["nome"]).split() for p in ps)
    alvo = limpo(nome)
    ps = [p for p in alvo.split() if p not in _COMUNS]
    bate = [d for d in lista if tem(ps, d)] if ps else []
    for k in sorted(_APELIDOS, key=len, reverse=True):
        if not bate and f" {k} " in f" {alvo} ":
            resto = [p for p in f" {alvo} ".replace(f" {k} ", " ").split() if p not in _COMUNS]
            bate = [d for d in lista if _APELIDOS[k] in d["tipo"].lower() and tem(resto, d)]
            break
    if len(bate) == 1 or not ps and len(lista) == 1:
        return (bate or lista)[0]
    if bate:
        raise RuntimeError("qual? " + ", ".join(d["nome"] for d in bate))
    raise RuntimeError(f"não achei “{nome}”. Aparelhos: " + ", ".join(d["nome"] for d in lista))


def lg_mandar(nome: str, ligar: bool) -> str:
    d = _lg_acha(nome)
    if d["tipo"] not in LG_LIGA:
        raise RuntimeError(f"a LG não deixa ligar nem desligar {d['nome']} por fora do app dela, só ler")
    campo, on, off = LG_LIGA[d["tipo"]]
    _lg("POST", f"/devices/{d['id']}/control", {"operation": {campo: on if ligar else off}})
    return f"{d['nome']}: {'ligado' if ligar else 'desligado'}."


def casa_texto() -> str:
    linhas = []
    for d in lg_aparelhos():
        try:
            est = _lg("GET", f"/devices/{d['id']}/state")
            est = json.dumps(est, ensure_ascii=False)[:400]
        except Exception as e:  # noqa: BLE001
            est = str(e)[:80]
        linhas.append(f"- {d['nome']} ({d['tipo'].replace('DEVICE_', '').replace('_', ' ').lower()}): {est}")
    return "\n".join(linhas) or "Nenhum aparelho na conta da LG."

# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""A "Depuração sem fio" do Android (ADB, a ferramenta do Google): mexer no celular pelo Wi-Fi, sem cabo e sem acessibilidade.

    qr()                       -> QR para ler em Opções do desenvolvedor, Depuração sem fio, Parear com QR code
    parear_codigo("482913")    -> o outro jeito: o código de 6 números que o celular mostra
    aparelho()                 -> {"serial", "modelo"} do celular ligado agora, ou None
    foto(serial)               -> (imagem BGR, largura, altura)
    toque / arrasto / tecla / texto / ler_tela / preparar

Só existem aqui ordens fixas: nenhum texto de IA vira comando no celular. O que é digitado vai entre aspas, letra por letra conferida.
Quem liga é a pessoa, no próprio celular, e ela desliga quando quiser desligando a Depuração sem fio.
"""
from __future__ import annotations

import io
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import unicodedata
import urllib.request
import zipfile
from pathlib import Path

import onde

PASTA = onde.DADOS
OFICIAL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
APP = "app.jarvis.ilha"
_CRIA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TECLAS = {"voltar": 4, "inicio": 3, "recentes": 187, "enter": 66, "apagar": 67, "del": 112, "tab": 61, "esc": 111, "cima": 19, "baixo": 20,
          "esquerda": 21, "direita": 22, "acordar": 224, "dormir": 223, "volume_mais": 24, "volume_menos": 25, "colar": 279, "espaco": 62}


# ---------------- o programa ----------------
def _marca() -> Path:
    return PASTA / "celular-sem-fio"


def ligado() -> bool:
    """Só procuro o celular pelo Wi-Fi depois que a pessoa ligou isso uma vez."""
    return _marca().exists()


def _ligou(sim: bool) -> None:
    if sim:
        PASTA.mkdir(parents=True, exist_ok=True)
        _marca().write_text("sim", encoding="utf-8")
    else:
        _marca().unlink(missing_ok=True)
    _memo.update(t=0.0, v=None)


def achar_exe() -> Path | None:
    casa = Path.home()
    for p in (PASTA / "bin" / "platform-tools" / "adb.exe", onde.BASE / "bin" / "platform-tools" / "adb.exe",
              casa / "AppData/Local/Android/Sdk/platform-tools/adb.exe", casa / "AndroidKit/sdk/platform-tools/adb.exe"):
        if p.is_file():
            return p
    p = shutil.which("adb")
    return Path(p) if p else None


def baixar_exe() -> Path:
    """Do endereço oficial do Google, só quando a pessoa pede para ligar o celular sem fio."""
    pronto = achar_exe()
    if pronto:
        return pronto
    with urllib.request.urlopen(OFICIAL, timeout=60) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    destino = PASTA / "bin" / "platform-tools"
    destino.mkdir(parents=True, exist_ok=True)
    for n in z.namelist():                 # só os três que importam, sem confiar no caminho que vem no zip
        nome = n.rsplit("/", 1)[-1]
        if nome in ("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll", "NOTICE.txt"):
            (destino / nome).write_bytes(z.read(n))
    return destino / "adb.exe"


def _rodar(args: list[str], espera: float = 15, entrada: bytes | None = None) -> tuple[int, bytes, bytes]:
    exe = achar_exe()
    if not exe:
        raise RuntimeError("falta a ferramenta do Google para ligar o celular sem fio")
    try:
        r = subprocess.run([str(exe), *args], input=entrada, capture_output=True, timeout=espera, creationflags=_CRIA)
    except subprocess.TimeoutExpired:
        raise RuntimeError("o celular demorou para responder pelo Wi-Fi") from None
    return r.returncode, r.stdout, r.stderr


RODAR = _rodar             # os testes trocam


def _txt(args: list[str], espera: float = 15) -> str:
    cod, out, err = RODAR(args, espera)
    return (out + (b"\n" + err if err else b"")).decode("utf-8", "replace").strip()


# ---------------- achar e parear ----------------
def aparelhos() -> list[dict]:
    if not achar_exe() and RODAR is _rodar:
        return []
    out = []
    for l in _txt(["devices", "-l"], 12).splitlines():
        m = re.match(r"(\S+)\s+(device|offline|unauthorized)\b(.*)", l)
        if m:
            mod = re.search(r"model:(\S+)", m[3])
            out.append({"serial": m[1], "estado": m[2], "modelo": mod[1].replace("_", " ") if mod else "Android",
                        "sem_fio": "_adb-tls" in m[1] or bool(re.match(r"[\d.]+:\d+$", m[1]))})
    return out


_memo: dict = {"t": 0.0, "v": None}


def aparelho(novo: bool = False) -> dict | None:
    """O celular ligado agora. Lembra a resposta por 4 s: quem pergunta é cada toque."""
    if not ligado():
        return None
    if not novo and time.time() - _memo["t"] < 4:
        return _memo["v"]
    try:
        bons = [a for a in aparelhos() if a["estado"] == "device"]
    except RuntimeError:
        bons = []
    _memo.update(t=time.time(), v=next((a for a in bons if a["sem_fio"]), bons[0] if bons else None))
    return _memo["v"]


def servicos() -> list[tuple[str, str, str]]:
    """Quem está se anunciando no Wi-Fi: (nome, tipo, ip:porta)."""
    out = []
    for l in _txt(["mdns", "services"], 10).splitlines():
        p = l.split()
        if len(p) >= 3 and "_adb-tls-" in p[1] and re.match(r"[\d.]+:\d+$", p[2]):
            out.append((p[0], p[1].strip(".").removesuffix("._tcp"), p[2]))
    return out


def qr() -> dict:
    """Um QR por vez. O celular lê, se anuncia com este nome e só aceita quem sabe a senha."""
    nome, senha = "jarvis-" + secrets.token_hex(4), secrets.token_hex(6)
    return {"nome": nome, "senha": senha, "texto": f"WIFI:T:ADB;S:{nome};P:{senha};;"}


def _pareou(endereco: str, senha: str) -> str:
    if not re.fullmatch(r"[\d.]{7,15}:\d{2,5}", endereco) or not re.fullmatch(r"[0-9a-f]{6,16}", senha):
        raise ValueError("esse código não serve")
    r = _txt(["pair", endereco, senha], 20)
    if "Successfully paired" not in r:
        raise RuntimeError("o celular não aceitou o código. Gere outro e tente de novo")
    return r


def esperar_qr(q: dict, parar: threading.Event, tempo: float = 120) -> dict:
    """Espera ele ler o QR, pareia e liga. Devolve o aparelho."""
    fim = time.time() + tempo
    while time.time() < fim and not parar.is_set():
        s = next((s for s in servicos() if s[0] == q["nome"] and "pairing" in s[1]), None)
        if s:
            _pareou(s[2], q["senha"])
            return conectar()
        parar.wait(1.0)
    raise RuntimeError("não vi o celular ler o QR. Confira se ele e o PC estão no mesmo Wi-Fi")


def parear_codigo(codigo: str, endereco: str = "") -> dict:
    c = re.sub(r"\D", "", codigo or "")
    if len(c) != 6:
        raise ValueError("o código tem 6 números")
    endereco = endereco.strip() or next((s[2] for s in servicos() if "pairing" in s[1]), "")
    if not endereco:
        raise RuntimeError("não achei o celular no Wi-Fi. Deixe a tela “Parear com código” aberta nele")
    _pareou(endereco, c)
    return conectar()


def conectar(tempo: float = 12) -> dict:
    """O próprio ADB costuma ligar sozinho depois de pareado; se não ligou, procuro o endereço."""
    _ligou(True)
    fim = time.time() + tempo
    while True:
        a = aparelho(novo=True)
        if a:
            return a
        for _, tipo, onde_ in servicos():
            if "connect" in tipo:
                _txt(["connect", onde_], 10)
        if time.time() > fim:
            raise RuntimeError("pareou, mas o celular não apareceu. Desligue e ligue a Depuração sem fio nele")
        time.sleep(0.8)


def desligar() -> None:
    _ligou(False)
    _txt(["disconnect"], 8)
    _Boca.fechar()


# ---------------- ver ----------------
def foto(serial: str):
    import cv2
    import numpy as np
    cod, out, _ = RODAR(["-s", serial, "exec-out", "screencap", "-p"], 12)
    i = out.find(b"\x89PNG")                       # alguns aparelhos escrevem um aviso antes
    img = cv2.imdecode(np.frombuffer(out[i:], np.uint8), cv2.IMREAD_COLOR) if cod == 0 and i >= 0 else None
    if img is None:
        raise RuntimeError("a tela do celular não veio pelo Wi-Fi")
    return img, img.shape[1], img.shape[0]


def tamanho(serial: str, deitado: bool = False) -> tuple[int, int]:
    m = re.findall(r"(\d+)x(\d+)", _txt(["-s", serial, "shell", "wm", "size"], 8))
    if not m:
        raise RuntimeError("o celular não disse o tamanho da tela")
    a, b = sorted(map(int, m[-1]))
    return (b, a) if deitado else (a, b)


# ---------------- mexer ----------------
class _Boca:
    """Um shell que fica aberto: abrir um novo a cada toque custaria meio segundo."""
    p: subprocess.Popen | None = None
    serial = ""
    trava = threading.Lock()

    @classmethod
    def dizer(cls, serial: str, linha: str) -> None:
        with cls.trava:
            for vez in range(2):
                if cls.p is None or cls.p.poll() is not None or cls.serial != serial:
                    cls._fechar()
                    cls.serial = serial
                    cls.p = subprocess.Popen([str(achar_exe()), "-s", serial, "shell"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL, creationflags=_CRIA)
                try:
                    cls.p.stdin.write((linha + "\n").encode("ascii"))
                    cls.p.stdin.flush()
                    return
                except OSError:
                    cls._fechar()
            raise RuntimeError("perdi o celular no Wi-Fi")

    @classmethod
    def _fechar(cls) -> None:
        if cls.p:
            try:
                cls.p.kill()
            except OSError:
                pass
            cls.p = None

    @classmethod
    def fechar(cls) -> None:
        with cls.trava:
            cls._fechar()


DIZER = _Boca.dizer        # os testes trocam


def toque(serial: str, x: int, y: int, ms: int = 0) -> None:
    x, y = int(x), int(y)
    DIZER(serial, f"input swipe {x} {y} {x} {y} {min(3000, int(ms))}" if ms > 250 else f"input tap {x} {y}")


def arrasto(serial: str, x1: int, y1: int, x2: int, y2: int, ms: int = 300) -> None:
    DIZER(serial, f"input swipe {int(x1)} {int(y1)} {int(x2)} {int(y2)} {max(60, min(4000, int(ms)))}")


def tecla(serial: str, nome: str) -> None:
    if nome == "notificacoes":
        return DIZER(serial, "cmd statusbar expand-notifications")
    if nome not in TECLAS:
        raise ValueError(f"não conheço a tecla {nome}")
    DIZER(serial, f"input keyevent {TECLAS[nome]}")


def simples(t: str) -> bool:
    """Dá para digitar pelo ADB? Ele só entende letra sem acento."""
    return all(32 <= ord(c) < 127 for c in t)


def entre_aspas(t: str) -> str:
    """O texto dele como um argumento só do shell do celular: nada ali dentro vira comando."""
    if not simples(t):
        raise ValueError("só letra sem acento")
    # "%s" é o espaço do `input text`; um % de verdade seguido de s seria trocado, então sai separado
    return "'" + t.replace("'", "'\\''").replace(" ", "%s") + "'"


def texto(serial: str, t: str) -> None:
    """Digita no campo que está aberto. Com acento, quem chama deve colar pelo app; aqui sai sem acento."""
    t = "".join(c for c in unicodedata.normalize("NFD", t.replace("\r", "")) if unicodedata.category(c) != "Mn")
    for i, linha in enumerate(t.split("\n")):
        if i:
            tecla(serial, "enter")
        linha = "".join(c for c in linha if 32 <= ord(c) < 127)
        for p in re.split(r"(?<=%)(?=s)", linha):             # "100%satisfeito" não pode virar "100 atisfeito"
            for k in range(0, len(p), 200):
                DIZER(serial, "input text " + entre_aspas(p[k:k + 200]))


def _nos(serial: str):
    import xml.etree.ElementTree as ET
    bruto = _txt(["-s", serial, "exec-out", "uiautomator", "dump", "/dev/tty"], 20)
    a, b = bruto.find("<hierarchy"), bruto.rfind("</hierarchy>")
    if a < 0 or b < 0 or "<!DOCTYPE" in bruto or "<!ENTITY" in bruto:
        raise RuntimeError("não consegui ler a tela do celular agora")
    return ET.fromstring(bruto[a:b + 12])


_LADOS = re.compile(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")


def mapa(serial: str) -> dict:
    """A tela no mesmo formato do app (Dedos.itens): cada coisa com o lugar de 0 a 1000, a janela de cima primeiro. Senha nunca vem."""
    raiz = _nos(serial)
    w, h = tamanho(serial, raiz.get("rotation") in ("1", "3"))
    out, app = [], ""
    for n in raiz.iter("node"):
        m = _LADOS.match(n.get("bounds") or "")
        app = app or n.get("package") or ""
        t = (n.get("text") or n.get("content-desc") or "").strip().replace("\n", " ")[:200]
        fl = ("c" if "EditText" in (n.get("class") or "") else "") + ("b" if n.get("clickable") == "true" else "") \
            + ("s" if n.get("password") == "true" else "") + ("f" if n.get("focused") == "true" else "")
        if m and (t or fl):
            x1, y1, x2, y2 = map(int, m.groups())
            out.append(["" if "s" in fl else t, fl, x1 * 1000 // w, y1 * 1000 // h, x2 * 1000 // w, y2 * 1000 // h, n.get("package") or app])
    return {"app": app, "bloqueado": app == "com.android.systemui", "itens": out[:400]}


_PACOTES = {"whatsapp": "com.whatsapp", "instagram": "com.instagram.android", "youtube": "com.google.android.youtube", "spotify": "com.spotify.music",
            "tiktok": "com.zhiliaoapp.musically", "chrome": "com.android.chrome", "gmail": "com.google.android.gm", "facebook": "com.facebook.katana",
            "mapas": "com.google.android.apps.maps", "maps": "com.google.android.apps.maps", "netflix": "com.netflix.mediaclient",
            "play store": "com.android.vending", "telegram": "org.telegram.messenger", "x": "com.twitter.android", "twitter": "com.twitter.android"}


def pacote(serial: str, nome: str) -> str:
    """O nome técnico do app. Só devolve um que existe no celular."""
    from rapido import limpo
    n = limpo(nome)
    tem = re.findall(r"package:([\w.]+)", _txt(["-s", serial, "shell", "pm", "list", "packages"], 12))
    if _PACOTES.get(n) in tem or n in tem:
        return _PACOTES.get(n) if _PACOTES.get(n) in tem else n
    achou = sorted((p for p in tem if n and n.replace(" ", "") in p), key=len)
    if not achou:
        raise ValueError(f"não achei o app “{nome}” no celular")
    return achou[0]


def abrir_app(serial: str, pkg: str) -> None:
    if not re.fullmatch(r"[\w.]+", pkg):
        raise ValueError("app estranho")
    if "No activities" in _txt(["-s", serial, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], 12):
        raise RuntimeError("esse app não abre direto")


def fechar_app(serial: str, pkg: str) -> None:
    if not re.fullmatch(r"[\w.]+", pkg):
        raise ValueError("app estranho")
    if pkg in (APP, "android", "com.android.systemui"):
        raise PermissionError("esse eu não fecho")
    _txt(["-s", serial, "shell", "am", "force-stop", pkg], 12)


def info(serial: str) -> str:
    sh = ["-s", serial, "shell"]
    g = lambda k: _txt([*sh, "getprop", k], 8)          # noqa: E731
    bat = re.search(r"level: (\d+)", _txt([*sh, "dumpsys", "battery"], 8))
    df = re.findall(r"(\d+)\s+(\d+)\s+(\d+)\s+\d+%", _txt([*sh, "df", "-k", "/data"], 8))
    mem = dict(re.findall(r"(MemTotal|MemAvailable):\s+(\d+)", _txt([*sh, "cat", "/proc/meminfo"], 8)))
    p = [f"{g('ro.product.manufacturer').capitalize()} {g('ro.product.model')}, Android {g('ro.build.version.release')}"]
    if bat:
        p.append(f"bateria em {bat[1]}%")
    if df:
        p.append(f"{int(df[-1][2]) / 2**20:.0f} GB livres de {int(df[-1][0]) / 2**20:.0f}")
    if len(mem) == 2:
        p.append(f"memória: {int(mem['MemAvailable']) / 2**20:.1f} GB livres de {int(mem['MemTotal']) / 2**20:.1f}")
    return "; ".join(p) + "."


_IMG, _VID = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif"), (".mp4", ".mkv", ".mov", ".3gp", ".webm")


def pegar(serial: str, tipo: str, nome: str, pasta: Path) -> Path:
    """Traz do celular o arquivo mais novo daquele tipo ou nome. O nome é procurado aqui, não vira comando lá."""
    from rapido import limpo
    fora = _txt(["-s", serial, "shell", "find /sdcard/DCIM /sdcard/Pictures /sdcard/Movies /sdcard/Download /sdcard/Documents /sdcard/Recordings "
                 "-type f -exec stat -c '%Y|%s|%n' {} + 2>/dev/null"], 40)
    l = []
    for x in fora.splitlines():
        q = x.split("|", 2)
        if len(q) == 3 and q[0].isdigit() and q[2].startswith("/sdcard/") and "/." not in q[2]:
            n = q[2].lower()
            prnt = "screenshot" in n or "captura" in n
            bom = {"foto": n.endswith(_IMG) and not prnt, "print": n.endswith(_IMG) and prnt, "video": n.endswith(_VID)}.get(tipo, True)
            if bom and all(w in limpo(n) for w in limpo(nome).split()):
                l.append((int(q[0]), q[2]))
    if not l:
        raise ValueError("não achei esse arquivo no celular")
    orig = max(l)[1]
    pasta.mkdir(parents=True, exist_ok=True)
    d, i = pasta / re.sub(r'[<>:"|?*\x00-\x1f]', "_", orig.rsplit("/", 1)[-1]), 2
    base = d
    while d.exists():
        d, i = base.with_stem(f"{base.stem} ({i})"), i + 1
    cod, out, err = RODAR(["-s", serial, "pull", orig, str(d)], 300)
    if cod or not d.is_file():
        raise RuntimeError("o arquivo não veio pelo Wi-Fi")
    return d


def itens(serial: str) -> list[dict]:
    """O que está escrito na tela, com o lugar de cada coisa."""
    out = []
    for n in _nos(serial).iter("node"):
        t = (n.get("text") or n.get("content-desc") or "").strip()
        m = _LADOS.match(n.get("bounds") or "")
        campo = "EditText" in (n.get("class") or "")
        if not m or not (t or campo) or n.get("password") == "true":
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        out.append({"texto": t[:400], "campo": campo, "botao": n.get("clickable") == "true", "x": (x1 + x2) // 2, "y": (y1 + y2) // 2, "app": n.get("package") or ""})
    return out


def ler_tela(serial: str) -> str:
    its = itens(serial)
    vistos = dict.fromkeys(i["texto"].replace("\n", " ") + (" [campo]" if i["campo"] else " [botão]" if i["botao"] else "") for i in its if i["texto"])
    return (f"Tela agora (app {its[0]['app'] if its else '?'}):\n" + "\n".join(vistos))[:3600] if vistos else "Tela sem texto que eu consiga ler."


def tocar_em(serial: str, alvo: str) -> str:
    from rapido import limpo
    a, its = limpo(alvo), [i for i in itens(serial) if i["texto"]]
    achou = (next((i for i in its if limpo(i["texto"]) == a), None) or next((i for i in its if limpo(i["texto"]).startswith(a)), None)
             or next((i for i in its if a and a in limpo(i["texto"])), None))
    if not achou:
        raise ValueError(f"não achei “{alvo}”. Na tela tem: " + " · ".join(dict.fromkeys(i["texto"][:60] for i in its[:14])))
    toque(serial, achou["x"], achou["y"])
    return f"Toquei em “{achou['texto'][:60]}”."


# ---------------- instalar e liberar sem cabo ----------------
_PERMISSOES = ["CAMERA", "RECORD_AUDIO", "READ_CONTACTS", "CALL_PHONE", "ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION", "READ_CALENDAR",
               "WRITE_CALENDAR", "POST_NOTIFICATIONS", "BLUETOOTH_CONNECT"]


def instalar(serial: str, apk: Path) -> str:
    r = _txt(["-s", serial, "install", "-r", str(apk)], 180)
    if "Success" not in r:
        if "SIGNATURES" in r or "INCOMPATIBLE" in r:
            raise RuntimeError("o app que está no celular foi feito com outra chave. Apague ele no celular e tente de novo")
        raise RuntimeError("o celular não deixou instalar: " + (re.search(r"INSTALL_\w+", r) or [r[-120:]])[0])
    return "App completo instalado."


def preparar(serial: str) -> list[str]:
    """Liga no celular o que a pessoa ligaria à mão, uma tela de cada vez. Só o app do Jarvis, só esta lista."""
    sh = ["-s", serial, "shell"]
    pacote = _txt([*sh, "dumpsys", "package", APP], 15)
    if f"Package [{APP}]" not in pacote:
        raise RuntimeError("o app do Jarvis não está instalado nesse celular")
    feito = []
    for p in _PERMISSOES:
        _txt([*sh, "pm", "grant", APP, "android.permission." + p], 8)
    feito.append("câmera, microfone, contatos, lugar e agenda")
    for op in ("SYSTEM_ALERT_WINDOW", "PROJECT_MEDIA", "ACCESS_RESTRICTED_SETTINGS"):
        _txt([*sh, "appops", "set", APP, op, "allow"], 8)
    feito += ["aparecer sobre outros apps", "mostrar a tela no PC sem perguntar toda vez"]
    _txt([*sh, "dumpsys", "deviceidle", "whitelist", "+" + APP], 8)
    _txt([*sh, "cmd", "notification", "allow_dnd", APP], 8)
    feito += ["ficar sempre ligado", "não perturbe"]
    if ".Dedos" in pacote:
        eu, chave = f"{APP}/{APP}.Dedos", ["settings", "get", "secure", "enabled_accessibility_services"]
        atual = [x for x in _txt([*sh, *chave], 8).splitlines()[:1] if x and x != "null"]
        lista = [x for x in (atual[0].split(":") if atual else []) if re.fullmatch(r"[\w.]+/[\w.$]+", x)]      # os dos outros apps continuam
        if eu not in lista:
            _txt([*sh, "settings", "put", "secure", "enabled_accessibility_services", ":".join([*lista, eu])], 8)
        _txt([*sh, "settings", "put", "secure", "accessibility_enabled", "1"], 8)
        _txt([*sh, "cmd", "notification", "allow_listener", f"{APP}/{APP}.Ouvidos"], 8)
        feito += ["mexer na tela", "ler mensagens"]
    return feito

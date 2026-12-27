# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""O vigia do PC: o que está aberto e pesando, como está a máquina, e aviso só quando algo realmente atrapalha.

    vigia.texto_programas()   -> os que mais usam memória e processador
    vigia.encerrar("chrome")  -> fecha à força (quem chama já pediu o sim)
    vigia.saude()             -> {"memoria", "cpu", "discos", "bateria", "travados"}
    vigia.Vigia(avisar)       -> thread que avisa: disco no fim, memória cheia, programa travado, bateria no fim

Um problema precisa durar para virar aviso, e o mesmo aviso não volta antes de 6 horas.
"""
from __future__ import annotations

import ctypes
import os
import threading
import time
from ctypes import wintypes

import psutil

# derrubar um destes trava ou desliga o Windows
INTOCAVEIS = {"system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe",
              "dwm.exe", "explorer.exe", "fontdrvhost.exe", "sihost.exe", "ctfmon.exe", "memory compression", "system idle process",
              "msmpeng.exe", "securityhealthservice.exe", "conhost.exe", "audiodg.exe", "runtimebroker.exe", "taskhostw.exe",
              "searchhost.exe", "searchapp.exe", "memcompression", "wmiprvse.exe", "dllhost.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe", "spoolsv.exe", "logonui.exe"}
_NOMES = {"chrome": "Google Chrome", "msedge": "Microsoft Edge", "code": "VS Code", "discord": "Discord", "steam": "Steam",
          "steamwebhelper": "Steam", "spotify": "Spotify", "obs64": "OBS Studio", "whatsapp": "WhatsApp", "claude": "Claude",
          "msedgewebview2": "Partes do Windows (WebView)", "whatsapp.root": "WhatsApp"}


def _do_jarvis(pid: int) -> bool:
    """Ele não derruba a si mesmo por um nome parecido (python.exe)."""
    try:
        meu = psutil.Process(os.getpid())
        p = psutil.Process(pid)
        if pid == meu.pid or pid in [x.pid for x in meu.parents()]:
            return True
        linha = " ".join(p.cmdline()).lower()
    except (psutil.Error, OSError):
        return False
    return any(x in linha for x in ("jarvis_ilha.py", "nucleo.py", "servico.py"))


def _amigavel(exe: str) -> str:
    if exe.lower() in INTOCAVEIS:
        return "Windows"
    base = exe[:-4] if exe.lower().endswith(".exe") else exe
    return _NOMES.get(base.lower(), base[:1].upper() + base[1:])


def programas(n: int = 12, nome: str = "", espera: float = 0.35) -> list[dict]:
    """Junta os processos do mesmo programa. Processador é a porcentagem da máquina inteira."""
    nucleos = psutil.cpu_count() or 1
    ps = []
    for p in psutil.process_iter(["pid", "name"]):
        if p.info["pid"] in (0, 4):
            continue
        try:
            p.cpu_percent(None)
            ps.append(p)
        except psutil.Error:
            pass
    time.sleep(espera)
    por: dict[str, dict] = {}
    for p in ps:
        try:
            exe, mem, cpu = p.info["name"] or "?", p.memory_info().rss, p.cpu_percent(None) / nucleos
        except psutil.Error:
            continue
        d = por.setdefault(_amigavel(exe), {"nome": _amigavel(exe), "exe": exe, "memoria": 0, "cpu": 0.0, "pids": []})
        d["memoria"] += mem
        d["cpu"] += cpu
        d["pids"].append(p.pid)
    out = sorted(por.values(), key=lambda d: d["memoria"] + d["cpu"] * 4e7, reverse=True)
    if nome:
        from rapido import limpo
        alvo = limpo(nome)
        out = [d for d in out if alvo and (alvo in limpo(d["nome"]) or alvo in limpo(d["exe"]))]
    return [{**d, "memoria": round(d["memoria"] / 2**20), "cpu": round(d["cpu"], 1)} for d in out[:n]]


def _tam(mb: float) -> str:
    return f"{mb / 1024:.1f} GB".replace(".", ",") if mb >= 1024 else f"{round(mb)} MB"


def texto_programas(nome: str = "") -> str:
    ps = programas(8, nome)
    if not ps:
        return f"Não tem nada chamado “{nome}” aberto."
    return "; ".join(f"{p['nome']}: {_tam(p['memoria'])}" + (f", {p['cpu']:.0f}% do processador" if p["cpu"] >= 1 else "") for p in ps) + "."


def alvos(nome: str) -> dict:
    """O programa que ela quer encerrar. Na dúvida entre dois, pergunta."""
    from rapido import limpo
    achados = programas(50, nome, 0.0)
    igual = [p for p in achados if limpo(p["nome"]) == limpo(nome)]
    achados = igual or achados
    if not achados:
        raise ValueError(f"não tem nada chamado “{nome}” aberto")
    if len(achados) > 1:
        raise ValueError("achei mais de um: " + ", ".join(p["nome"] for p in achados[:5]) + ". Qual?")
    p = achados[0]
    if p["exe"].lower() in INTOCAVEIS:
        raise PermissionError(f"{p['nome']} é do Windows; fechar isso pode travar o PC")
    p["pids"] = [x for x in p["pids"] if not _do_jarvis(x)]
    if not p["pids"]:
        raise PermissionError("esse sou eu")
    return p


def encerrar(nome: str) -> str:
    p = alvos(nome)
    ps = []
    for pid in p["pids"]:
        try:
            x = psutil.Process(pid)
            if (x.name() or "") == p["exe"]:          # o número pode ter ido para outro programa nesse meio-tempo
                x.terminate()
                ps.append(x)
        except psutil.Error:
            pass
    vivos = psutil.wait_procs(ps, timeout=4)[1]
    if vivos:
        raise RuntimeError(f"{p['nome']} não quis fechar; pode ser um programa de administrador")
    return f"Encerrei {p['nome']}."


def travados() -> list[str]:
    """Janelas que o Windows marca como “Não está respondendo”."""
    u, out = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cada(h, _):
        if u.IsWindowVisible(h) and u.IsHungAppWindow(h):
            b = ctypes.create_unicode_buffer(200)
            u.InternalGetWindowText(h, b, 200)
            if b.value:
                out.append(b.value)
        return True
    u.EnumWindows(cada, 0)
    return out


def saude(espera: float = 0.3) -> dict:
    vm = psutil.virtual_memory()
    discos = []
    for d in psutil.disk_partitions():
        if "fixed" not in d.opts:
            continue
        try:
            u = psutil.disk_usage(d.mountpoint)
        except OSError:
            continue
        discos.append({"letra": d.mountpoint[:2], "cheio": round(u.percent), "livre_gb": round(u.free / 2**30, 1)})
    b = psutil.sensors_battery()
    return {"memoria": round(vm.percent), "cpu": round(psutil.cpu_percent(espera)), "discos": discos,
            "bateria": {"nivel": round(b.percent), "tomada": bool(b.power_plugged)} if b else None, "travados": travados()}


def texto_saude() -> str:
    s = saude()
    t = [f"Processador {s['cpu']}%, memória {s['memoria']}%"]
    t += [f"disco {d['letra']} com {d['livre_gb']:.0f} GB livres ({d['cheio']}% cheio)" for d in s["discos"]]
    if s["bateria"]:
        t.append(f"bateria {s['bateria']['nivel']}%" + (" na tomada" if s["bateria"]["tomada"] else ""))
    fim = ". " + ("Não está respondendo: " + "; ".join(s["travados"][:3]) + "." if s["travados"] else "Nada travado.")
    pesa = programas(3)
    return ", ".join(t) + fim + " Mais pesados: " + ", ".join(f"{p['nome']} ({_tam(p['memoria'])})" for p in pesa) + "."


def problemas(s: dict) -> list[tuple[str, str, str, int]]:
    """(id, título, detalhe, quantas conferidas seguidas precisa) do que está ruim agora."""
    out = []
    for d in s["discos"]:
        if d["livre_gb"] < 5 or (d["cheio"] >= 97 and d["livre_gb"] < 15):
            out.append(("disco" + d["letra"], f"O disco {d['letra']} está no fim", f"Restam {str(d['livre_gb']).replace('.', ',')} GB. Posso mostrar o que ocupa mais.", 1))
    if s["memoria"] >= 94:
        out.append(("memoria", "O PC está sem memória", "Fechar um programa pesado resolve. Pergunte o que está pesando.", 4))
    if s["cpu"] >= 96:
        out.append(("cpu", "O processador está no talo há um tempo", "Pergunte o que está pesando.", 10))
    b = s["bateria"]
    if b and not b["tomada"] and b["nivel"] <= 12:
        out.append(("bateria", f"Bateria do PC em {b['nivel']}%", "Ligue na tomada.", 1))
    for t in s["travados"][:2]:
        out.append(("travou" + t[:30], f"{t[:40]} parou de responder", "Se não voltar, posso encerrar.", 3))
    return out


class Vigia:
    CADA = 30.0
    DE_NOVO = 6 * 3600

    def __init__(self, avisar, ler=saude, relogio=time.time):
        self.avisar, self.ler, self.agora = avisar, ler, relogio
        self.seguidas: dict[str, int] = {}
        self.avisado: dict[str, float] = {}

    def conferir(self) -> list[str]:
        """Uma olhada. Devolve os problemas que viraram aviso agora."""
        ruins = {i: (t, d, n) for i, t, d, n in problemas(self.ler())}
        self.seguidas = {i: self.seguidas.get(i, 0) + 1 for i in ruins}
        saiu = []
        for i, (t, d, n) in ruins.items():
            if self.seguidas[i] >= n and self.agora() - self.avisado.get(i, -1e12) > self.DE_NOVO:
                self.avisado[i] = self.agora()
                self.avisar(t, d)
                saiu.append(i)
        return saiu

    def rodar(self, parar: threading.Event, vale=lambda: True) -> None:
        while not parar.wait(self.CADA):
            try:
                if vale():
                    self.conferir()
            except Exception as e:  # noqa: BLE001 — o vigia nunca pode derrubar o Jarvis
                print("[vigia]", str(e)[:120])

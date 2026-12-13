"""Meu PC: verificação em etapas (com progresso ao vivo) e limpeza segura.

Limpeza só mexe em: arquivos temporários com mais de 1 dia (os em uso são
pulados) e a Lixeira (só depois da confirmação na tela).
"""
from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes
from pathlib import Path

import psutil

ETAPAS = [
    ("memoria", "Olhando a memória"),
    ("cpu", "Vendo quem usa o processador"),
    ("inicio", "Programas que abrem com o PC"),
    ("temp", "Procurando arquivos temporários"),
    ("disco", "Medindo o disco"),
    ("lixeira", "Conferindo a lixeira"),
]


def _pastas_temp() -> list[Path]:
    vistas, saida = set(), []
    for p in (os.environ.get("TEMP"), os.environ.get("TMP"), r"C:\Windows\Temp"):
        if p and os.path.isdir(p):
            r = os.path.normcase(os.path.abspath(p))
            if r not in vistas:
                vistas.add(r)
                saida.append(Path(p))
    return saida


def _temp_velhos(cb=None):
    """Gera (caminho, tamanho) de temporários com mais de 1 dia."""
    limite = time.time() - 24 * 3600
    for raiz in _pastas_temp():
        for dirpath, _dirs, files in os.walk(raiz):
            for f in files:
                fp = os.path.join(dirpath, f)
                try:
                    st = os.stat(fp)
                except OSError:
                    continue
                if st.st_mtime < limite:
                    if cb:
                        cb(f)
                    yield fp, st.st_size


class _SHQUERYRBINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]


def _lixeira() -> dict:
    info = _SHQUERYRBINFO()
    info.cbSize = ctypes.sizeof(info)
    try:
        ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
        return {"itens": int(info.i64NumItems), "bytes": int(info.i64Size)}
    except Exception:
        return {"itens": 0, "bytes": 0}


def _inicializacao() -> list[dict]:
    import winreg
    saida = []
    chaves = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", "Só você"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", "Todos"),
    ]
    for raiz, sub, origem in chaves:
        try:
            with winreg.OpenKey(raiz, sub) as k:
                i = 0
                while True:
                    try:
                        nome, valor, _ = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    saida.append({"nome": nome, "caminho": str(valor)[:160], "origem": origem})
                    i += 1
        except OSError:
            pass
    pasta = Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup"
    if pasta.is_dir():
        for f in pasta.iterdir():
            if f.suffix.lower() in (".lnk", ".bat", ".exe", ".url"):
                saida.append({"nome": f.stem, "caminho": str(f), "origem": "Pasta Inicializar"})
    return saida


def verificar(progresso) -> dict:
    """progresso(etapa_idx, pct_total, arquivo_ou_texto). Devolve o relatório."""
    r: dict = {}
    total = len(ETAPAS)

    def p(i, frac, txt=""):
        progresso(i, round(((i + frac) / total) * 100), txt)

    # 1 memória
    p(0, 0.1, "lendo a RAM")
    vm = psutil.virtual_memory()
    procs = []
    for pr in psutil.process_iter(["name", "memory_info"]):
        try:
            procs.append((pr.info["name"] or "?", pr.info["memory_info"].rss))
        except Exception:
            pass
    agrup: dict[str, int] = {}
    for n, b in procs:
        agrup[n] = agrup.get(n, 0) + b
    top_mem = sorted(agrup.items(), key=lambda x: -x[1])[:6]
    r["memoria"] = {"pct": vm.percent, "usada": vm.used, "total": vm.total,
                    "top": [{"nome": n.removesuffix(".exe"), "bytes": b} for n, b in top_mem]}
    p(0, 1)

    # 2 processador (amostra de 1 s)
    lista = list(psutil.process_iter(["name"]))
    for pr in lista:
        try:
            pr.cpu_percent(None)
        except Exception:
            pass
    for k in range(5):
        time.sleep(0.2)
        p(1, k / 5, lista[(k * 37) % max(1, len(lista))].info.get("name") or "")
    cpu_ag: dict[str, float] = {}
    for pr in lista:
        try:
            n = pr.info["name"] or "?"
            if n.lower() in ("system idle process", "idle"):
                continue
            cpu_ag[n] = cpu_ag.get(n, 0) + pr.cpu_percent(None)
        except Exception:
            pass
    nucleos = psutil.cpu_count() or 1
    top_cpu = sorted(cpu_ag.items(), key=lambda x: -x[1])[:5]
    r["cpu"] = {"pct": psutil.cpu_percent(0.3), "nucleos": nucleos,
                "top": [{"nome": n.removesuffix(".exe"), "pct": round(v / nucleos, 1)} for n, v in top_cpu]}
    p(1, 1)

    # 3 inicialização
    p(2, 0.3, "registro do Windows")
    r["inicio"] = _inicializacao()
    p(2, 1)

    # 4 temporários (mostra os nomes passando)
    cont, tam, ultimo = 0, 0, [0.0]

    def cb(nome):
        if time.time() - ultimo[0] > 0.06:
            ultimo[0] = time.time()
            p(3, min(0.95, cont / 4000), nome)

    for _fp, b in _temp_velhos(cb):
        cont += 1
        tam += b
    r["temp"] = {"arquivos": cont, "bytes": tam}
    p(3, 1)

    # 5 disco
    discos = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts or not part.fstype:
            continue
        try:
            u = psutil.disk_usage(part.mountpoint)
        except Exception:
            continue
        discos.append({"letra": part.mountpoint.rstrip("\\"), "livre": u.free, "total": u.total, "pct": u.percent})
        p(4, 0.5, part.mountpoint)
    r["discos"] = discos
    p(4, 1)

    # 6 lixeira
    p(5, 0.5, "Lixeira")
    r["lixeira"] = _lixeira()
    p(5, 1)

    # nota de saúde simples
    nota = 100
    nota -= max(0, vm.percent - 70) * 0.8
    nota -= min(15, tam / (1024 ** 3) * 6)
    nota -= min(10, r["lixeira"]["bytes"] / (1024 ** 3) * 4)
    nota -= min(12, max(0, len(r["inicio"]) - 6) * 1.5)
    for d in discos:
        if d["pct"] > 90:
            nota -= 10
    r["nota"] = max(5, round(nota))
    return r


def limpar_temp(progresso=None) -> dict:
    apagados, liberado, pulados = 0, 0, 0
    for fp, b in list(_temp_velhos()):
        try:
            os.remove(fp)
            apagados += 1
            liberado += b
            if progresso and apagados % 25 == 0:
                progresso(os.path.basename(fp))
        except OSError:
            pulados += 1
    return {"apagados": apagados, "liberado": liberado, "pulados": pulados}


def esvaziar_lixeira() -> dict:
    antes = _lixeira()
    # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND — a confirmação já foi na tela do Jarvis
    try:
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x1 | 0x2 | 0x4)
    except Exception:
        pass
    return {"liberado": antes["bytes"], "itens": antes["itens"]}

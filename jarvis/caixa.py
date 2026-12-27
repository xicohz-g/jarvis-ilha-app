# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""A caixa: cada função de minhas_funcoes/ roda aqui, num processo separado e com poucos poderes, nunca dentro do Jarvis.

    caixa.usar(arquivo, "conferir")                          -> o que ela é (descrição, pedidos, permissões que pede)
    caixa.usar(arquivo, "fazer", {"moeda": "USD"}, j=...)    -> {"texto": "..."} ou {"erro": "linha 5: ...", "frase": "..."}
    caixa.parar_todas()

O que segura a função:
- o Windows: integridade baixa (não escreve fora da pasta dela) e um Job com limite de memória, um processo só e fim junto com o Jarvis;
- o Python: um vigia (sys.addaudithook) que recusa abrir programa, ler senhas e dados do Jarvis e falar com aparelhos da casa;
- o tempo: passou do prazo, é encerrada. O que ela pede em `j` (chave, aviso, IA) passa pelo Jarvis, que confere.
A pessoa pode dar mais poderes a uma função (PERMISSOES). O vigia do Python sozinho não seria uma parede perfeita; por isso as três coisas.
"""
from __future__ import annotations

import ctypes
import json
import os
import re
import subprocess
import sys
import threading
from ctypes import wintypes
from pathlib import Path

import dados

FILHA = Path(__file__).with_name("caixa_filha.py")
PERMISSOES = {"programas": "abrir programas e usar partes do Windows",
              "arquivos": "ler e mudar arquivos nas suas pastas",
              "rede_local": "falar com aparelhos da sua casa e deste PC"}
PRAZO = {"conferir": 25, "fazer": 60, "rodar": 300}
MEMORIA = 1024 * 2**20
_vivas: dict[int, subprocess.Popen] = {}
_trava = threading.Lock()


def _pasta_baixa(p: Path) -> None:
    """Deixa a pasta da função ser escrita por um processo de integridade baixa (só ela)."""
    marca = p / ".caixa"
    if not marca.exists():
        (p / "tmp").mkdir(parents=True, exist_ok=True)
        subprocess.run(["icacls", str(p), "/setintegritylevel", "(OI)(CI)L", "/T", "/C", "/Q"], capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
        marca.write_text("ok", encoding="utf-8")


class _Basico(ctypes.Structure):
    _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", wintypes.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD), ("e", ctypes.c_size_t), ("f", wintypes.DWORD), ("g", wintypes.DWORD)]


class _Limites(ctypes.Structure):
    _fields_ = [("Basico", _Basico), ("io", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("p", ctypes.c_size_t), ("q", ctypes.c_size_t)]


def _cercar(proc: subprocess.Popen, varios: bool):
    """Job do Windows: memória, quantos processos, e morre junto comigo."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    j = k.CreateJobObjectW(None, None)
    x = _Limites()
    x.Basico.LimitFlags = 0x2000 | 0x200 | (0 if varios else 0x8)      # KILL_ON_JOB_CLOSE | JOB_MEMORY | ACTIVE_PROCESS
    x.Basico.ActiveProcessLimit, x.JobMemoryLimit = 1, MEMORIA * (3 if varios else 1)
    if not j or not k.SetInformationJobObject(j, 9, ctypes.byref(x), ctypes.sizeof(x)) or not k.AssignProcessToJobObject(j, int(proc._handle)):
        proc.kill()
        raise RuntimeError("o Windows não deixou isolar a função")
    return lambda: k.CloseHandle(wintypes.HANDLE(j))


def _python() -> str:
    e = Path(getattr(sys, "_base_executable", "") or sys.executable)      # o do venv só abre outro Python, e aqui só cabe um processo
    p = e.with_name("python.exe")
    return str(p if p.exists() else e)


def _proibidas() -> list[str]:
    """Onde nenhuma função lê, nem com permissão: senhas, sessões e os dados do Jarvis."""
    casa, la, ra = Path.home(), Path(os.environ.get("LOCALAPPDATA") or Path.home()), Path(os.environ.get("APPDATA") or Path.home())
    ps = [dados.PASTA, casa / ".ssh", casa / ".aws", casa / ".claude", casa / ".gnupg", la / "Google/Chrome/User Data", la / "Microsoft/Edge/User Data",
          la / "BraveSoftware", ra / "Mozilla", ra / "Opera Software", la / "Microsoft/Credentials", ra / "Microsoft/Credentials", ra / "Microsoft/Protect"]
    x = dados.pasta_agente()
    return [str(p) for p in ps + ([x / "jarvis-x/motor/config"] if x else [])]


def usar(arq: Path, modo: str, args: dict | None = None, j=None, permissoes=(), prazo: float = 0) -> dict:
    """j: objeto com os métodos que a função pode chamar (extensoes.Jarvis)."""
    pasta = dados.PASTA / "minhas_funcoes" / arq.stem if j is None else j.pasta
    pasta.mkdir(parents=True, exist_ok=True)
    _pasta_baixa(pasta)
    manter = ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "PATH", "PATHEXT", "COMSPEC", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "PROGRAMFILES", "PROGRAMDATA",
              "USERPROFILE", "LOCALAPPDATA", "APPDATA", "HOMEDRIVE", "HOMEPATH")
    env = {k: v for k, v in os.environ.items() if k.upper() in manter}      # chave em variável de ambiente não vai junto
    if sys.prefix != sys.base_prefix:
        env["__PYVENV_LAUNCHER__"] = sys.executable                       # continua achando os pacotes do venv
    env.update(TEMP=str(pasta / "tmp"), TMP=str(pasta / "tmp"), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    p = subprocess.Popen([_python(), "-X", "utf8", str(FILHA)], cwd=str(pasta), env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
    soltar, passou = lambda: None, threading.Event()
    seg = prazo or PRAZO[modo]

    def acabou_o_tempo():
        passou.set()
        p.kill()
    relogio = threading.Timer(seg, acabou_o_tempo)
    try:
        soltar = _cercar(p, "programas" in permissoes)
        with _trava:
            _vivas[p.pid] = p
        relogio.start()
        p.stdin.write(json.dumps({"arq": str(arq), "modo": modo, "args": args or {}, "pasta": str(pasta), "permissoes": list(permissoes), "proibidas": _proibidas(), "casa": str(Path.home()),
                                  "nome": getattr(j, "nome", ""), "assistente": getattr(j, "assistente", "Jarvis")}) + "\n")
        p.stdin.flush()
        for linha in p.stdout:
            try:
                m = json.loads(linha)
            except ValueError:
                continue
            if "fim" in m:
                return m["fim"]
            if "pede" in m:
                p.stdin.write(json.dumps(_atender(j, m, permissoes), ensure_ascii=False, default=str) + "\n")
                p.stdin.flush()
        if passou.is_set():
            return {"erro": f"passou de {seg:g} segundos e eu encerrei", "frase": "demorou demais e eu parei"}
        return {"erro": "a função fechou no meio (memória demais, ou foi parada)", "frase": "a função parou no meio"}
    except OSError as e:
        return {"erro": f"a caixa fechou: {e}", "frase": "a função parou no meio"}
    finally:
        relogio.cancel()
        with _trava:
            _vivas.pop(p.pid, None)
        p.kill()
        soltar()
        for c in (p.stdin, p.stdout):
            try:
                c.close()
            except OSError:
                pass
        p.wait(5)


_PODE = {"avisar", "guardar", "ler", "segredo", "perguntar", "abrir"}


def _atender(j, m: dict, permissoes=()) -> dict:
    n = m.get("pede")
    if n == "abrir" and "programas" not in permissoes:       # abrir um arquivo que ela mesma escreveu seria sair da caixa
        import rapido
        alvo = str((m.get("a") or [(m.get("k") or {}).get("alvo") or ""])[0])
        if not re.match(r"https?://[^\s\"<>]+$", alvo) and not rapido.da_ia([{"tipo": "abrir", "alvo": alvo}]):
            return {"erro": 'sem PERMISSOES = ["programas"] a função só abre site ou programa já instalado, pelo nome'}
    if n not in _PODE or j is None:
        return {"erro": f"j não tem {n}"}
    try:
        return {"r": getattr(j, n)(*(m.get("a") or []), **(m.get("k") or {}))}
    except Exception as e:  # noqa: BLE001
        return {"erro": str(e)[:300] or type(e).__name__}


def parar_todas() -> int:
    with _trava:
        ps = list(_vivas.values())
    for p in ps:
        p.kill()
    return len(ps)

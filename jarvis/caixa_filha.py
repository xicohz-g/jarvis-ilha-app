# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""O lado de dentro da caixa (caixa.py abre este arquivo num processo à parte). Não importa nada do Jarvis de propósito."""
import ast
import inspect
import ipaddress
import json
import os
import sys
import traceback
import types

TIPOS = {int: "inteiro", float: "numero", str: "texto", "int": "inteiro", "float": "numero", "str": "texto"}
# usam partes do Windows ao serem carregadas: entram antes de a porta fechar
CONHECIDAS = {"httpx", "requests", "numpy", "PIL", "cv2", "psutil", "pypdf", "mss", "sounddevice", "websockets", "playwright", "bs4", "lxml", "feedparser", "zoneinfo"}
JARVIS = {8790, 8791, *range(8795, 8800)}

entrada, saida = sys.stdin, os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
sys.stdout = sys.stderr                  # print() da função não se mistura com a conversa


def diz(d):
    saida.write(json.dumps(d, ensure_ascii=False, default=str) + "\n")
    saida.flush()


def explica(e, arq):
    linha = e.lineno if isinstance(e, SyntaxError) else next((q.lineno for q in reversed(traceback.extract_tb(e.__traceback__)) if q.filename == arq), 0)
    return (f"linha {linha}: " if linha else "") + f"{type(e).__name__}: {e}"[:400]


def fim(**d):
    diz({"fim": d})
    os._exit(0)


class Jarvis:
    def __init__(self, p):
        from pathlib import Path
        self.pasta, self.nome, self.assistente = Path(p["pasta"]), p["nome"], p["assistente"]


def _pedido(nome):
    def f(self, *a, **k):
        diz({"pede": nome, "a": a, "k": k})
        r = json.loads(entrada.readline() or '{"erro": "o Jarvis fechou"}')
        if "erro" in r:
            raise RuntimeError(r["erro"])
        return r.get("r")
    return f


for _n in ("avisar", "guardar", "ler", "segredo", "perguntar", "abrir"):
    setattr(Jarvis, _n, _pedido(_n))


def baixar_integridade():
    """Depois disto o próprio Windows recusa escrever em qualquer lugar que não seja a pasta desta função."""
    import ctypes
    from ctypes import wintypes as w

    class Sid(ctypes.Structure):
        _fields_ = [("Sid", ctypes.c_void_p), ("Attributes", w.DWORD)]
    k, a = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("advapi32", use_last_error=True)
    k.GetCurrentProcess.restype = w.HANDLE
    a.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
    a.ConvertStringSidToSidW.argtypes = [w.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)]
    a.GetLengthSid.argtypes = [ctypes.c_void_p]
    a.SetTokenInformation.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    tk, sid = w.HANDLE(), ctypes.c_void_p()
    if not a.OpenProcessToken(k.GetCurrentProcess(), 0x0080 | 0x0008, ctypes.byref(tk)) or not a.ConvertStringSidToSidW("S-1-16-4096", ctypes.byref(sid)):
        raise OSError("token")
    x = Sid(sid, 0x20)
    if not a.SetTokenInformation(tk, 25, ctypes.byref(x), ctypes.sizeof(x) + a.GetLengthSid(sid)):
        raise OSError(f"integridade {ctypes.get_last_error()}")


def vigiar(p):
    norm = lambda c: os.path.normcase(os.path.abspath(os.fsdecode(c)))
    dentro = lambda c, raiz: c == raiz or c.startswith(raiz + os.sep)
    eu = norm(p["arq"])
    minha, proibidas, pode = norm(p["pasta"]), [norm(x) for x in p["proibidas"]], set(p["permissoes"])
    ESCREVE = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

    casa, livres = norm(p["casa"]), [norm(x) for x in (sys.prefix, sys.base_prefix, p["arq"])]

    def lugar(c, escreve):
        if isinstance(c, int) or c is None:
            return
        c = norm(c)
        if dentro(c, minha) or (c == eu and not escreve):
            return
        if any(dentro(c, x) for x in proibidas):
            raise PermissionError("esta pasta tem senhas ou dados do Jarvis; nenhuma função lê daqui")
        if not escreve and "arquivos" not in pode and dentro(c, casa) and c != casa and not any(dentro(c, x) for x in livres):
            raise PermissionError('a função só lê a pasta dela; para ler as suas ela precisa de PERMISSOES = ["arquivos"]')
        if escreve and "arquivos" not in pode and c not in (r"\\.\nul", "nul"):
            raise PermissionError('a função só escreve em j.pasta; para mexer nas suas pastas ela precisa de PERMISSOES = ["arquivos"]')

    def programa(o_que):
        if "programas" not in pode:
            raise PermissionError(f'{o_que} precisa de PERMISSOES = ["programas"]')

    def porta(fim_):
        if not isinstance(fim_, tuple):
            return
        try:
            ip = ipaddress.ip_address(str(fim_[0]).split("%")[0])
        except ValueError:
            return
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if (ip.is_loopback or ip.is_unspecified) and fim_[1] in JARVIS:
            raise PermissionError("função não fala com o Jarvis por fora do j")
        if not ip.is_global and "rede_local" not in pode:
            raise PermissionError('falar com aparelho da casa ou deste PC precisa de PERMISSOES = ["rede_local"]')

    def gancho(ev, a):
        if ev == "open":
            escreve = any(x in str(a[1] or "") for x in "wax+") or bool((a[2] or 0) & ESCREVE)
            lugar(a[0], escreve)
        elif ev in ("os.listdir", "os.scandir"):
            lugar(a[0] if a and a[0] else ".", False)
        elif ev in ("os.remove", "os.rmdir", "os.mkdir", "os.truncate", "os.chmod", "os.utime"):
            lugar(a[0], True)
        elif ev in ("os.rename", "os.link", "os.symlink", "shutil.move", "shutil.copyfile"):
            lugar(a[0], ev not in ("shutil.copyfile",))
            lugar(a[1], True)
        elif ev in ("subprocess.Popen", "os.system", "os.startfile", "os.startfile/2", "os.exec", "os.spawn", "_winapi.CreateProcess"):
            programa("abrir programa")
        elif ev.startswith("ctypes.") and ev in ("ctypes.dlopen", "ctypes.dlsym", "ctypes.dlsym/handle", "ctypes.cdata", "ctypes.call_function"):
            programa("usar o Windows por dentro")
        elif ev in ("winreg.SetValue", "winreg.CreateKey", "winreg.DeleteKey", "winreg.DeleteValue"):
            programa("mudar o Windows")
        elif ev == "socket.connect":
            porta(a[1])
        elif ev == "socket.bind" and "rede_local" not in pode and isinstance(a[1], tuple) and a[1][1]:
            raise PermissionError('abrir uma porta precisa de PERMISSOES = ["rede_local"]')
    sys.addaudithook(gancho)


def carregar(arq):
    m = types.ModuleType("minha_" + os.path.basename(arq)[:-3])
    m.__file__ = arq
    with open(arq, encoding="utf-8-sig") as f:
        codigo = f.read()
    exec(compile(codigo, arq, "exec"), m.__dict__)
    return m


def ficha(m):
    d = str(getattr(m, "DESCRICAO", "") or "").strip()[:600]
    if not d or not callable(getattr(m, "fazer", None)):
        raise ValueError("faltou DESCRICAO ou def fazer(j)")
    textos, params, obrig = getattr(m, "PARAMETROS", {}) or {}, {}, []
    ps = list(inspect.signature(m.fazer).parameters.values())
    if not ps or any(p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) for p in ps):
        raise ValueError("fazer tem que ser fazer(j, …), com cada pedido pelo nome")
    for p in ps[1:]:
        params[p.name] = {"tipo": TIPOS.get(p.annotation, "texto"), "descricao": str(textos.get(p.name, ""))[:200]}
        if p.default is p.empty:
            obrig.append(p.name)
    sobra = set(textos) - set(params)
    if sobra:
        raise ValueError(f"PARAMETROS fala de {', '.join(sorted(sobra))}, que não existe em fazer()")
    cada = float(getattr(m, "A_CADA_MINUTOS", 0) or 0)
    if cada and not callable(getattr(m, "rodar", None)):
        raise ValueError("A_CADA_MINUTOS precisa de def rodar(j)")
    return {"descricao": d, "parametros": params, "obrigatorios": obrig, "exemplo": str(getattr(m, "EXEMPLO", "") or "")[:160], "confirmar": bool(getattr(m, "CONFIRMAR", False)),
            "precisa": {str(k): str(v) for k, v in (getattr(m, "PRECISA", {}) or {}).items()}, "cada": cada,
            "permissoes": [str(x) for x in getattr(m, "PERMISSOES", []) or []], "teste": {str(k): v for k, v in (getattr(m, "TESTE", {}) or {}).items()}}


def main():
    p = json.loads(entrada.readline())
    arq = p["arq"]
    aqui = os.path.dirname(os.path.abspath(__file__))
    sys.path[:] = [c for c in sys.path if os.path.abspath(c or ".") not in (aqui, os.path.dirname(aqui), os.getcwd())]      # nada do Jarvis dá para importar daqui
    try:
        with open(arq, encoding="utf-8-sig") as f:
            arvore = ast.parse(f.read(), arq)
        for n in ast.walk(arvore):
            for nome in [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) else []:
                if nome.split(".")[0] in CONHECIDAS:
                    try:
                        __import__(nome)
                    except ImportError:
                        pass             # o erro certo aparece ao carregar o arquivo, com a linha
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy() if "programas" not in p["permissoes"] else None)      # o outro tipo não passa pelo vigia
        if not set(p["permissoes"]) & {"arquivos", "programas"}:
            baixar_integridade()
        vigiar(p)
        m = carregar(arq)
        f = ficha(m)
        if p["modo"] == "conferir":
            fim(**f)
        j = Jarvis(p)
        r = m.rodar(j) if p["modo"] == "rodar" else m.fazer(j, **p["args"])
        fim(texto="feito" if r is None else str(r)[:6000])
    except BaseException as e:  # noqa: BLE001 — até SystemExit
        fim(erro=explica(e, arq), frase=str(e)[:200] or type(e).__name__)


main()

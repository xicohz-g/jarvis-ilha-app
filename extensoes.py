# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""As funções que a própria pessoa (ou a IA dela) coloca no Jarvis: cada arquivo .py de minhas_funcoes/ vira uma coisa que ele sabe fazer.

O formato está em minhas_funcoes/LEIA-ME.md. Salvou o arquivo, já vale: não precisa fechar o Jarvis. Uma função com erro não
derruba nada; o erro aparece em Configurações, Criar com IA.

    python extensoes.py conferir                    carrega todas e diz o que está errado
    python extensoes.py testar dolar moeda=EUR      roda uma sem abrir o Jarvis
"""
from __future__ import annotations

import ast
import inspect
import json
import re
import sys
import threading
import time
import traceback
import types
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE), str(BASE / "jarvis")]        # as peças do Jarvis ficam na pasta jarvis/

import creditos  # noqa: E402
import onde  # noqa: E402

PASTA = onde.DADOS
CODIGO = BASE / "minhas_funcoes"
SERVICO = "JarvisIlha/minhas"            # chaves de site ficam no Gerenciador de Credenciais do Windows
PREFIXO = "minha_"
_TIPOS = {int: "inteiro", float: "numero", str: "texto", "int": "inteiro", "float": "numero", "str": "texto"}
_trava = threading.RLock()
_vistas: dict[str, tuple] = {}           # nome -> (marca do arquivo, Funcao)
AVISAR = lambda titulo, texto, falar: print(f"[aviso] {titulo}: {texto}")         # o servidor troca: ilha, celular e voz


class Jarvis:
    """O que uma função recebe em `j`. É tudo que ela precisa do Jarvis."""

    def __init__(self, funcao: str):
        import dados
        p = dados.ler()["perfil"]
        self._f = funcao
        self.nome, self.assistente = p.get("nome") or "", p.get("assistente") or "Jarvis"

    @property
    def pasta(self) -> Path:
        """Uma pasta só desta função, dentro dos dados da pessoa."""
        d = PASTA / "minhas_funcoes" / self._f
        d.mkdir(parents=True, exist_ok=True)
        return d

    def ler(self, chave: str, padrao=None):
        try:
            return json.loads((self.pasta / "guardado.json").read_text(encoding="utf-8")).get(chave, padrao)
        except (OSError, ValueError):
            return padrao

    def guardar(self, chave: str, valor) -> None:
        with _trava:
            arq = self.pasta / "guardado.json"
            try:
                d = json.loads(arq.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                d = {}
            d[chave] = valor
            tmp = arq.with_suffix(".tmp")
            tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(arq)

    def segredo(self, nome: str) -> str:
        v = _ch().get_password(SERVICO, f"{self._f}:{nome}")
        if not v:
            raise RuntimeError(f"falta {nome}: Configurações, Criar com IA")
        return v

    def avisar(self, titulo: str, texto: str = "", falar: bool = False) -> None:
        AVISAR(str(titulo)[:80], str(texto)[:300], falar)

    def perguntar(self, pedido: str, sistema: str = "Responda em português, curto e direto.") -> str:
        import visao
        return (visao.gemini(sistema, pedido, rapido=True) or "").strip()

    def abrir(self, alvo: str) -> bool:
        import sistema
        return sistema.abrir(alvo)


def _ch():
    import cofre
    return cofre._ch()


class Funcao:
    def __init__(self, arq: Path):
        self.arq, self.nome, self.erro, self.mod = arq, arq.stem, "", None
        self.descricao = self.exemplo = ""
        self.confirmar, self.cada, self.precisa, self.parametros, self.obrigatorios = False, 0.0, {}, {}, []
        try:
            self._carregar()
        except BaseException as e:  # noqa: BLE001 — até SystemExit: o arquivo é de outra pessoa e não pode me fechar
            self.erro = _explica(e, arq)

    def _carregar(self) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,40}", self.nome):
            raise ValueError("o nome do arquivo só pode ter letras minúsculas sem acento, números e _")
        m = types.ModuleType(PREFIXO + self.nome)
        m.__file__ = str(self.arq)
        exec(compile(self.arq.read_text(encoding="utf-8-sig"), str(self.arq), "exec"), m.__dict__)  # noqa: S102 — é o programa que a pessoa colocou
        self.descricao = str(getattr(m, "DESCRICAO", "") or "").strip()[:600]
        if not self.descricao or not callable(getattr(m, "fazer", None)):
            raise ValueError("faltou DESCRICAO ou def fazer(j)")
        textos = getattr(m, "PARAMETROS", {}) or {}
        ps = list(inspect.signature(m.fazer).parameters.values())
        if not ps or any(p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) for p in ps):
            raise ValueError("fazer tem que ser fazer(j, …), com cada pedido pelo nome")
        for p in ps[1:]:
            self.parametros[p.name] = {"tipo": _TIPOS.get(p.annotation, "texto"), "descricao": str(textos.get(p.name, ""))[:200]}
            if p.default is p.empty:
                self.obrigatorios.append(p.name)
        sobra = set(textos) - set(self.parametros)
        if sobra:
            raise ValueError(f"PARAMETROS fala de {', '.join(sorted(sobra))}, que não existe em fazer()")
        self.exemplo, self.confirmar = str(getattr(m, "EXEMPLO", "") or "")[:160], bool(getattr(m, "CONFIRMAR", False))
        self.precisa = {str(k): str(v) for k, v in (getattr(m, "PRECISA", {}) or {}).items()}
        self.cada = float(getattr(m, "A_CADA_MINUTOS", 0) or 0)
        if self.cada and not callable(getattr(m, "rodar", None)):
            raise ValueError("A_CADA_MINUTOS precisa de def rodar(j)")
        self.mod = m

    def argumentos(self, args: dict) -> dict:
        out = {}
        for k, v in args.items():
            if k in self.parametros and v not in (None, ""):
                t = self.parametros[k]["tipo"]
                v = str(v).strip()
                out[k] = v if t == "texto" else float(v.replace(",", ".")) if t == "numero" else int(float(v.replace(",", ".")))
        falta = [k for k in self.obrigatorios if k not in out]
        if falta:
            raise ValueError("faltou dizer: " + ", ".join(falta))
        return out

    def rodar(self, args: dict) -> str:
        try:
            r = self.mod.fazer(Jarvis(self.nome), **self.argumentos(args))
        except Exception as e:
            _anotar(self.nome, e, self.arq)
            raise RuntimeError(str(e)[:200] or type(e).__name__) from e
        _erros.pop(self.nome, None)
        return "feito" if r is None else str(r)[:6000]


_erros: dict[str, str] = {}              # o último erro de cada uma rodando, para a tela mostrar e a IA consertar


def _explica(e: BaseException, arq: Path) -> str:
    """O erro como uma IA precisa para consertar: o tipo, a frase e a linha do arquivo da pessoa."""
    linha = e.lineno if isinstance(e, SyntaxError) else next((q.lineno for q in reversed(traceback.extract_tb(e.__traceback__)) if q.filename == str(arq)), 0)
    return (f"linha {linha}: " if linha else "") + f"{type(e).__name__}: {e}"[:400]


def _anotar(nome: str, e: BaseException, arq: Path) -> None:
    _erros[nome] = _explica(e, arq)


# ───────────── quais existem ─────────────
def _desligadas() -> set[str]:
    try:
        return set(json.loads((PASTA / "minhas_funcoes.json").read_text(encoding="utf-8"))["desligadas"])
    except (OSError, ValueError, KeyError):
        return set()


def todas() -> list[Funcao]:
    """Lê a pasta e carrega só o que mudou. Arquivo que começa com _ é modelo: fica de fora."""
    with _trava:
        arqs = {a.stem: a for a in sorted(CODIGO.glob("*.py")) if not a.name.startswith("_")}
        for nome in set(_vistas) - set(arqs):
            _vistas.pop(nome)
            _erros.pop(nome, None)
        for nome, a in arqs.items():
            try:
                s = a.stat()
            except OSError:
                continue
            marca = (s.st_mtime_ns, s.st_size)
            if nome not in _vistas or _vistas[nome][0] != marca:
                _erros.pop(nome, None)
                _vistas[nome] = (marca, Funcao(a))
        return [_vistas[n][1] for n in arqs if n in _vistas]


def prontas() -> list[Funcao]:
    fora = _desligadas()
    return [f for f in todas() if f.mod and f.nome not in fora]


def para_ferramentas() -> list[dict]:
    return [{"nome": PREFIXO + f.nome, "descricao": f.descricao + (" (ele confirma na tela)" if f.confirmar else ""),
             "parametros": f.parametros, "obrigatorios": f.obrigatorios} for f in prontas()]


def pegar(nome: str) -> Funcao:
    n = nome.removeprefix(PREFIXO)
    f = next((f for f in prontas() if f.nome == n), None)
    if not f:
        raise RuntimeError(f"não tenho a função {n}")
    return f


def estado() -> dict:
    fora = _desligadas()
    return {"pasta": str(CODIGO.parent), "lista": [
        {"nome": f.nome, "descricao": f.descricao, "exemplo": f.exemplo, "ligada": f.nome not in fora, "erro": f.erro or _erros.get(f.nome, ""),
         "cada": f.cada, "precisa": [{"nome": k, "texto": v, "tem": bool(_ch().get_password(SERVICO, f"{f.nome}:{k}"))} for k, v in f.precisa.items()]}
        for f in todas()]}


def ligar(nome: str, on: bool) -> None:
    with _trava:
        d = _desligadas()
        d.discard(nome) if on else d.add(nome)
        PASTA.mkdir(parents=True, exist_ok=True)
        (PASTA / "minhas_funcoes.json").write_text(json.dumps({"desligadas": sorted(d)}), encoding="utf-8")


def guardar_segredo(nome: str, chave: str, valor: str) -> None:
    f = next((f for f in todas() if f.nome == nome), None)
    if not f or chave not in f.precisa:
        raise ValueError("essa função não pede isso")
    _ch().set_password(SERVICO, f"{nome}:{chave}", valor.strip())


# ───────────── criar com IA, de fora do Jarvis ─────────────
def pedido(ideia: str, conserto: str = "") -> str:
    """O texto pronto para colar em qualquer IA: a ideia, o formato e as regras."""
    guia = (CODIGO / "LEIA-ME.md").read_text(encoding="utf-8")
    f = next((f for f in todas() if f.nome == conserto), None) if conserto else None
    if f:
        abre = (f"A função abaixo, do meu Jarvis Ilha, está com um problema. Conserte.\n\nERRO: {f.erro or _erros.get(f.nome, '') or 'nenhum erro apareceu'}\n"
                f"O QUE EU QUERO: {ideia.strip() or 'que ela funcione'}\n\nARQUIVO {f.nome}.py:\n```python\n{f.arq.read_text(encoding='utf-8-sig')}\n```")
    else:
        abre = "Crie uma função nova para o meu Jarvis Ilha, um assistente em Python que mora no meu PC com Windows.\n\nO QUE EU QUERO: " + ideia.strip()
    return (abre + "\n\nResponda com UM arquivo Python completo, num bloco de código só. A primeira linha é `# arquivo: nome.py`. Depois do código, explique em "
            "duas frases simples como eu uso falando. Eu não programo e vou só colar a sua resposta no Jarvis, então não precisa dizer onde salvar.\n\nSiga este formato:\n\n" + guia + f"\n\nLICENÇA: {creditos.CURTO}. {creditos.REGRA}")


def colar(texto: str, nome: str = "") -> str:
    """Guarda o arquivo que a IA respondeu. Devolve o nome. Só roda porque a pessoa mandou colocar."""
    blocos = re.findall(r"```(?:python|py)?[ \t]*\r?\n(.*?)```", texto, re.S)
    codigo = next((b for b in blocos if "def fazer" in b), "" if blocos else texto).strip() + "\n"
    if "def fazer" not in codigo:
        raise ValueError("não achei o código. Copie a resposta inteira da IA e cole de novo")
    try:
        ast.parse(codigo)
    except SyntaxError as e:
        raise ValueError(f"o código veio cortado ou com erro na linha {e.lineno}. Peça para a IA mandar o arquivo inteiro de novo") from None
    m = re.search(r"^#\s*arquivo:\s*(?:.*[\\/])?([\w-]+)(?:\.\w+)?\s*$", codigo, re.M | re.I)
    import dados
    titulo = " ".join(re.findall(r"\w{3,}", ast.get_docstring(ast.parse(codigo)) or "")[:3])      # a IA esqueceu de dizer o nome
    nome = re.sub(r"\W+", "_", dados.sem_acento(nome or (m[1] if m else "") or titulo).lower()).strip("_")[:40]
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,40}", nome):
        raise ValueError("falta a primeira linha com o nome: # arquivo: nome.py")
    CODIGO.mkdir(exist_ok=True)
    arq = CODIGO / f"{nome}.py"
    if arq.exists():                     # a versão que funcionava antes não se perde
        antes = PASTA / "minhas_funcoes" / nome
        antes.mkdir(parents=True, exist_ok=True)
        (antes / f"antes-{time.strftime('%Y%m%d-%H%M%S')}.py").write_bytes(arq.read_bytes())
    arq.write_text(codigo, encoding="utf-8")
    return nome


# ───────────── as que rodam sozinhas ─────────────
def relogio(vale=lambda: True) -> None:
    ultima: dict[str, float] = {}
    while True:
        time.sleep(5)
        try:
            for f in prontas() if vale() else []:
                if f.cada and time.time() - ultima.get(f.nome, 0) >= max(1.0, f.cada) * 60:
                    ultima[f.nome] = time.time()
                    threading.Thread(target=_sozinha, args=(f,), daemon=True, name=PREFIXO + f.nome).start()
        except Exception:  # noqa: BLE001
            continue


_rodando: set[str] = set()


def _sozinha(f: Funcao) -> None:
    if f.nome in _rodando:               # a volta anterior ainda não acabou
        return
    _rodando.add(f.nome)
    try:
        f.mod.rodar(Jarvis(f.nome))
        _erros.pop(f.nome, None)
    except Exception as e:  # noqa: BLE001
        _anotar(f.nome, e, f.arq)
    finally:
        _rodando.discard(f.nome)


def _linha_de_comando(a: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if a[:1] == ["testar"] and len(a) > 1:
        f = next((f for f in todas() if f.nome == a[1].removesuffix(".py")), None)
        if not f or f.erro:
            print("ERRO:", f.erro if f else f"não existe minhas_funcoes/{a[1]}.py")
            return 1
        try:
            print(f.rodar(dict(x.split("=", 1) for x in a[2:] if "=" in x)))
            if f.cada:
                f.mod.rodar(Jarvis(f.nome))
                print(f"rodar(j) terminou. No Jarvis, roda a cada {f.cada:g} min.")
        except Exception as e:  # noqa: BLE001
            print("ERRO:", _erros.get(f.nome) or _explica(e, f.arq))
            return 1
        return 0
    fs = todas()
    for f in fs:
        print(("ERRO " if f.erro else "ok   ") + f.nome + ": " + (f.erro or f.descricao))
    print(f"{len(fs)} em {CODIGO}")
    return int(any(f.erro for f in fs))


if __name__ == "__main__":
    raise SystemExit(_linha_de_comando(sys.argv[1:]))

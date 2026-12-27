# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""As funções que a própria pessoa (ou a IA dela) coloca no Jarvis: cada arquivo .py de minhas_funcoes/ vira uma coisa que ele sabe fazer.

O formato está em minhas_funcoes/LEIA-ME.md. Salvou o arquivo, já vale: não precisa fechar o Jarvis. Uma função com erro não
derruba nada; o erro aparece em Configurações, Criar com IA.

    python extensoes.py conferir                    carrega todas e diz o que está errado
    python extensoes.py testar dolar moeda=EUR      roda uma sem abrir o Jarvis
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE), str(BASE / "jarvis")]        # as peças do Jarvis ficam na pasta jarvis/

import caixa  # noqa: E402
import creditos  # noqa: E402
import onde  # noqa: E402

PASTA = onde.DADOS
CODIGO = BASE / "minhas_funcoes"
SERVICO = "JarvisIlha/minhas"            # chaves de site ficam no Gerenciador de Credenciais do Windows
PREFIXO = "minha_"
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
    """O que se sabe de um arquivo sem rodar nada dele aqui dentro: quem lê e executa é a caixa (jarvis/caixa.py)."""

    def __init__(self, arq: Path, ficha: dict | None = None):
        self.arq, self.nome, self.erro, self.ok = arq, arq.stem, "", False
        self.descricao = self.exemplo = ""
        self.confirmar, self.cada, self.precisa, self.parametros, self.obrigatorios = False, 0.0, {}, {}, []
        self.permissoes, self.teste, self.ficha = [], {}, {}
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,40}", self.nome):
            self.erro = "ValueError: o nome do arquivo só pode ter letras minúsculas sem acento, números e _"
            return
        self.ficha = ficha or caixa.usar(arq, "conferir", permissoes=[p for p in _permitidas(self.nome) if p in caixa.PERMISSOES])
        if "erro" in self.ficha:
            self.erro = self.ficha["erro"]
            return
        for k, v in self.ficha.items():
            setattr(self, k, v)
        estranha = [p for p in self.permissoes if p not in caixa.PERMISSOES]
        if estranha:
            self.erro = f"PERMISSOES só aceita {', '.join(caixa.PERMISSOES)}; veio {estranha[0]}"
            return
        self.ok = True

    def falta_permitir(self) -> list[str]:
        return [p for p in self.permissoes if p not in _permitidas(self.nome)]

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

    def rodar(self, args: dict, modo: str = "fazer") -> str:
        falta = self.falta_permitir()
        if falta:
            raise RuntimeError("esta função pede a sua permissão para " + " e ".join(caixa.PERMISSOES[p] for p in falta) + ": Configurações, Criar com IA")
        try:
            args = self.argumentos(args) if modo == "fazer" else {}
        except ValueError as e:
            raise RuntimeError(str(e)) from None
        r = caixa.usar(self.arq, modo, args, Jarvis(self.nome), self.permissoes)
        if "erro" in r:
            _erros[self.nome] = r["erro"]
            raise RuntimeError(r.get("frase") or r["erro"])
        _erros.pop(self.nome, None)
        return r["texto"]


_erros: dict[str, str] = {}              # o último erro de cada uma rodando, para a tela mostrar e a IA consertar


# ───────────── quais existem ─────────────
def _desligadas() -> set[str]:
    return set(_config()["desligadas"])


def _guardadas() -> dict:
    """As fichas já conferidas, para não abrir uma caixa por arquivo cada vez que o Jarvis liga."""
    try:
        return json.loads((PASTA / "minhas_funcoes.fichas.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _conhecer(a: Path, nome: str) -> Funcao:
    h = hashlib.sha256(a.read_bytes()).hexdigest()
    d = _guardadas()
    if d.get(nome, {}).get("h") == h and a.parent == CODIGO:
        return Funcao(a, d[nome]["ficha"])
    f = Funcao(a)
    if f.ok:
        d[nome] = {"h": h, "ficha": f.ficha}
        PASTA.mkdir(parents=True, exist_ok=True)
        (PASTA / "minhas_funcoes.fichas.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return f


def _config() -> dict:
    try:
        d = json.loads((PASTA / "minhas_funcoes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {"desligadas": list(d.get("desligadas") or []), "permitidas": dict(d.get("permitidas") or {})}


def _permitidas(nome: str) -> list[str]:
    return _config()["permitidas"].get(nome, [])


def permitir(nome: str, sim: bool) -> None:
    """A pessoa leu o que a função quer poder fazer e disse sim (ou tirou). Vale para as permissões que ela pede agora."""
    f = next((f for f in todas() if f.nome == nome), None)
    if not f:
        raise ValueError("não achei essa função")
    with _trava:
        d = _config()
        d["permitidas"][nome] = list(f.permissoes) if sim else []
        PASTA.mkdir(parents=True, exist_ok=True)
        (PASTA / "minhas_funcoes.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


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
                _vistas[nome] = (marca, _conhecer(a, nome))
        return [_vistas[n][1] for n in arqs if n in _vistas]


def prontas() -> list[Funcao]:
    fora = _desligadas()
    return [f for f in todas() if f.ok and f.nome not in fora]


def para_ferramentas() -> list[dict]:
    return [{"nome": PREFIXO + f.nome, "descricao": f.descricao + (" (ele confirma na tela)" if f.confirmar else ""),
             "parametros": f.parametros, "obrigatorios": f.obrigatorios} for f in prontas()]


def achar(nome: str) -> str:
    """O nome como ele falou ("a do ônibus") -> o nome do arquivo."""
    import dados
    alvo = re.sub(r"\W+", "_", dados.sem_acento(nome or "").lower()).strip("_").removeprefix(PREFIXO)
    nomes = [f.nome for f in todas()]
    achados = [n for n in nomes if n == alvo] or [n for n in nomes if alvo and (alvo in n or set(alvo.split("_")) & set(n.split("_")))]
    if len(achados) != 1:
        raise ValueError(("qual delas: " + ", ".join(achados)) if achados else f"não tenho a função {nome}")
    return achados[0]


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
         "cada": f.cada, "versoes": versoes(f.nome), "permissoes": [{"nome": p, "texto": caixa.PERMISSOES[p], "ok": p in _permitidas(f.nome)} for p in f.permissoes] if f.ok else [],
         "precisa": [{"nome": k, "texto": v, "tem": bool(_ch().get_password(SERVICO, f"{f.nome}:{k}"))} for k, v in f.precisa.items()]}
        for f in todas()]}


def ligar(nome: str, on: bool) -> None:
    with _trava:
        d = _config()
        d["desligadas"] = sorted(set(d["desligadas"]) - {nome} if on else {*d["desligadas"], nome})
        PASTA.mkdir(parents=True, exist_ok=True)
        (PASTA / "minhas_funcoes.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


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


def separar(texto: str, nome: str = "") -> tuple[str, str]:
    """Da resposta de uma IA, o nome e o código."""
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
    return nome, codigo


def colar(texto: str, nome: str = "") -> str:
    """Guarda o arquivo que a IA respondeu. Devolve o nome. Só roda porque a pessoa mandou colocar."""
    nome, codigo = separar(texto, nome)
    CODIGO.mkdir(exist_ok=True)
    _por(nome, codigo.encode("utf-8"))
    return nome


# ───────────── versões ─────────────
MAX_VERSOES = 15


def _pasta_versoes(nome: str) -> Path:
    return PASTA / "versoes_funcoes" / nome          # fora da pasta da função: ela não alcança as próprias versões


def _por(nome: str, codigo: bytes) -> None:
    """Põe o arquivo no lugar guardando o que estava lá."""
    arq = CODIGO / f"{nome}.py"
    if arq.exists() and arq.read_bytes() != codigo:
        d = _pasta_versoes(nome)
        d.mkdir(parents=True, exist_ok=True)
        base, i = time.strftime("%Y%m%d-%H%M%S"), 0
        while (d / f"{base}-{i:02d}.py").exists():
            i += 1
        (d / f"{base}-{i:02d}.py").write_bytes(arq.read_bytes())
        for v in sorted(d.glob("*.py"), reverse=True)[MAX_VERSOES:]:
            v.unlink()
    arq.write_bytes(codigo)


def versoes(nome: str) -> list[dict]:
    return [{"id": v.stem, "quando": f"{v.stem[6:8]}/{v.stem[4:6]} {v.stem[9:11]}:{v.stem[11:13]}"} for v in sorted(_pasta_versoes(nome).glob("*.py"), reverse=True)]


def voltar_versao(nome: str, qual: str = "") -> str:
    vs = sorted(_pasta_versoes(nome).glob("*.py"), reverse=True)
    v = next((v for v in vs if v.stem == qual), None) if qual else (vs[0] if vs else None)
    if not v:
        raise ValueError("não tenho versão antiga dessa função")
    _por(nome, v.read_bytes())
    return f"Voltei {nome} para a versão de {v.stem[6:8]}/{v.stem[4:6]} às {v.stem[9:11]}:{v.stem[11:13]}."


# ───────────── criar sozinho, falando ─────────────
IA = None                # os testes trocam: fn(pedido) -> resposta


def _escrever(pedido_: str) -> str:
    if IA:
        return IA(pedido_)
    import visao
    return visao.gemini("Você escreve funções em Python para o Jarvis Ilha, no formato pedido, completas e testáveis.", pedido_, temperatura=0.2, limite=100)


def inventar(ideia: str, conserto: str = "", passo=lambda t: None) -> dict:
    """Escreve, confere e testa a função na caixa, num rascunho. Só entra no lugar se funcionou; até 3 tentativas."""
    ideia, texto = (ideia or "").strip(), pedido(ideia, conserto)
    if not ideia:
        raise ValueError("faltou dizer o que ela tem que fazer")
    rasc, erro = PASTA / "rascunhos", ""
    rasc.mkdir(parents=True, exist_ok=True)
    for vez in range(3):
        passo("Escrevendo a função" if not vez else "Consertando: " + erro[:60])
        resposta = _escrever(texto)
        try:
            nome, codigo = separar(resposta, conserto)
        except ValueError as e:
            erro = str(e)
            texto = pedido(ideia, conserto) + f"\n\nA sua última resposta não serviu: {erro}"
            continue
        a = rasc / f"{nome}.py"
        a.write_text(codigo, encoding="utf-8")
        passo("Testando")
        f, saiu = Funcao(a), ""
        erro = f.erro
        testavel = f.ok and not (f.confirmar or f.precisa or f.permissoes) and set(f.obrigatorios) <= set(f.teste)
        if testavel:
            r = caixa.usar(a, "fazer", f.argumentos(f.teste), Jarvis(nome), prazo=45)
            erro, saiu = r.get("erro", ""), r.get("texto", "")
        if not erro:
            _por(nome, codigo.encode("utf-8"))
            a.unlink(missing_ok=True)
            return {"nome": nome, "descricao": f.descricao, "exemplo": f.exemplo, "testada": testavel, "resultado": saiu[:300], "precisa": list(f.precisa),
                    "permissoes": [caixa.PERMISSOES[p] for p in f.permissoes if p not in _permitidas(nome)]}
        texto = pedido(ideia, conserto) + f"\n\nVocê já tentou e deu erro ao testar. Conserte.\nERRO: {erro}\nCÓDIGO:\n```python\n{codigo}\n```"
    raise RuntimeError("tentei 3 vezes e não ficou bom: " + erro[:200])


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
        f.rodar({}, "rodar")
    except Exception as e:  # noqa: BLE001
        _erros.setdefault(f.nome, str(e)[:300])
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
                f.rodar({}, "rodar")
                print(f"rodar(j) terminou. No Jarvis, roda a cada {f.cada:g} min.")
        except Exception as e:  # noqa: BLE001
            print("ERRO:", _erros.get(f.nome) or e)
            return 1
        return 0
    fs = todas()
    for f in fs:
        print(("ERRO " if f.erro else "ok   ") + f.nome + ": " + (f.erro or f.descricao))
    print(f"{len(fs)} em {CODIGO}")
    return int(any(f.erro for f in fs))


if __name__ == "__main__":
    raise SystemExit(_linha_de_comando(sys.argv[1:]))

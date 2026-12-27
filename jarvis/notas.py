# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""As notas do dono (Obsidian): acha pelo assunto, mesmo com outra palavra, sem acento ou ouvida errado.

    buscar("quanto é meu tempo de sem costas")  -> trechos das notas certas, para o cérebro responder
    abrir("Natação")                            -> a nota inteira
    resumo()                                    -> quem ele é e o que existe no cofre (vai no contexto de toda conversa)
    grafo()                                     -> notas e ligações, para a página Memória

Tudo local: lê os .md da pasta, sem banco e sem mandar o cofre para lugar nenhum. O índice se refaz sozinho quando uma nota muda.
"""
from __future__ import annotations

import difflib
import json
import math
import os
import re
import threading
import time
import unicodedata
from collections import Counter
from pathlib import Path

import dados

_trava = threading.RLock()
_ix: dict = {"pasta": None, "visto": 0.0, "notas": {}, "df": Counter(), "n": 0}
VALE = 4.0                  # segundos sem olhar a pasta de novo
MAX_NOTA = 400_000

_PARA = set("""a o as os um uma uns umas de do da dos das em no na nos nas por pelo pela para pra pro com e ou que qual quais quanto quanta
quantos quantas quando onde como quem meu minha meus minhas seu sua seus suas eu voce ele ela ser foi era sao esta estao estou tem tenho tinha
ter me te se ao aos isso isto esse essa este esta aquele aquela ja mais muito sobre la aqui ai so tambem nao sim obsidian nota notas
anotei anotado anotacao anotacoes registrado registrada registro procura procurar fala falar diz dizer lembra lembrar sabe saber cofre memoria
ate entre sem coisa coisas algo alguma algum fiz fazer feito hoje qualquer the of""".split())
_NUM = {"um": "1", "dois": "2", "duas": "2", "tres": "3", "quatro": "4", "cinco": "5", "seis": "6", "sete": "7", "oito": "8", "nove": "9", "dez": "10",
        "quinze": "15", "vinte": "20", "trinta": "30", "quarenta": "40", "cinquenta": "50", "sessenta": "60", "cem": "100", "duzentos": "200",
        "quatrocentos": "400", "oitocentos": "800", "mil": "1000"}
_OUVIU = {"sem": "100", "sen": "100", "cen": "100"}         # o microfone troca "cem costas" por "sem costas"
_PARECE = {"tempo": ("marca", "melhor", "recorde"), "marca": ("tempo", "melhor"), "recorde": ("tempo", "marca"), "mae": ("familia",), "pai": ("familia",),
           "namorada": ("relacionamento",), "aniversario": ("nasci", "nascimento", "idade"), "idade": ("anos", "nasci"), "dinheiro": ("preco", "valor", "renda"),
           "preco": ("valor", "cobro"), "valor": ("preco", "cobro"), "custa": ("preco", "valor"), "custo": ("preco", "valor"), "cobro": ("preco", "valor", "pix"), "remedio": ("saude",), "treino": ("musculacao", "natacao"), "escola": ("estudos", "colegio"),
           "faculdade": ("vestibular", "curso"), "cliente": ("site",), "tarefa": ("pendencia",), "falta": ("pendencia",), "decidi": ("decisao",)}


def limpo(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn")


def _raiz(p: str) -> str:
    """Junta plural e singular: decisoes/decisao, sites/site, academias/academia."""
    if len(p) > 4 and p.endswith("oes"):
        return p[:-3] + "ao"
    if len(p) > 4 and p.endswith("ais"):
        return p[:-2] + "l"
    if len(p) > 4 and p.endswith("res"):
        return p[:-2]
    if len(p) > 3 and p.endswith("s") and not p.endswith("ss"):
        return p[:-1]
    return p


def palavras(t: str) -> list[str]:
    return [_raiz(p) for p in re.findall(r"[a-z0-9]+", limpo(t))]


_PARA_R = {_raiz(p) for p in _PARA}


# ---------------- a pasta ----------------
def achar_pasta() -> Path | None:
    """A que ele escolheu; senão a do Jarvis X; senão a última aberta no próprio Obsidian."""
    cs = [dados.ler().get("obsidian", {}).get("pasta") or ""]
    try:
        import conexoes
        cs.append((conexoes._cfg_x().get("obsidian_vault") or "").strip())
        if conexoes.RAIZ:
            cs += [str(p) for p in conexoes.RAIZ.glob("Cofre*")]
    except Exception:  # noqa: BLE001
        pass
    try:
        v = json.loads((Path(os.environ.get("APPDATA", "")) / "obsidian" / "obsidian.json").read_text(encoding="utf-8"))["vaults"].values()
        cs += [x["path"] for x in sorted(v, key=lambda x: (not x.get("open"), -x.get("ts", 0)))]
    except Exception:  # noqa: BLE001
        pass
    return next((Path(c) for c in cs if c and Path(c).is_dir()), None)


def escolher_pasta(caminho: str) -> dict:
    p = Path(caminho.strip().strip('"'))
    if caminho.strip() and not p.is_dir():
        raise ValueError("Não achei essa pasta.")
    dados.mudar(lambda d: d.setdefault("obsidian", {}).__setitem__("pasta", str(p) if caminho.strip() else ""))
    _ix["visto"] = 0.0
    return estado()


def estado() -> dict:
    ns = _notas()
    return {"conectado": bool(_ix["pasta"]), "pasta": str(_ix["pasta"] or ""), "notas": len(ns)}


# ---------------- índice ----------------
_LIGA = re.compile(r"\[\[([^\]|#]+)[^\]]*\]\]")


def _blocos(corpo: str) -> list[tuple[str, str]]:
    """Corta por título e, se ficar grande, por parágrafo. Tabela não perde o cabeçalho."""
    out, tit, atual = [], "", []

    def fecha():
        t = "\n".join(atual).strip()
        cab = next((l for l in atual if l.lstrip().startswith("|")), "")
        while len(t) > 1100:
            k = t.rfind("\n", 300, 1000)
            k = k if k > 0 else 1000
            out.append((tit, t[:k].strip()))
            t = t[k:].strip()
            if cab and t.startswith("|"):
                t = cab + "\n" + t
        if t:
            out.append((tit, t))
    for l in corpo.splitlines():
        m = re.match(r"#{1,6}\s+(.+)", l)
        if m:
            fecha()
            tit, atual = m.group(1).strip(), []
        else:
            atual.append(l)
    fecha()
    return out or [("", "")]


def _ler_nota(f: Path, raiz: Path) -> dict:
    t = f.read_text(encoding="utf-8", errors="ignore")[:MAX_NOTA]
    frente, corpo = "", t
    m = re.match(r"\ufeff?---\s*\n(.*?)\n---\s*\n?", t, re.S)
    if m:
        frente, corpo = m.group(1), t[m.end():]
    rel = f.relative_to(raiz)
    pasta = "/".join(rel.parts[:-1])
    bl = []
    for tit, tx in _blocos(corpo):
        c = Counter(palavras("\n".join(l for l in tx.splitlines() if "_completar_" not in l)))   # campo vazio de modelo não é resposta
        c.update({k: v * 2 for k, v in Counter(palavras(tit)).items()})
        bl.append({"tit": tit, "texto": tx, "c": c, "tam": sum(c.values())})
    return {"nome": f.stem, "pasta": pasta, "rel": rel.as_posix(), "t": f.stat().st_mtime, "blocos": bl, "texto": corpo.strip(),
            "titulo": set(palavras(f.stem)), "onde": set(palavras(pasta + " " + " ".join(re.findall(r"tags:\s*(.+)", frente)))),
            "privada": bool(re.search(r"^tags:.*\bsens[ií]vel|^privad[ao]:\s*(?:true|sim)|^#\s.*🔒|^>?\s*\**nota sens[ií]vel", (frente + "\n" + corpo)[:600], re.I | re.M)),
            "liga": {x.strip().split("/")[-1] for x in _LIGA.findall(corpo)}}


def _notas() -> dict:
    with _trava:
        if time.time() - _ix["visto"] < VALE:
            return _ix["notas"]
        raiz = achar_pasta()
        velhas = _ix["notas"] if raiz == _ix["pasta"] else {}
        novas, mudou = {}, raiz != _ix["pasta"]
        for f in raiz.rglob("*.md") if raiz else []:
            if any(p.startswith(".") for p in f.relative_to(raiz).parts):
                continue
            try:
                st = f.stat()
                ch, marca = str(f), (st.st_mtime_ns, st.st_size)
                n = velhas.get(ch)
                if not n or n["marca"] != marca:
                    n = {**_ler_nota(f, raiz), "marca": marca}
                    mudou = True
                novas[ch] = n
            except OSError:
                continue
        if mudou or len(novas) != len(velhas):
            df: Counter = Counter()
            k = 0
            for n in novas.values():
                for b in n["blocos"]:
                    df.update(set(b["c"]) | n["titulo"] | n["onde"])
                    k += 1
            _ix.update(df=df, n=k, medio=sum(b["tam"] for n in novas.values() for b in n["blocos"]) / max(1, k))
        _ix.update(pasta=raiz, notas=novas, visto=time.time())
        return novas


# ---------------- procurar ----------------
def _termos(pergunta: str, df=None) -> dict[str, float]:
    """Palavra → peso. Cada palavra leva junto o número por extenso, o que o microfone costuma trocar e os parecidos."""
    ps = re.findall(r"[a-z0-9]+", limpo(pergunta))
    df, out = _ix["df"] if df is None else df, {}

    def poe(p, w):
        out[p] = max(out.get(p, 0), w)
    for i, p in enumerate(ps):
        r = _raiz(p)
        if p in _OUVIU and i + 1 < len(ps):
            poe(_OUVIU[p], .9)
        if p in _NUM and p not in ("um",):
            poe(_NUM[p], 1)
        if p in _PARA or r in _PARA_R:
            continue
        if r in df:
            poe(r, .3 if r == "jarvi" else 1)     # quase sempre é só o nome dele sendo chamado
        elif len(r) > 3:              # ouvida ou escrita errado: a mais parecida que existe no cofre
            for q in difflib.get_close_matches(r, [w for w in df if abs(len(w) - len(r)) < 3 and w[0] == r[0]], 2, .78):
                poe(q, .7)
        for q in _PARECE.get(r, ()):
            if _raiz(q) in df:
                poe(_raiz(q), .35)
    return out


def _linha_certa(texto: str, ts: dict[str, float]) -> str:
    """A linha que responde, para mostrar na lista: na tabela de tempos, a da prova que ele perguntou."""
    ls = [l for l in texto.splitlines() if l.strip() and not re.fullmatch(r"[\s|:-]+", l)]
    if not ls:
        return ""
    k = max(range(len(ls)), key=lambda i: (sum(ts.get(p, 0) for p in set(palavras(ls[i]))), -i))
    return " ".join(ls[k:k + 3])[:260]


def procurar(pergunta: str, maximo: int = 7, para_ia: bool = False) -> list[dict]:
    """Os melhores trechos, no máximo 3 por nota, do mais provável para o menos.
    Nota marcada como sensível (🔒) só vai para a IA se ele perguntar dela pelo nome; na tela, que é só do PC dele, aparece."""
    notas = _notas()
    ts = _termos(pergunta)
    if not ts:
        return []
    N = _ix["n"]
    idf = {t: math.log(1 + (N - _ix["df"][t] + .5) / (_ix["df"][t] + .5)) for t in ts if _ix["df"][t]}
    tudo = sum(idf[t] * ts[t] for t in idf) or 1
    achados = []
    for ch, n in notas.items():
        if para_ia and n["privada"] and not n["titulo"] & set(palavras(pergunta)):
            continue
        base = .35 if limpo(n["pasta"]).startswith("modelo") else .8 if limpo(n["pasta"]).startswith("diario") else 1.0
        for b in n["blocos"]:
            s = tem = 0.0
            for t, i in idf.items():
                f = b["c"].get(t, 0) + (3 if t in n["titulo"] else 0) + (1 if t in n["onde"] else 0)
                if f:
                    s += i * ts[t] * f * 2.2 / (f + 1.2 * (.4 + .6 * b["tam"] / _ix["medio"]))
                    tem += i * ts[t]
            if s and b["texto"]:
                achados.append((s * base * (.3 + .7 * tem / tudo), ch, b))
    achados.sort(key=lambda x: -x[0])
    out, por = [], Counter()
    for s, ch, b in achados:
        if out and s < achados[0][0] * .22:
            break
        if por[ch] < 3:
            por[ch] += 1
            n = notas[ch]
            out.append({"nome": n["nome"], "pasta": n["pasta"], "rel": n["rel"], "titulo": b["tit"], "texto": b["texto"], "linha": _linha_certa(b["texto"], ts), "t": n["t"], "pontos": round(s, 2)})
            if len(out) >= maximo:
                break
    return out


def _nota_de(nome: str) -> dict | None:
    alvo = limpo(nome).strip(" []").removesuffix(".md")
    ns = list(_notas().values())
    return next((n for n in ns if limpo(n["rel"]).removesuffix(".md") == alvo or limpo(n["nome"]) == alvo), None)


def abrir(nome: str, maximo: int = 7000) -> str:
    n = _nota_de(nome)
    if not n:
        return ""
    return f"[{n['nome']}] (mudou em {time.strftime('%d/%m/%Y', time.localtime(n['t']))})\n{n['texto'][:maximo]}" + ("\n(continua)" if len(n["texto"]) > maximo else "")


def buscar(pergunta: str) -> str:
    """O texto que vai para o cérebro."""
    ns = _notas()
    if not _ix["pasta"]:
        return "O Obsidian não está ligado a mim: falta escolher a pasta das notas (página Memória)."
    inteira = _nota_de(pergunta)
    if inteira:
        return abrir(pergunta) + ("\n[Notas ligadas] " + ", ".join(sorted(inteira["liga"])[:12]) if inteira["liga"] else "")
    ach = procurar(pergunta, para_ia=True)
    if not ach:
        return (f"Procurei “{pergunta}” em {len(ns)} notas e não achei. Tente outra vez com outras palavras do assunto, ou com o nome de uma nota. "
                "Só depois diga que não está anotado.")
    ls, tam = [], 0
    for a in ach:
        tx = a["texto"] if len(a["texto"]) < 1150 else a["texto"][:1150] + "…"
        tam += len(tx)
        if ls and tam > 5200:
            break
        ls.append(f"[{a['nome']}{' › ' + a['titulo'] if a['titulo'] and a['titulo'] != a['nome'] else ''}] (mudou em {time.strftime('%d/%m/%Y', time.localtime(a['t']))})\n{tx}")
    outras = [n for n in dict.fromkeys(a["nome"] for a in procurar(pergunta, 16, True)) if not any(l.startswith("[" + n) for l in ls)]
    return _falado("Trechos das notas dele. Copie números exatamente. Responda só com o que está aqui; se duas notas discordam, fique com a mais nova ou diga os dois valores.\n\n"
            + "\n\n".join(ls) + ("\n\nOutras notas que falam disso (peça pelo nome): " + ", ".join(outras[:6]) if outras else ""))


def _falado(t: str) -> str:
    """1:21.37 vai também por extenso: a voz lia "1 minuto e 18 centésimos"."""
    return re.sub(r"(?<![\d:])(\d{1,2}):([0-5]\d)[.,](\d{2})(?!\d)", lambda m: f"{m[0]} (= {int(m[1])} minuto{'s' * (m[1] != '1')}, {int(m[2])} segundo{'s' * (int(m[2]) != 1)} e {int(m[3])} centésimos)", t)


# ---------------- o que ele já sabe antes de perguntar ----------------
_QUEM = ("contexto para ia", "sobre mim", "quem sou eu", "perfil")


def resumo(maximo: int = 5200) -> str:
    """Quem ele é (a nota de contexto, se existir) e a lista do que há no cofre, para o cérebro saber o que procurar."""
    ns = _notas()
    if not ns:
        return "o Obsidian não está ligado"
    eu = next((n for q in _QUEM for n in ns.values() if limpo(n["nome"]) == q and not n["privada"]), None)
    pastas: dict[str, list] = {}
    for n in ns.values():
        p = n["pasta"].split("/")[0] or "Geral"
        if limpo(p) not in ("diario", "modelos", "templates"):
            pastas.setdefault(p, []).append(n)
    ls = [f"{len(ns)} notas."]
    if eu:
        ls.append(f"Quem ele é, da nota “{eu['nome']}”: " + " ".join(re.sub(r"[#*>`\[\]]", "", eu["texto"]).split())[:2600])
    ls.append("Notas que existem: " + "; ".join(p + ": " + ", ".join(n["nome"][:44] for n in sorted(l, key=lambda n: -n["t"])[:22]) for p, l in sorted(pastas.items())))
    return " ".join(ls)[:maximo]


def grafo() -> dict:
    """Bolinhas e linhas, como no Obsidian. A ligação para uma nota que não existe não entra."""
    ns = sorted(_notas().values(), key=lambda n: n["rel"])
    por = {limpo(n["nome"]): i for i, n in enumerate(ns)}
    ls = {tuple(sorted((i, por[limpo(x)]))) for i, n in enumerate(ns) for x in n["liga"] if limpo(x) in por and por[limpo(x)] != i}
    return {**estado(), "nos": [{"id": n["rel"], "nome": n["nome"], "pasta": n["pasta"].split("/")[0] or "Geral"} for n in ns], "ligas": sorted(ls)}


def ver(ident: str) -> dict:
    """Uma nota para mostrar na tela."""
    n = _nota_de(ident)
    if not n:
        raise ValueError("Não achei essa nota.")
    return {"nome": n["nome"], "pasta": n["pasta"], "texto": n["texto"][:40_000], "t": n["t"], "caminho": str(_ix["pasta"] / n["rel"])}

"""Qualquer IA: uma ficha por IA (fichas_ia/*.md + dados/fichas_ia/) e um jeito genérico de conversar pelo navegador.

    ias_web.perguntar("chatgpt", "resuma isso…")  -> resposta
    ias_web.aprender("Kimi", "https://www.kimi.com/", "textos longos")   -> cria a ficha

Jeito genérico: acha a caixa de texto, cola o pedido, envia, espera o texto parar de mudar e lê o que apareceu de novo.
"""
from __future__ import annotations

import re
import time
import unicodedata
from pathlib import Path

import navegador

BASE = Path(__file__).resolve().parent
PASTA = BASE / "dados"
CAIXAS = ("textarea:visible", "[contenteditable=true]:visible", "[role=textbox]:visible", "input[type=text]:visible")
ESPERA_MAX = 240


class PrecisaEntrar(RuntimeError):
    """O site pede login: o dono precisa entrar uma vez."""


def _id(nome: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", nome.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def _ler(arq: Path) -> dict:
    d = {"id": arq.stem, "nome": arq.stem, "tipo": "web", "endereco": "", "bom_para": "", "caixa": ""}
    for l in arq.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"\s*([\wç ]+?)\s*:\s*(.+)", l)
        if m:
            d[_id(m.group(1))] = m.group(2).strip()
    return d


def fichas() -> list[dict]:
    d = {}
    for pasta in (BASE / "fichas_ia", PASTA / "fichas_ia"):       # a do dono vale mais
        for a in sorted(pasta.glob("*.md")) if pasta.is_dir() else []:
            d[a.stem] = _ler(a)
    return list(d.values())


def achar(nome: str) -> dict | None:
    alvo = _id(nome or "")
    fs = fichas()
    return next((f for f in fs if alvo in (f["id"], _id(f["nome"]))), None) or \
        next((f for f in fs if alvo and (alvo in _id(f["nome"]) or f["id"] in alvo)), None)


def aprender(nome: str, endereco: str = "", bom_para: str = "") -> dict:
    ident = _id(nome)
    if not ident:
        raise ValueError("faltou o nome da IA")
    um = lambda t: re.sub(r"[\r\n]+", " ", t or "").strip()  # noqa: E731 — uma linha por campo
    tipo = "web" if endereco else "app"
    if endereco:
        endereco = navegador.endereco_ok(um(endereco))
    d = PASTA / "fichas_ia"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{ident}.md").write_text(f"nome: {um(nome)}\ntipo: {tipo}\nendereco: {endereco}\nbom para: {um(bom_para)}\n",
                                   encoding="utf-8")
    return _ler(d / f"{ident}.md")


def texto() -> str:
    return "; ".join(f"{f['id']} ({f['bom_para']})" for f in fichas() if f["tipo"] != "cli")


def _texto_novo(antes: str, depois: str, pedido: str) -> str:
    """Linhas que apareceram depois de enviar, sem o próprio pedido."""
    velhas: dict[str, int] = {}
    for l in antes.splitlines():
        velhas[l.strip()] = velhas.get(l.strip(), 0) + 1
    ped = {l.strip() for l in pedido.splitlines() if l.strip()}
    out = []
    for l in depois.splitlines():
        s = l.strip()
        if velhas.get(s, 0) > 0:
            velhas[s] -= 1
            continue
        if s in ped:
            continue
        out.append(l.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def _caixa(p, ficha: dict):
    for s in ([ficha["caixa"]] if ficha.get("caixa") else []) + list(CAIXAS):
        try:
            loc = p.locator(s)
            for i in range(min(loc.count(), 8) - 1, -1, -1):
                e = loc.nth(i)
                cx = e.bounding_box()
                if cx and cx["width"] > 160 and e.is_editable():
                    return e
        except Exception:
            continue
    return None


_JS_TEXTO = "() => (document.querySelector('main') || document.body).innerText"


def perguntar(ia: str, pedido: str, nav: navegador.Navegador | None = None, passo=None, parar=None,
              quieto: float = 4.0, espera: float = ESPERA_MAX) -> str:
    f = achar(ia)
    if not f or f["tipo"] != "web":
        raise ValueError(f"não tenho ficha de site para {ia}")
    nav = nav or navegador.nav
    avisar = passo or (lambda t, p: None)
    parar = parar or (lambda: False)
    with nav.uso:
        avisar(f"Abrindo {f['nome']}", 8)
        nav.fazer(lambda n: n.ir(f["endereco"]), 70)

        def mandar(n):
            p = n.pagina()
            cx = None
            for _ in range(30):
                cx = _caixa(p, f)
                if cx:
                    break
                p.wait_for_timeout(500)
            if not cx:
                return None
            p.wait_for_timeout(800)
            antes = p.evaluate(_JS_TEXTO)
            cx.click()
            p.keyboard.insert_text(pedido)
            p.wait_for_timeout(500)
            p.keyboard.press("Enter")
            p.wait_for_timeout(1500)
            try:      # tem site em que Enter só pula linha: aí aperta o botão de enviar
                ainda = (cx.input_value() if cx.evaluate("e => 'value' in e") else cx.inner_text()).strip()
            except Exception:
                ainda = ""
            if ainda and pedido.strip()[:40] in ainda:
                b = p.locator("button[type=submit]:visible, button[aria-label*='nviar' i]:visible, button[aria-label*='send' i]:visible, "
                              "button[data-testid*='send' i]:visible")
                if b.count():
                    b.last.click()
            return antes
        antes = nav.fazer(mandar, 60)
        if antes is None:
            raise PrecisaEntrar(f"{f['nome']} não mostrou a caixa de texto. Talvez precise entrar na conta.")
        avisar(f"Esperando {f['nome']} responder", 35)
        fim, ultimo, mudou = time.time() + espera, "", time.time()
        while time.time() < fim:
            if parar():
                raise InterruptedError("parado")
            time.sleep(0.8)
            novo = _texto_novo(antes, nav.fazer(lambda n: n.pagina().evaluate(_JS_TEXTO), 30), pedido)
            if novo != ultimo:
                ultimo, mudou = novo, time.time()
            elif ultimo and time.time() - mudou > quieto and len(ultimo) > 1:
                break
        if not ultimo:
            raise PrecisaEntrar(f"{f['nome']} não respondeu. Talvez precise entrar na conta ou tenha uma verificação na tela.")
        return ultimo

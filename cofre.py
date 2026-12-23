# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Cofre de senhas do Jarvis. A IA nunca vê a senha.

A senha fica no Gerenciador de Credenciais do Windows. Em dados/cofre.json ficam só site, usuário, nível, categoria e
histórico de uso. A senha só sai por `preencher()`, que a entrega direto a uma função que digita no campo; o que volta
para a IA é "preenchido".

Níveis: perguntar (padrão) · uma_vez (a próxima tarefa usa sem perguntar, depois volta a perguntar) · regra.
Categoria pagamento: sempre perguntar, em todo uso. Nunca vira regra.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

import onde
import registro

PASTA = onde.DADOS
SERVICO = "JarvisIlha/cofre"
NIVEIS = ("perguntar", "uma_vez", "regra")
CATEGORIAS = ("comum", "pagamento")
VALE_TAREFA = 30 * 60          # um sim vale para aquela tarefa por 30 min
VALE_PAGAMENTO = 3 * 60        # pagamento: só para aquele preenchimento (usuário + senha), uma vez
_trava = threading.RLock()
_liberados: dict[tuple[str, str], float] = {}     # (tarefa, id do login) -> até quando

# pelo nome do site já dá para saber que é dinheiro: aí a categoria é pagamento e ele não consegue baixar
_DINHEIRO = re.compile(r"(banco|bank|nubank|itau|bradesco|santander|caixa\.gov|bb\.com|sicoob|sicredi|picpay|mercadopago|"
                       r"mercadolivre|paypal|pagseguro|pagbank|stripe|wise|c6bank|btg|xpi|rico\.com|binance|coinbase|"
                       r"sigilopay|asaas|cartao|credicard|amazon|shopee|aliexpress|kiwify|hotmart|infinitepay|stone|inter\.co)",
                       re.I)


class Falso(dict):
    """Guarda em memória, para testes: mesmo jeito do keyring."""
    def set_password(self, s, u, p):
        self[(s, u)] = p

    def get_password(self, s, u):
        return self.get((s, u))

    def delete_password(self, s, u):
        self.pop((s, u), None)


CHAVEIRO = None    # testes trocam por Falso()


def _ch():
    if CHAVEIRO is not None:
        return CHAVEIRO
    import keyring
    from keyring.backends import Windows
    if not isinstance(keyring.get_keyring(), Windows.WinVaultKeyring):
        keyring.set_keyring(Windows.WinVaultKeyring())
    return keyring


def _arq() -> Path:
    return PASTA / "cofre.json"


def _ler() -> dict:
    try:
        return json.loads(_arq().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"logins": [], "usos": []}


def _gravar(d: dict) -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    tmp = _arq().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, _arq())


def dominio(site: str) -> str:
    s = (site or "").strip().lower()
    if "://" not in s:
        s = "https://" + s
    h = (urlparse(s).hostname or "").removeprefix("www.")
    return h


def mesmo_site(guardado: str, atual: str) -> bool:
    """accounts.google.com serve para google.com; google.com.golpe.com não serve."""
    g, a = dominio(guardado), dominio(atual)
    return bool(g and a and "." in g) and (a == g or a.endswith("." + g))


def e_dinheiro(site: str, nome: str = "") -> bool:
    return bool(_DINHEIRO.search(dominio(site) or site or "") or _DINHEIRO.search(nome or ""))


def _publico(l: dict) -> dict:
    return {k: l.get(k) for k in ("id", "nome", "site", "usuario", "nivel", "categoria", "criado", "usado")}


# ---------------- cadastro (só pela tela do PC) ----------------
def guardar(site: str, usuario: str, senha: str, nome: str = "", categoria: str = "comum", nivel: str = "perguntar") -> dict:
    site, usuario = (site or "").strip(), (usuario or "").strip()
    if "." not in dominio(site):
        raise ValueError("escreva o site certinho, por exemplo google.com")
    if not usuario or not senha:
        raise ValueError("faltou o usuário ou a senha")
    if e_dinheiro(site, nome):
        categoria = "pagamento"
    if categoria not in CATEGORIAS or nivel not in NIVEIS:
        raise ValueError("categoria ou nível inválido")
    if categoria == "pagamento":
        nivel = "perguntar"
    with _trava:
        d = _ler()
        l = next((x for x in d["logins"] if dominio(x["site"]) == dominio(site) and x["usuario"] == usuario), None)
        if not l:
            l = {"id": uuid.uuid4().hex[:10], "criado": time.time(), "usado": 0}
            d["logins"].append(l)
        l.update(site=dominio(site), usuario=usuario, nome=(nome or dominio(site)).strip()[:60], categoria=categoria, nivel=nivel)
        _ch().set_password(SERVICO, l["id"], senha)
        _gravar(d)
    registro.anotar("cofre_guardou", f"{l['nome']} ({l['usuario']})")
    return _publico(l)


def listar() -> list[dict]:
    with _trava:
        return [_publico(l) for l in _ler()["logins"]]


def usos(n: int = 60) -> list[dict]:
    with _trava:
        return list(reversed(_ler()["usos"][-n:]))


def _um(lid: str) -> dict:
    l = next((x for x in _ler()["logins"] if x["id"] == lid), None)
    if not l:
        raise ValueError("não achei esse login")
    return l


def mudar_nivel(lid: str, nivel: str) -> dict:
    if nivel not in NIVEIS:
        raise ValueError("nível inválido")
    with _trava:
        d = _ler()
        l = next((x for x in d["logins"] if x["id"] == lid), None)
        if not l:
            raise ValueError("não achei esse login")
        if l["categoria"] == "pagamento" and nivel != "perguntar":
            raise PermissionError("Pagamento nunca vira regra: eu sempre pergunto na hora.")
        l["nivel"] = nivel
        _gravar(d)
        if nivel == "perguntar":
            for k in [k for k in _liberados if k[1] == lid]:
                _liberados.pop(k)
    registro.anotar("cofre_nivel", f"{l['nome']}: {nivel}")
    return _publico(l)


def revogar(lid: str = "") -> int:
    """Volta tudo (ou um login) para "perguntar" e derruba o que estava liberado agora."""
    with _trava:
        d, n = _ler(), 0
        for l in d["logins"]:
            if lid and l["id"] != lid:
                continue
            n += l["nivel"] != "perguntar"
            l["nivel"] = "perguntar"
        _gravar(d)
        for k in [k for k in _liberados if not lid or k[1] == lid]:
            _liberados.pop(k)
    registro.anotar("cofre_revogou", lid or "tudo")
    return n


def apagar(lid: str) -> None:
    with _trava:
        d = _ler()
        d["logins"] = [l for l in d["logins"] if l["id"] != lid]
        _gravar(d)
        try:
            _ch().delete_password(SERVICO, lid)
        except Exception:
            pass
    registro.anotar("cofre_apagou", lid)


# ---------------- uso ----------------
def achar(site: str) -> list[dict]:
    """Logins que servem para o endereço em que a tela está agora."""
    return [l for l in listar() if mesmo_site(l["site"], site)]


def liberado(lid: str, tarefa: str) -> bool:
    """Pode usar agora sem perguntar?"""
    with _trava:
        l = _um(lid)
        if _liberados.get((tarefa, lid), 0) > time.time():
            return True
        if l["categoria"] == "pagamento":
            return False
        if l["nivel"] == "regra":
            return True
        if l["nivel"] == "uma_vez" and tarefa:
            d = _ler()
            next(x for x in d["logins"] if x["id"] == lid)["nivel"] = "perguntar"   # gastou
            _gravar(d)
            _liberados[(tarefa, lid)] = time.time() + VALE_TAREFA
            return True
    return False


def liberar(lid: str, tarefa: str, sempre: bool = False) -> None:
    """O dono disse sim. `sempre` vira regra (menos em pagamento)."""
    l = _um(lid)
    pag = l["categoria"] == "pagamento"
    with _trava:
        _liberados[(tarefa, lid)] = time.time() + (VALE_PAGAMENTO if pag else VALE_TAREFA)
    if sempre and not pag:
        mudar_nivel(lid, "regra")


def preencher(lid: str, tarefa: str, campo: str, digitar, para: str = "") -> str:
    """Tira do cofre e entrega para `digitar(texto)`. Devolve só "preenchido"."""
    with _trava:
        l = _um(lid)
        if not liberado(lid, tarefa):
            raise PermissionError("esse login precisa do sim do dono")
        if campo == "usuario":
            digitar(l["usuario"])
            return "preenchido"
        senha = _ch().get_password(SERVICO, lid)
    if not senha:
        raise ValueError("a senha não está mais no Windows; guarde de novo no Cofre")
    try:
        digitar(senha)
    except Exception as e:   # o erro pode carregar o texto digitado: nunca repassa
        raise RuntimeError("não consegui preencher a senha (" + type(e).__name__ + ")") from None
    finally:
        del senha
    with _trava:
        d = _ler()
        for x in d["logins"]:
            if x["id"] == lid:
                x["usado"] = time.time()
        d["usos"] = (d["usos"] + [{"ts": time.time(), "login": lid, "nome": l["nome"], "usuario": l["usuario"],
                                   "tarefa": tarefa, "para": para[:160]}])[-500:]
        _gravar(d)
        if l["categoria"] == "pagamento":
            _liberados.pop((tarefa, lid), None)    # uma vez só
    registro.anotar("cofre_usou", f"{l['nome']} ({l['usuario']})", tarefa=tarefa)
    return "preenchido"

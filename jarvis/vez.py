# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""A vez de falar: uma conversa por vez, e a mais nova sempre ganha.

Antes havia uma trava: se a IA não respondesse, ninguém mais conseguia falar. Agora quem chama abre uma vez nova,
a de antes é cortada na hora e tudo o que ela ainda tentar mostrar ou falar é ignorado.

    with vez.abrir("pc") as v:  ...   v.parar (Event) avisa quem está no meio · v.viva diz se ainda vale
    vez.com_prazo(v, 8, fn, tarde)    roda fn; passou do prazo ou ele falou por cima, a conversa segue sem ela
"""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar

_minha: ContextVar["Vez | None"] = ContextVar("vez", default=None)
_trava = threading.Lock()
_atual: list["Vez | None"] = [None]
AO_TROCAR = None                 # AO_TROCAR(vez cortada): cala o som e guarda o que já foi dito


class Demorou(Exception):
    """O prazo acabou; o serviço continua por trás."""


class Vez:
    def __init__(self, origem: str, parar: threading.Event | None = None):
        self.origem, self.parar = origem, parar or threading.Event()
        self.eu: list[str] = []          # legenda ao vivo: o que ele disse e o que eu já respondi
        self.ele: list[str] = []
        self.escrito = ""                # quando o pedido veio digitado
        self.desde = 0.0                 # quando ele acabou de falar e a resposta passou a ser devida
        self.respondeu = False
        self._guardada = False

    @property
    def viva(self) -> bool:
        return _atual[0] is self and not self.parar.is_set()

    def legenda(self, quem: str, trecho: str) -> None:
        (self.eu if quem == "eu" else self.ele).append(trecho)

    def pensando(self) -> None:
        self.desde = self.desde or time.time()

    def guardar(self) -> bool:
        """True só na primeira vez: a conversa não entra duas vezes no histórico."""
        with _trava:
            antes, self._guardada = self._guardada, True
            return not antes


def atual() -> "Vez | None":
    return _atual[0]


def minha() -> "Vez | None":
    return _minha.get()


def cortada() -> bool:
    """Este código é de uma vez que já passou?"""
    v = _minha.get()
    return v is not None and v is not _atual[0]


def cortar() -> "Vez | None":
    """Encerra a vez de agora, se houver."""
    with _trava:
        v, _atual[0] = _atual[0], None
    if v:
        v.parar.set()
        if AO_TROCAR:
            AO_TROCAR(v)
    return v


@contextmanager
def abrir(origem: str, parar: threading.Event | None = None):
    nova = Vez(origem, parar)
    with _trava:
        velha, _atual[0] = _atual[0], nova
    if velha:
        velha.parar.set()
    if AO_TROCAR:
        AO_TROCAR(velha)
    ficha = _minha.set(nova)
    try:
        yield nova
    finally:
        _minha.reset(ficha)
        soltar(nova)


def soltar(v: Vez) -> bool:
    with _trava:
        era = _atual[0] is v
        if era:
            _atual[0] = None
        return era


def vigiar(v: Vez, seg: float, desistir) -> None:
    """Rede de segurança: se passar `seg` sem resposta nenhuma, corta e chama desistir()."""
    def olhar():
        while _atual[0] is v and not v.respondeu:
            if v.desde and time.time() - v.desde > seg:
                if soltar(v):
                    v.parar.set()
                    desistir()
                return
            time.sleep(0.1)
    threading.Thread(target=olhar, daemon=True, name="vigia-da-vez").start()


def com_prazo(v: Vez | None, seg: float, fn, tarde=None):
    """fn() numa thread. Levanta Demorou se passar do prazo ou se ele falou por cima.
    Quando fn acaba depois disso, chama tarde(motivo, resultado, erro) com motivo "demorou" ou "cortada"."""
    if v is not None and not v.viva:
        raise Demorou("cortada")             # pedido de uma conversa que já passou: nem começa
    caixa: dict = {}
    fim, trava = threading.Event(), threading.Lock()

    def rodar():
        _minha.set(v)
        try:
            caixa["r"] = fn()
        except Exception as e:  # noqa: BLE001
            caixa["e"] = e
        with trava:
            fim.set()
            motivo = caixa.get("largou")
        if motivo and tarde:
            _minha.set(None)
            tarde(motivo, caixa.get("r"), caixa.get("e"))
    threading.Thread(target=rodar, daemon=True, name="ferramenta").start()
    ate = time.monotonic() + seg
    while not fim.wait(0.04):
        cortou = v is not None and (v.parar.is_set() or _atual[0] is not v)
        if cortou or time.monotonic() > ate:
            with trava:
                if fim.is_set():
                    break
                caixa["largou"] = "cortada" if cortou else "demorou"
            raise Demorou(caixa["largou"])
    if "e" in caixa:
        raise caixa["e"]
    return caixa["r"]

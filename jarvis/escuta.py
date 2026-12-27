# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Sempre ouvindo: o microfone fica aberto e eu só respondo quando a frase começa pelo meu nome.

    "Jarvis, abre o YouTube"  -> AO_CHAMAR(chamada) e a frase inteira vai para a conversa
    "o Jarvis ficou bom"      -> nada (falou de mim, não comigo)

O nome é procurado aqui no PC, pelo Whisper pequeno, e só quando o som parece voz. O que não é comigo é esquecido na hora:
não vai para a internet, para o disco nem para o registro.
"""
from __future__ import annotations

import queue
import re
import threading
import time
from collections import deque
from difflib import SequenceMatcher

import notas

TAXA, BLOCO = 16_000, 800                      # 50 ms
ANTES, PAUSA, PRIMEIRA, DEPOIS = 14, 7, 38, 30  # em blocos: guardo antes da voz · silêncio que fecha a frase · 1ª olhada · olhadas seguintes
JANELA = 44                                    # num som que não para, olho os últimos 2,2 s

AO_CHAMAR = None                               # AO_CHAMAR(Chamada), numa thread nova
ESTADO = lambda: ("livre", "")                 # ("livre" | "ocupado" | "falando", o que estou dizendo)
AO_MUDAR = None                                # mudou de estado (a tela mostra)

_VOCATIVO = {"ei", "e", "eis", "hey", "ai", "oi", "ola", "oh", "ok", "okay", "opa", "em", "hoje", "olha", "fala", "entao", "bom", "boa", "dia",
             "tarde", "noite", "por", "favor", "alo", "escuta"}          # "hoje": é assim que ele escreve "ô, Jarvis"
_CALAR = re.compile(r"(para|pare|parou|chega|cala( a)? boca|cala|quieto|silencio|fica quieto|cancela|deixa( pra la)?|esquece|ja deu)( ai| por favor)?")


_SOBRE_MIM = {"ficou", "foi", "era", "fez", "falou", "disse", "respondeu", "funcionou", "quebrou", "travou", "abriu", "errou"}      # "Jarvis ficou bom"


def _parece(palavra: str, nome: str) -> bool:
    return palavra == nome or (len(nome) > 3 and abs(len(palavra) - len(nome)) < 3 and SequenceMatcher(None, palavra, nome).ratio() >= .8)


def chamou(texto: str, nome: str = "Jarvis", no_meio: bool = False) -> str | None:
    """O que veio depois do meu nome ("" = só o nome); None = não é comigo. no_meio: num som sem pausa o nome pode vir depois de outra fala."""
    alvo = notas.limpo(nome).split()
    if not alvo:
        return None
    if no_meio:                                # fica só a partir de um "…, Jarvis," ou "… . Jarvis"
        partes = re.split(r"(?<=[.!?…,])\s+", texto.strip())
        for i in range(1, len(partes)):        # o começo da janela é um pedaço de frase: "[o jardim d]a casa" já virou "Jarvis, a casa"
            r = chamou(" ".join(partes[i:]), nome)
            if r is not None and re.match(r"(\S+ )?\S+[,.!?]", partes[i]):
                return r
        return None
    cruas = texto.split()
    pal = [re.sub(r"[^\w]", "", notas.limpo(p)) for p in cruas]
    n = len(alvo)
    for i in range(min(4, len(pal) - n + 1)):
        if all(_parece(p, a) for p, a in zip(pal[i:i + n], alvo)):
            antes = pal[:i]
            # "O Jarvis ficou bom" é sobre mim; "Ô Jarvis" e "O Jarvis, abre" são comigo
            artigo = bool(antes) and antes[-1] == "o" and cruas[i - 1].lower().strip(",.!") == "o" and not cruas[i + n - 1].endswith((",", "!", "?", "."))
            conta = i + n < len(pal) and pal[i + n] in _SOBRE_MIM and not cruas[i + n - 1].endswith((",", "!", "."))
            if artigo or conta or any(p not in _VOCATIVO and p != "o" for p in antes if p):
                return None
            resto = [c for c, p in zip(cruas[i + n:], pal[i + n:]) if p]
            while resto and _parece(re.sub(r"[^\w]", "", notas.limpo(resto[0])), alvo[0]):      # "Jarvis. Jarvis."
                resto.pop(0)
            return " ".join(resto)
    return None


def so_calar(resto: str) -> bool:
    return bool(_CALAR.fullmatch(re.sub(r"[^\w ]", "", notas.limpo(resto)).strip()))


# ---------------- quem lê o nome ----------------
class Ouvido:
    """Whisper pequeno olhando só os segundos falados (~0,3 s). O normal enche até 30 s e leva dez vezes mais."""
    QUADROS = 600                              # 6 s

    def __init__(self, nome: str):
        import pipeline
        from faster_whisper.tokenizer import Tokenizer
        self.m = pipeline.whisper()
        self.tk = Tokenizer(self.m.hf_tokenizer, True, task="transcribe", language="pt")
        dica = f" Conversa com o assistente {nome}. {nome}, que horas são? Ô {nome}, coloca uma música."
        self.comeco = [self.tk.sot_prev] + self.tk.encode(dica)[:80] + list(self.tk.sot_sequence) + [self.tk.no_timestamps]

    def ler(self, som) -> str:
        """som: int16, 16 kHz. "" se não há voz de gente."""
        import numpy as np
        from faster_whisper.audio import pad_or_trim
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        topo = float(np.abs(som.astype(np.int32)).max()) if len(som) else 0
        if topo < 40:
            return ""
        a = som.astype(np.float32) / 32768 * min(30.0, 16000 / topo)
        if not get_speech_timestamps(a, VadOptions(threshold=.35, min_speech_duration_ms=150)):
            return ""
        e = self.m.encode(pad_or_trim(self.m.feature_extractor(a), self.QUADROS))
        r = self.m.model.generate(e, [self.comeco], beam_size=1, max_length=len(self.comeco) + 18)[0]
        return self.tk.decode(r.sequences_ids[0]).strip()


# ---------------- a frase que é comigo ----------------
class Chamada:
    """Faz o papel do microfone para voz.ouvir: primeiro o que ele já disse, depois o que continua dizendo."""

    def __init__(self, guardado: list, resto: str, acabou: bool, base: float, ganho: float):
        self.resto, self.acabou, self.base, self.ganho = resto, acabou, base, ganho
        self.so_nome = acabou and not resto
        self.calar = acabou and so_calar(resto)
        self._fila: queue.Queue = queue.Queue()
        for b in ([] if self.so_nome else guardado):
            self._fila.put(b)
        self.aberta, self._ate = True, time.time() + 75

    def poe(self, b) -> None:
        if time.time() > self._ate:            # ninguém pegou: não seguro o microfone para sempre
            self.aberta = False
        self._fila.put(b)

    def read(self, _n: int):
        try:
            return self._fila.get(timeout=3)[:, None], False
        except queue.Empty:
            raise RuntimeError("o microfone parou de mandar som") from None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.aberta = False


class Escuta:
    """Corta o som em frases e pergunta ao ouvido se são comigo. bloco() recebe 50 ms por vez: dá para testar sem microfone."""

    def __init__(self, ouvido, nome: str = "Jarvis"):
        self.ouvido, self.nome = ouvido, nome
        self.chamada: Chamada | None = None
        self.niveis: deque = deque(maxlen=160)               # 8 s: o que é barulho do lugar
        self.olhadas = 0
        self._zerar()

    def _zerar(self) -> None:
        self.frase: list = []
        self.antes: deque = deque(getattr(self, "antes", ()), maxlen=ANTES)
        self.altos: deque = deque(maxlen=4)
        self.quieto = self.vistos = 0
        self.olhar_em = PRIMEIRA

    @property
    def base(self) -> float:
        v = sorted(self.niveis)
        return v[len(v) // 5] if v else 0.0

    def bloco(self, b) -> None:
        import numpy as np
        if self.chamada:
            if self.chamada.aberta:
                return self.chamada.poe(b)
            self.chamada = None
            self.antes.clear()
            self._zerar()
        rms = float(np.sqrt(np.mean(b.astype(np.float32) ** 2)))
        self.niveis.append(rms)
        como, dizendo = ESTADO()
        if como == "ocupado" or (como == "falando" and any(_parece(p, notas.limpo(self.nome)) for p in re.findall(r"\w+", notas.limpo(dizendo)))):
            self.antes.clear()                               # já estou ouvindo pelo botão, ou é a minha voz dizendo o meu nome
            return self._zerar()
        alto = rms > max(self.base * 2.2, 18.0)
        if not self.frase:
            self.antes.append(b)
            self.altos.append(alto)
            if sum(self.altos) >= 3:
                self.frase, self.quieto = list(self.antes), 0
                self.antes.clear()
            return
        self.frase.append(b)
        self.quieto = 0 if alto else self.quieto + 1
        fim = self.quieto >= PAUSA
        if fim or len(self.frase) >= self.olhar_em:
            self._olhar(fim)

    def _olhar(self, fim: bool) -> None:
        import numpy as np
        seguida = self.vistos > 0
        if fim and seguida and len(self.frase) - self.vistos < 8:       # nada de novo desde a última olhada
            self.antes.extend(self.frase[-ANTES:])
            return self._zerar()
        trecho = self.frase[-JANELA:] if seguida else self.frase[:JANELA]
        self.olhadas += 1
        resto = chamou(self.ouvido.ler(np.concatenate(trecho)), self.nome, no_meio=seguida)
        if resto is not None and ESTADO()[0] != "ocupado":
            nv = [float(np.sqrt(np.mean(x.astype(np.float32) ** 2))) for x in trecho]
            fala = sorted(nv)[int(len(nv) * .7)]
            base = max(self.base, sorted(nv)[len(nv) // 5] if seguida else 0.0)
            alvo = max(base * 3.2, 120.0)                    # a mesma conta de voz.ouvir
            ganho = max(1.0, min(20.0, 3 * alvo / max(fala, 1.0), .7 * alvo / max(base, 1.0)))     # sobe a voz sem o barulho passar por voz
            c = self.chamada = Chamada(trecho if seguida else self.frase, resto, fim, base, ganho)
            self._zerar()
            if AO_CHAMAR:
                threading.Thread(target=AO_CHAMAR, args=(c,), daemon=True, name="chamou").start()
            return
        if fim:
            self.antes.extend(self.frase[-ANTES:])
            return self._zerar()
        self.vistos = len(self.frase)
        self.olhar_em = self.vistos + DEPOIS
        if len(self.frase) > 400:                            # som sem fim: não guardo mais que o necessário
            self.frase = self.frase[-JANELA:]
            self.vistos, self.olhar_em = JANELA, JANELA + DEPOIS


# ---------------- ligar, desligar e sobreviver a troca de microfone ----------------
_ligado = threading.Event()
_situacao = {"estado": "desligado", "erro": ""}


def estado() -> dict:
    return dict(_situacao)


def _mudou(e: str, erro: str = "") -> None:
    if (_situacao["estado"], _situacao["erro"]) != (e, erro):
        _situacao.update(estado=e, erro=erro)
        if AO_MUDAR:
            AO_MUDAR(dict(_situacao))


def vigiar(quero) -> None:
    """Laço da vida toda. quero() -> None ou {"microfone", "nome"}; mudou lá, muda aqui em até 1 s."""
    if _ligado.is_set():
        return
    _ligado.set()
    while True:
        cfg = quero()
        if not cfg:
            _mudou("desligado")
            time.sleep(1)
            continue
        try:
            _mudou("preparando")
            ouvido = Ouvido(cfg["nome"])
            _capturar(cfg, ouvido, quero)
        except Exception as e:  # noqa: BLE001 — microfone tirado da tomada, sem internet para baixar o ouvido…
            print("[escuta]", str(e)[:160])
            _mudou("erro", str(e)[:120])
            time.sleep(4)
            _procurar_microfones()


def _procurar_microfones() -> None:
    """O PortAudio só enxerga aparelho novo se recomeçar; com alguém falando ou ouvindo eu espero."""
    if ESTADO()[0] != "livre":
        return
    try:
        import sounddevice as sd
        sd._terminate()
        sd._initialize()
    except Exception as e:  # noqa: BLE001
        print("[escuta] microfones:", str(e)[:120])


def _capturar(cfg: dict, ouvido, quero) -> None:
    import sounddevice as sd

    import voz
    fila: queue.Queue = queue.Queue()
    e = Escuta(ouvido, cfg["nome"])
    with sd.InputStream(samplerate=TAXA, channels=1, dtype="int16", blocksize=BLOCO, device=voz.aparelho(cfg["microfone"]),
                        callback=lambda d, *_: fila.put(d[:, 0].copy())):
        _mudou("ouvindo")
        conferir = 0
        while True:
            try:
                b = fila.get(timeout=3)
            except queue.Empty:
                raise RuntimeError("o microfone parou de mandar som") from None
            e.bloco(b)
            conferir += 1
            if conferir >= 20:
                conferir = 0
                if quero() != cfg and not (e.chamada and e.chamada.aberta):
                    return

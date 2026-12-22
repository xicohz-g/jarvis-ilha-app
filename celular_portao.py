"""Portão do celular: a única porta que vai para a internet (pelo túnel). 127.0.0.1:8797.

Um WebSocket (/cel) leva tudo: pedidos, avisos ao vivo e voz nos dois sentidos.
    PC -> {t:"ola", n}                         celular -> {t:"entrar", id, n, prova: HMAC(chave, "cel|n_pc|n_cel")}
    PC -> {t:"dentro", prova: HMAC(chave, "pc|n_cel|n_pc"), …}      (o celular também confere quem é o PC)
    {t:"pedir", i, r:"rota", d:{…}} -> {t:"resp", i, ok, d|erro}
    {t:"ev", e:"tarefa|aprovacao|…", d}        {t:"voz", e:"fase|legenda|resposta|vazio|erro|fim", …}
    binário: [1][s] µ-law 16 kHz (microfone) · [2][s] µ-law 24 kHz (voz do Jarvis) · [3][s] mp3 inteiro
    s = número da fala: o que sobrou de uma fala interrompida é descartado
A chave do aparelho nunca viaja. Arquivos usam bilhete de 10 minutos: /b/<bilhete>, /v/<bilhete>/ (prévia), /subir/<bilhete>.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import io
import json
import mimetypes
import os
import re
import secrets
import struct
import threading
import time
import urllib.request
from pathlib import Path

import numpy as np
from aiohttp import WSMsgType, web

import cofre
import fila
import gerente
import registro
import tunel

BASE = Path(__file__).resolve().parent
PASTA = BASE / "dados"
PORTA = 8797
ILHA = "http://127.0.0.1:8790"
BILHETE_VALE = 600
PAREAR_VALE = 600
MAX_ARQUIVO = 60 * 1024 * 1024
FOTOS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic")


# ---------------- voz comprimida (µ-law: metade do tamanho, sem atraso) ----------------
def _tabelas():
    u = ~np.arange(256, dtype=np.int32) & 0xFF
    m = ((u & 0x0F) << 3) + 0x84
    v = (m << ((u >> 4) & 7)) - 0x84
    return np.where(u & 0x80, -v, v).astype("<i2")


_ULAW = _tabelas()


def de_ulaw(b: bytes) -> bytes:
    return _ULAW[np.frombuffer(b, dtype=np.uint8)].tobytes()


def para_ulaw(pcm: bytes) -> bytes:
    x = np.frombuffer(pcm[:len(pcm) // 2 * 2], dtype="<i2").astype(np.int32)
    sinal = np.where(x < 0, 0x80, 0)
    x = np.minimum(np.abs(x), 32635) + 0x84
    exp = np.floor(np.log2(x)).astype(np.int32) - 7
    man = (x >> (exp + 3)) & 0x0F
    return (~(sinal | (exp << 4) | man) & 0xFF).astype(np.uint8).tobytes()


# ---------------- aparelhos pareados ----------------
_trava = threading.RLock()


def _arq() -> Path:
    return PASTA / "celular.json"


def ler() -> dict:
    try:
        d = json.loads(_arq().read_text(encoding="utf-8"))
    except FileNotFoundError:
        d = {}
    return {"ligado": False, "aparelhos": [], **d}


def _gravar(d: dict) -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    tmp = _arq().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, _arq())


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def de_b64(t: str) -> bytes:
    return base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))


def _valem(d: dict) -> list[dict]:
    return [a for a in d["aparelhos"] if a.get("visto") or time.time() - a["criado"] < PAREAR_VALE]


def novo_aparelho() -> dict:
    """Começa um pareamento. O código vale 10 minutos; quem entrar primeiro com ele fica."""
    with _trava:
        d = ler()
        d["aparelhos"] = [a for a in d["aparelhos"] if a.get("visto")]     # o código antigo não usado morre
        a = {"id": secrets.token_hex(6), "chave": b64(secrets.token_bytes(32)), "nome": "", "criado": time.time(), "visto": 0}
        d["aparelhos"].append(a)
        _gravar(d)
    return a


def aparelho(aid: str) -> dict | None:
    with _trava:
        return next((a for a in _valem(ler()) if a["id"] == aid), None)


def tirar_aparelho(aid: str) -> None:
    with _trava:
        d = ler()
        d["aparelhos"] = [a for a in d["aparelhos"] if a["id"] != aid]
        _gravar(d)
    registro.anotar("celular_tirado", aid)


def _visto(aid: str, nome: str) -> None:
    with _trava:
        d = ler()
        for a in d["aparelhos"]:
            if a["id"] == aid:
                novo = not a.get("visto")
                a.update(visto=time.time(), nome=(nome or a["nome"] or "Celular")[:40])
                _gravar(d)
                if novo:
                    registro.anotar("celular_pareado", a["nome"])


def chaves() -> list[bytes]:
    with _trava:
        return [de_b64(a["chave"]) for a in _valem(ler())]


def prova(chave: bytes, quem: str, a: str, b: str) -> str:
    return hmac.new(chave, f"{quem}|{a}|{b}".encode(), hashlib.sha256).hexdigest()


# ---------------- conversa com a ilha (HTTP local) ----------------
def _ilha(caminho: str, corpo: bytes | dict | None = None, timeout: float = 8):
    if isinstance(corpo, dict):
        corpo = json.dumps(corpo).encode()
    with urllib.request.urlopen(urllib.request.Request(ILHA + caminho, data=corpo), timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def _ilha_estado() -> dict:
    try:
        return _ilha("/api/estado")
    except Exception:
        return {}


def _abrir_ilha() -> bool:
    if _ilha_estado():
        return True
    import servico
    servico._abrir_ilha()
    fim = time.time() + 20
    while time.time() < fim:
        time.sleep(0.6)
        if _ilha_estado():
            return True
    return False


ABRIR_ILHA = _abrir_ilha       # testes trocam


def pico_do_som(pcm: bytes) -> int:
    import numpy as np
    x = np.frombuffer(pcm[:len(pcm) // 2 * 2], dtype="<i2")
    return int(np.abs(x.astype(np.int32)).max()) if len(x) else 0


class Voz:
    """Uma vez de fala: manda o microfone para a ilha e traz a voz de volta."""

    def __init__(self, cliente: "Cliente", texto: str, quer_voz: bool, num: int = 0):
        self.num = num & 255
        self.c, self.texto, self.quer_voz = cliente, texto, quer_voz
        self.sid, self.acabou = "", False
        self.bytes_mic, self.pico, self.fim_como, self.t0 = 0, 0, "", time.time()
        self.fila: asyncio.Queue = asyncio.Queue()
        self.tarefa = asyncio.create_task(self._rodar())
        self.leitor: asyncio.Task | None = None

    async def _rodar(self):
        try:
            r = await asyncio.to_thread(self._comecar)
            self.sid = r["sid"]
            self.leitor = asyncio.create_task(asyncio.to_thread(self._ler, asyncio.get_running_loop()))
            while True:
                item = await self.fila.get()
                if item in ("fim", "calar"):
                    await asyncio.to_thread(_ilha, f"/api/cel_voz/{item}?sid={self.sid}", b"")
                    if item == "calar":
                        return
                    continue
                junto = [item]
                fecho = None
                while not self.fila.empty():        # a rede atrasou: manda tudo de uma vez
                    x = self.fila.get_nowait()
                    if isinstance(x, str):
                        fecho = x
                        break
                    junto.append(x)
                self.bytes_mic += sum(map(len, junto))
                self.pico = max(self.pico, max(pico_do_som(x) for x in junto))
                await asyncio.to_thread(_ilha, f"/api/cel_voz/audio?sid={self.sid}", b"".join(junto))
                if fecho:
                    self.fila.put_nowait(fecho)
        except asyncio.CancelledError:
            pass
        except Exception as e:  # noqa: BLE001
            await self.ev("erro", "Não consegui falar com o Jarvis no PC. " + str(e)[:80])
            await self.fim()

    def _comecar(self) -> dict:
        corpo = {"texto": self.texto, "voz": self.quer_voz}
        try:
            return _ilha("/api/cel_voz/comecar", corpo)
        except Exception:
            if not ABRIR_ILHA():
                raise RuntimeError("a ilha está fechada")
            return _ilha("/api/cel_voz/comecar", corpo)

    def _ler(self, loop):
        def mandar(co):
            asyncio.run_coroutine_threadsafe(co, loop).result(30)
        try:
            with urllib.request.urlopen(f"{ILHA}/api/cel_voz/sair?sid={self.sid}", timeout=200) as r:
                while True:
                    cab = r.read(5)
                    if len(cab) < 5:
                        break
                    dados = r.read(struct.unpack(">I", cab[1:])[0])
                    if cab[:1] == b"J":
                        d = json.loads(dados)
                        mandar(self.ev(d.pop("e"), d.pop("texto", ""), **d))
                    elif cab[:1] == b"A":
                        mandar(self.som(2, para_ulaw(dados)))
                    elif cab[:1] == b"M":
                        mandar(self.som(3, dados))
        except Exception as e:  # noqa: BLE001
            try:
                mandar(self.ev("erro", "A conversa caiu: " + str(e)[:80]))
            except Exception:
                pass
        try:
            mandar(self.fim())
        except Exception:
            pass

    async def ev(self, e: str, texto: str = "", **mais):
        if e in ("resposta", "vazio", "erro"):
            self.fim_como = e
        if self.c.voz is self:
            await self.c.voz_ev(e, texto, s=self.num, **mais)

    async def som(self, tipo: int, dados: bytes):
        if self.c.voz is self:
            await self.c.bytes(bytes([tipo, self.num]) + dados)

    async def fim(self):
        if self.acabou:
            return
        self.acabou = True
        # só números, nunca o que foi dito: serve para saber se o microfone chegou
        registro.anotar("voz_celular", self.fim_como or "parou", segundos_mic=round(self.bytes_mic / 32000, 1), pico=self.pico,
                        durou=round(time.time() - self.t0, 1), por="texto" if self.texto else "voz")
        if self.c.voz is self:
            await self.ev("fim")
            self.c.voz = None
        self.tarefa.cancel()


class Cliente:
    def __init__(self, ws, ap: dict):
        self.ws, self.ap, self.voz = ws, ap, None

    async def json(self, d: dict):
        try:
            await asyncio.wait_for(self.ws.send_str(json.dumps(d, ensure_ascii=False, default=str)), 25)
        except Exception:
            await self.ws.close()

    async def bytes(self, b: bytes):
        try:
            await asyncio.wait_for(self.ws.send_bytes(b), 25)
        except Exception:
            await self.ws.close()

    async def voz_ev(self, e: str, texto: str = "", **mais):
        await self.json({"t": "voz", "e": e, "texto": texto, **mais})


def _limpo(nome: str) -> str:
    n = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(nome or "arquivo").name).strip(". ")
    return n[-90:] or "arquivo"


class Portao:
    def __init__(self, porta: int = PORTA, app_teste: bool | None = None):
        self.porta = porta
        self.app_teste = bool(os.environ.get("JARVIS_CEL_TESTE")) if app_teste is None else app_teste
        self.clientes: set[Cliente] = set()
        self.bilhetes: dict[str, dict] = {}
        self.erros: dict[str, list[float]] = {}
        self.unicos: dict[str, dict] = {}
        self.loop: asyncio.AbstractEventLoop | None = None
        self.no_ar = threading.Event()
        self.tunel = tunel.Tunel(porta, chaves, lambda: None)
        self._parar = threading.Event()
        self._esperando = 0
        self._sessao = secrets.token_hex(4)

    # ---------- ligar ----------
    def iniciar(self) -> "Portao":
        threading.Thread(target=self._rodar, daemon=True, name="portao-celular").start()
        if not self.no_ar.wait(10):
            raise RuntimeError("o portão do celular não ligou")
        gerente.ouvintes.append(self.evento)
        threading.Thread(target=self._ouvir_ilha, daemon=True, name="portao-ilha").start()
        return self

    def desligar(self) -> None:
        self._parar.set()
        self.tunel.desligar()
        if self.evento in gerente.ouvintes:
            gerente.ouvintes.remove(self.evento)
        if self.loop:
            self.loop.call_soon_threadsafe(self.loop.stop)

    def _rodar(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        app = web.Application(client_max_size=1024 * 1024)
        app.router.add_get("/cel", self._ws)
        app.router.add_get("/b/{b}", self._baixar)
        app.router.add_get("/b/{b}/{nome}", self._baixar)
        app.router.add_get("/v/{b}/{resto:.*}", self._previa)
        app.router.add_post("/subir/{b}", self._subir)
        if self.app_teste:      # só para testar a tela neste PC
            app.router.add_static("/app", BASE / "celular" / "app" / "src" / "main" / "assets")
            app.router.add_static("/app-teste", BASE / "celular" / "teste")
        app.router.add_get("/{resto:.*}", self._resto)

        async def ligar():
            r = web.AppRunner(app, access_log=None)
            await r.setup()
            s = web.TCPSite(r, "127.0.0.1", self.porta)
            await s.start()
            if not self.porta:
                self.porta = r.addresses[0][1]
                self.tunel.porta = self.porta
            self.no_ar.set()
        try:
            self.loop.run_until_complete(ligar())
            self.loop.run_forever()
        except OSError as e:
            registro.anotar("erro", f"portão do celular: {e}")

    # ---------- avisos ----------
    def evento(self, tipo: str, d: dict) -> None:
        if tipo in ("batimento",) or not self.clientes or not self.loop:
            return
        if tipo == "tarefa":
            d = self._curta(d)
        self.loop.call_soon_threadsafe(lambda: [asyncio.ensure_future(c.json({"t": "ev", "e": tipo, "d": d}))
                                                for c in list(self.clientes)])

    def _ouvir_ilha(self):
        """O que nasce na ilha (envio esperando sim, conversa no PC) também aparece no celular."""
        while not self._parar.is_set():
            if not self.clientes:
                self._parar.wait(1)
                continue
            try:
                with urllib.request.urlopen(ILHA + "/api/eventos", timeout=60) as r:
                    for l in r:
                        if self._parar.is_set() or not self.clientes:
                            break
                        if not l.startswith(b"data: "):
                            continue
                        ev = json.loads(l[6:])
                        if ev.get("tipo") == "pendentes":
                            self.evento("envios", {"lista": self._envios(ev.get("lista") or [])})
                        elif ev.get("tipo") == "conversa":
                            self.evento("conversa", {})
            except Exception:
                self._parar.wait(5)

    @staticmethod
    def _envios(lista: list[dict]) -> list[dict]:
        return [{"id": p["id"], "tipo": "envio", "titulo": p["titulo"], "detalhe": p.get("resumo", ""),
                 "sim": p.get("sim", "Mandar"), "nao": p.get("nao", "Cancelar")} for p in lista if p.get("tipo") != "nucleo"]

    # ---------- entrada ----------
    def _ip(self, req) -> str:
        return req.headers.get("CF-Connecting-IP") or req.remote or "?"

    def _travado(self, ip: str) -> bool:
        agora = time.time()
        for k in [k for k, v in self.erros.items() if agora - v[-1] > 600]:
            self.erros.pop(k)
        return len(self.erros.get(ip, [])) >= 6

    async def _ws(self, req):
        ip = self._ip(req)
        origem = req.headers.get("Origin")
        if origem and not self.app_teste:       # página de site não entra; o app não manda Origin
            return web.Response(status=403)
        if self._travado(ip) or self._esperando >= 20:
            return web.Response(status=429)
        ws = web.WebSocketResponse(heartbeat=50, max_msg_size=2 * 1024 * 1024, compress=False)
        await ws.prepare(req)
        n_pc = secrets.token_hex(16)
        self._esperando += 1
        try:
            await ws.send_json({"t": "ola", "n": n_pc})
            m = await ws.receive(timeout=10)
            d = json.loads(m.data) if m.type == WSMsgType.TEXT else {}
            ap = aparelho(str(d.get("id") or ""))
            n_cel = str(d.get("n") or "")
            certo = prova(de_b64(ap["chave"]) if ap else secrets.token_bytes(32), "cel", n_pc, n_cel)
            if not ap or len(n_cel) < 16 or not hmac.compare_digest(certo, str(d.get("prova") or "")):
                self.erros.setdefault(ip, []).append(time.time())
                registro.anotar("celular_recusado", "chave errada")
                await ws.close(code=4001, message=b"chave")
                return ws
        except Exception:
            await ws.close()
            return ws
        finally:
            self._esperando -= 1
        self.erros.pop(ip, None)
        await asyncio.to_thread(_visto, ap["id"], str(d.get("nome") or ""))
        c = Cliente(ws, ap)
        await ws.send_json({"t": "dentro", "prova": prova(de_b64(ap["chave"]), "pc", n_cel, n_pc), "sessao": self._sessao})
        self.clientes.add(c)
        try:
            async for m in ws:
                if m.type == WSMsgType.BINARY:
                    if c.voz and len(m.data) > 2 and m.data[0] == 1 and m.data[1] == c.voz.num:
                        c.voz.fila.put_nowait(de_ulaw(m.data[2:]))
                elif m.type == WSMsgType.TEXT:
                    d = json.loads(m.data)
                    if d.get("t") == "voz":
                        await self._voz(c, d)
                    elif d.get("t") == "pedir":
                        asyncio.create_task(self._pedir(c, d))
        except Exception as e:  # noqa: BLE001
            registro.anotar("erro", f"celular: {str(e)[:120]}")
        finally:
            self.clientes.discard(c)
            if c.voz:
                c.voz.fila.put_nowait("calar")
        return ws

    async def _voz(self, c: Cliente, d: dict):
        a = d.get("a")
        if a == "comecar":
            if c.voz:
                c.voz.fila.put_nowait("calar")
                c.voz = None
            c.voz = Voz(c, str(d.get("texto") or "")[:4000], d.get("voz") is not False, int(d.get("s") or 0))
        elif c.voz and a in ("fim", "calar"):
            c.voz.fila.put_nowait(a)

    async def _pedir(self, c: Cliente, d: dict):
        r = str(d.get("r") or "")
        try:
            fn = self.ROTAS.get(r)
            if not fn:
                raise ValueError("não conheço esse pedido")
            v = await asyncio.to_thread(fn, self, d.get("d") or {}, c)
            await c.json({"t": "resp", "i": d.get("i"), "ok": True, "d": v})
        except Exception as e:  # noqa: BLE001
            await c.json({"t": "resp", "i": d.get("i"), "ok": False, "erro": str(e)[:300] or type(e).__name__})

    # ---------- arquivos ----------
    def _bilhete(self, **d) -> str:
        agora = time.time()
        for k in [k for k, v in self.bilhetes.items() if v["ate"] < agora]:
            self.bilhetes.pop(k)
        b = secrets.token_urlsafe(24)
        self.bilhetes[b] = {**d, "ate": agora + BILHETE_VALE}
        return b

    def _vale(self, req, tipo: str) -> dict | None:
        b = self.bilhetes.get(req.match_info.get("b") or "")
        return b if b and b["tipo"] == tipo and b["ate"] > time.time() else None

    async def _baixar(self, req):
        b = self._vale(req, "arquivo")
        if not b or not Path(b["arq"]).is_file():
            return web.Response(status=404, text="Esse link venceu. Abra de novo pelo app.")
        nome = _limpo(b["nome"]).encode("ascii", "ignore").decode() or "arquivo"
        return web.FileResponse(b["arq"], headers={"Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "no-store"})

    def _servir(self, b: dict, resto: str):
        raiz = Path(b["dir"]).resolve()
        alvo = (raiz / (resto or "index.html")).resolve()
        if alvo.is_dir():
            alvo = alvo / "index.html"
        if not alvo.is_file() and alvo.with_suffix(".html").is_file():
            alvo = alvo.with_suffix(".html")
        if raiz not in alvo.parents or not alvo.is_file():
            return web.Response(status=404, text="não achei")
        return web.FileResponse(alvo, headers={"Cache-Control": "no-store", "Content-Type": mimetypes.guess_type(alvo.name)[0] or "application/octet-stream"})

    async def _previa(self, req):
        b = self._vale(req, "previa")
        if not b:
            return web.Response(status=404, text="Essa prévia venceu. Abra de novo pelo app.")
        r = self._servir(b, req.match_info["resto"])
        r.set_cookie("jv", req.match_info["b"], max_age=BILHETE_VALE, httponly=True, samesite="Lax")
        return r

    async def _resto(self, req):
        """Site que chama /assets/… da raiz: o cookie da prévia diz de qual trabalho é."""
        b = self.bilhetes.get(req.cookies.get("jv") or "")
        if b and b["tipo"] == "previa" and b["ate"] > time.time():
            return self._servir(b, req.match_info["resto"])
        return web.Response(status=404)

    async def _subir(self, req):
        bid = req.match_info["b"]
        b = self._vale(req, "subir")
        if not b:
            return web.json_response({"ok": False, "erro": "venceu"}, status=404)
        self.bilhetes.pop(bid, None)
        pasta = PASTA / "recebidos"
        pasta.mkdir(parents=True, exist_ok=True)
        arq = pasta / f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}-{_limpo(b['nome'])}"
        n = 0
        try:
            with open(arq, "wb") as f:
                async for p in req.content.iter_chunked(65536):
                    n += len(p)
                    if n > MAX_ARQUIVO:
                        raise ValueError("arquivo maior que 60 MB")
                    f.write(p)
        except Exception as e:  # noqa: BLE001
            arq.unlink(missing_ok=True)
            return web.json_response({"ok": False, "erro": str(e)[:120]}, status=400)
        registro.anotar("celular_arquivo", arq.name)
        return web.json_response({"ok": True, "arquivo": arq.name})

    # ---------- rotas ----------
    @staticmethod
    def _curta(t: dict) -> dict:
        d = {k: t.get(k) for k in ("id", "titulo", "ideia", "estado", "origem", "progresso", "passo", "perguntas",
                                   "pergunta_claude", "erro", "criada", "atualizada", "quem")}
        d["ideia"] = (d["ideia"] or "")[:300]
        e = t.get("entrega") or {}
        if t.get("estado") == "pronta":
            d["entrega"] = {"resumo": (e.get("resumo") or "")[:600], "links": (e.get("links") or [])[:6],
                            "zip": bool(e.get("zip")), "previa": bool(e.get("previa")), "arquivos": e.get("arquivos") or 0}
        return d

    @staticmethod
    def _aprovacoes() -> list[dict]:
        out = []
        for a in fila.aprovacoes_pendentes():
            if a["tipo"] == "pergunta":
                continue
            t = fila.pegar(a["tarefa"]) or {}
            out.append({**{k: a.get(k) for k in ("id", "tarefa", "tipo", "titulo", "detalhe", "criada")},
                        "titulo_tarefa": t.get("titulo") or ""})
        return out

    def r_inicio(self, d, c):
        est = _ilha_estado()
        return {"tarefas": [self._curta(gerente.resumo(t)) for t in fila.listar(limite=40)],
                "aprovacoes": self._aprovacoes(), "perguntas": self._perguntas(),
                "envios": self._envios((est.get("_") or {}).get("pendentes") or []),
                "conversa": self._conversa(est), "mascote": est.get("mascote") or {}, "ilha": bool(est),
                "perfil": {k: (est.get("perfil") or {}).get(k, "") for k in ("nome", "assistente")},
                "pc": os.environ.get("COMPUTERNAME", "PC")}

    @staticmethod
    def _perguntas() -> list[dict]:
        out = []
        for a in fila.aprovacoes_pendentes():
            if a["tipo"] == "pergunta":
                out.append({"tarefa": a["tarefa"], "texto": a["titulo"] + ("\n" + a["detalhe"] if a.get("detalhe") else "")})
        return out

    @staticmethod
    def _conversa(est: dict) -> list[dict]:
        return [{"de": m["de"], "texto": m["texto"], "t": m.get("t")} for m in (est.get("conversa") or [])[-40:]]

    def r_tarefa(self, d, c):
        t = fila.pegar(str(d.get("id")))
        if not t:
            raise ValueError("não achei esse trabalho")
        r = self._curta(gerente.resumo(t))
        r.update(ideia=t["ideia"], todos=t["todos"] or [], anexos=[Path(a).name for a in t["anexos"] or []],
                 registro=[{"ts": l.get("ts"), "tipo": l.get("tipo"), "texto": (l.get("texto") or "")[:200]}
                           for l in registro.ultimos(25, tarefa=t["id"])])
        if t["estado"] == "pronta" and t["quem"] != "claude_code":
            r["resultado"] = (t["resultado"] or "")[:20000]
        return r

    def _anexos(self, nomes) -> list[str]:
        out = []
        for n in nomes or []:
            p = PASTA / "recebidos" / Path(str(n)).name
            if not p.is_file():
                raise ValueError("a foto ou arquivo não chegou; mande de novo")
            out.append(str(p))
        return out

    def r_nova(self, d, c):
        un = str(d.get("unico") or "")
        if un and un in self.unicos:         # o celular repetiu porque a rede caiu antes da resposta
            return self.unicos[un]
        anexos = self._anexos(d.get("anexos"))
        texto = str(d.get("texto") or "").strip() or ("Veja o arquivo em anexo e faça o que for preciso." if anexos else "")
        if not texto:
            raise ValueError("faltou dizer o que é para fazer")
        quem = str(d.get("quem") or "auto")
        feito = gerente.na_hora(texto, quem, anexos, "celular")
        t = {"feito": feito} if feito else self._curta(gerente.resumo(gerente.receber(texto[:8000], origem="celular", quem=quem, anexos=anexos)))
        if un:
            self.unicos[un] = t
            while len(self.unicos) > 200:
                self.unicos.pop(next(iter(self.unicos)))
        return t

    @staticmethod
    def _ok(r: dict) -> dict:
        if not r.get("ok"):
            raise ValueError(r.get("erro") or "não deu certo")
        return {}

    def r_aprovar(self, d, c):
        aid, sim = str(d.get("id")), d.get("sim") is True
        a = fila.aprovacao(aid)
        if not a:                            # envio de WhatsApp/e-mail/Lixeira: mora na ilha
            r = _ilha("/api/pendente", {"id": aid, "mandar": sim}, 60)
            return self._ok(r)
        if sim and a["tipo"] in ("senha", "pagar") and d.get("digital") is not True:
            raise PermissionError("Senha e pagamento precisam da sua digital no celular.")
        sempre = sim and d.get("sempre") is True and a["tipo"] == "senha"
        return self._ok(gerente.decidir(aid, sim, "sempre" if sempre else ""))

    def r_arquivo(self, d, c):
        t = fila.pegar(str(d.get("tarefa"))) or {}
        e = t.get("entrega") or {}
        if d.get("o") == "previa":
            if not e.get("previa_dir"):
                raise ValueError("esse trabalho não tem prévia")
            return {"caminho": f"/v/{self._bilhete(tipo='previa', dir=e['previa_dir'])}/"}
        arq = PASTA / "entregas" / f"{t.get('id')}.zip"
        if not e.get("zip") or not arq.is_file():
            raise ValueError("esse trabalho não tem arquivos")
        nome = _limpo((t.get("titulo") or "entrega")[:50]) + ".zip"
        return {"caminho": f"/b/{self._bilhete(tipo='arquivo', arq=str(arq), nome=nome)}", "nome": nome, "tamanho": arq.stat().st_size}

    def r_cofre(self, d, c):
        a, lid = d.get("acao"), str(d.get("id") or "")
        if a == "nivel":
            if d.get("nivel") != "perguntar" and d.get("digital") is not True:
                raise PermissionError("Liberar senha precisa da sua digital.")
            cofre.mudar_nivel(lid, str(d.get("nivel")))
        elif a == "revogar":
            cofre.revogar(lid)
        elif a:
            raise ValueError("isso só dá para fazer no PC")
        return {"logins": cofre.listar(), "usos": cofre.usos(30)}

    def r_ias(self, d, c):
        import ias_web
        return {"ias": [{k: f.get(k) for k in ("id", "nome", "bom_para", "tipo")} for f in ias_web.fichas()]}

    def r_pc(self, d, c):
        import maos
        import psutil
        r = {"nome": os.environ.get("COMPUTERNAME", "PC"), "cpu": round(psutil.cpu_percent(0.2)),
             "memoria": round(psutil.virtual_memory().percent), "disco": round(psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\").percent),
             "ligado_desde": psutil.boot_time()}
        try:
            r["volume"], r["mudo"] = maos._sis.volume()
        except Exception:
            r["volume"], r["mudo"] = None, False
        return r

    def r_pc_acao(self, d, c):
        import maos
        a = d.get("acao")
        if a in ("volume", "mudo", "bloquear"):
            return {"texto": maos.fazer({"acao": a, "valor": d.get("valor")})}
        raise ValueError("isso não dá para fazer pelo celular")

    def r_tela(self, d, c):
        import maos
        import visao
        jpg = visao.reduzir(maos.print_tela()[0], 1600 if d.get("grande") else 1000, 72)
        return {"jpg": base64.b64encode(jpg).decode()}

    def r_olhar(self, d, c):
        import visao
        arq = Path(self._anexos([d.get("arquivo")])[0])
        if arq.suffix.lower() not in FOTOS:
            raise ValueError("isso não é uma foto")
        return {"texto": visao.olhar(str(d.get("texto") or ""), imagem=arq.read_bytes())}

    ROTAS = {
        "inicio": r_inicio, "tarefa": r_tarefa, "nova": r_nova, "aprovar": r_aprovar, "arquivo": r_arquivo,
        "cofre": r_cofre, "ias": r_ias, "pc": r_pc, "pc_acao": r_pc_acao, "tela": r_tela, "olhar": r_olhar,
        "conversa": lambda s, d, c: {"conversa": s._conversa(_ilha_estado())},
        "responder": lambda s, d, c: s._ok(gerente.responder(str(d.get("id")), str(d.get("texto") or "")[:4000])),
        "cancelar": lambda s, d, c: s._ok(gerente.cancelar(str(d.get("id")))),
        "retomar": lambda s, d, c: s._ok(gerente.retomar(str(d.get("id")))),
        "parar_tudo": lambda s, d, c: gerente.parar_tudo(),
        "subir": lambda s, d, c: {"caminho": "/subir/" + s._bilhete(tipo="subir", nome=_limpo(str(d.get("nome") or "arquivo")))},
        "sair": lambda s, d, c: tirar_aparelho(c.ap["id"]) or {},
    }

    # ---------- tela do PC ----------
    def situacao(self) -> dict:
        d = ler()
        on = {c.ap["id"] for c in self.clientes}
        return {"ligado": d["ligado"], "tunel": self.tunel.estado, "erro": self.tunel.erro,
                "aparelhos": [{"id": a["id"], "nome": a["nome"], "visto": a["visto"], "online": a["id"] in on}
                              for a in d["aparelhos"] if a.get("visto")]}

    def acao(self, c: dict) -> dict:
        a = c.get("acao")
        if a in ("ligar", "desligar"):
            with _trava:
                d = ler()
                d["ligado"] = a == "ligar"
                _gravar(d)
            self.tunel.ligar() if a == "ligar" else self.tunel.desligar()
            if a == "desligar":
                self._derrubar()
        elif a == "parear":
            ap = novo_aparelho()
            if self.tunel.url:
                threading.Thread(target=self.tunel.avisar, daemon=True).start()
            link = f"jarvisilha://parear?i={ap['id']}&k={ap['chave']}" + (f"&u={self.tunel.url[8:]}" if self.tunel.url else "")
            return {"ok": True, "link": link, "qr": _qr(link), "vale": PAREAR_VALE, **self.situacao()}
        elif a == "tirar":
            tirar_aparelho(str(c.get("id")))
            self._derrubar(str(c.get("id")))
        return {"ok": True, **self.situacao()}

    def _derrubar(self, aid: str = "") -> None:
        if self.loop:
            self.loop.call_soon_threadsafe(lambda: [asyncio.ensure_future(c.ws.close()) for c in list(self.clientes)
                                                    if not aid or c.ap["id"] == aid])


def _qr(texto: str) -> str:
    import qrcode
    import qrcode.image.svg
    b = io.BytesIO()
    qrcode.make(texto, image_factory=qrcode.image.svg.SvgPathImage, border=2).save(b)
    return re.sub(r"<\?xml.*?\?>\s*", "", b.getvalue().decode())

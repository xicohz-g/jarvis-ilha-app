"""Fase 5: portão do celular de verdade (WebSocket numa porta livre), com uma ilha de mentira."""
import asyncio
import json
import secrets
import threading
import time
import urllib.error
from http.server import ThreadingHTTPServer

import aiohttp
import numpy as np
import pytest

import celular_portao as cp
import cofre
import fila
import gerente
import servidor
import tunel


@pytest.fixture
def portao(pasta, monkeypatch):
    monkeypatch.setattr(cp, "ILHA", "http://127.0.0.1:9")       # ilha fechada, a não ser que o teste abra
    monkeypatch.setattr(cp, "RESERVA", "http://127.0.0.1:9")
    monkeypatch.setattr(cp, "_viva", {"t": 0.0, "url": ""})
    monkeypatch.setattr(cp, "ABRIR_ILHA", lambda: False)
    monkeypatch.setattr(tunel, "publicar", lambda k, u: True)
    p = cp.Portao(0, app_teste=False).iniciar()
    yield p
    p.desligar()


class Cel:
    """Celular de mentira: mesma conversa do app."""

    def __init__(self, portao, ap, chave=None, **h):
        self.p, self.ap, self.chave, self.h, self.eventos, self.i = portao, ap, chave or cp.de_b64(ap["chave"]), h, [], 0

    async def __aenter__(self):
        self.s = aiohttp.ClientSession()
        self.ws = await self.s.ws_connect(f"http://127.0.0.1:{self.p.porta}/cel", headers=self.h)
        n_pc, n = (await self.ws.receive_json())["n"], secrets.token_hex(16)
        await self.ws.send_json({"t": "entrar", "id": self.ap["id"], "n": n, "nome": "S23", "prova": cp.prova(self.chave, "cel", n_pc, n)})
        m = await self.ws.receive()
        self.dentro = m.type == aiohttp.WSMsgType.TEXT
        if self.dentro:
            assert json.loads(m.data)["prova"] == cp.prova(self.chave, "pc", n, n_pc)
        return self

    async def __aexit__(self, *a):
        await self.ws.close()
        await self.s.close()

    async def pedir(self, r, **d):
        self.i += 1
        await self.ws.send_json({"t": "pedir", "i": self.i, "r": r, "d": d})
        while True:
            m = await self.ws.receive_json(timeout=15)
            if m["t"] == "resp" and m["i"] == self.i:
                return m
            self.eventos.append(m)

    async def ate(self, cond, tempo=15):
        for e in self.eventos:
            if cond(e):
                return e
        fim = time.time() + tempo
        while time.time() < fim:
            m = await self.ws.receive(timeout=tempo)
            e = json.loads(m.data) if m.type == aiohttp.WSMsgType.TEXT else {"bin": m.data}
            self.eventos.append(e)
            if cond(e):
                return e
        raise AssertionError("não chegou")


def rodar(co):
    return asyncio.run(asyncio.wait_for(co, 50))


def test_ulaw_vai_e_volta():
    x = (np.sin(np.arange(8000) / 7) * 9000).astype("<i2")
    y = np.frombuffer(cp.de_ulaw(cp.para_ulaw(x.tobytes())), "<i2")
    assert np.abs(x.astype(int) - y).max() <= 260
    assert cp.para_ulaw(b"\0\0\0\0") == b"\xff\xff"


def test_so_entra_com_a_chave(portao):
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            assert c.dentro and (await c.pedir("inicio"))["ok"]
        for _ in range(6):
            async with Cel(portao, ap, chave=b"x" * 32) as c:
                assert not c.dentro
        with pytest.raises(aiohttp.WSServerHandshakeError) as e:      # errou demais: espera
            async with Cel(portao, ap):
                pass
        assert e.value.status == 429
        async with Cel(portao, ap, **{"CF-Connecting-IP": "9.9.9.9"}) as c:   # o dono, em outra rede, continua entrando
            assert c.dentro
        with pytest.raises(aiohttp.WSServerHandshakeError) as e:
            async with Cel(portao, ap, Origin="https://golpe.com", **{"CF-Connecting-IP": "9.9.9.8"}):
                pass
        assert e.value.status == 403
    rodar(t())


def test_codigo_de_parear_vence_e_nao_repete(portao, monkeypatch):
    velho = cp.novo_aparelho()
    novo = cp.novo_aparelho()
    assert not cp.aparelho(velho["id"]) and cp.aparelho(novo["id"])
    monkeypatch.setattr(cp, "PAREAR_VALE", -1)
    assert not cp.aparelho(novo["id"])
    r = portao.acao({"acao": "parear"})
    assert r["link"].startswith("jarvisilha://parear?i=") and "<svg" in r["qr"]


def test_tarefa_ao_vivo_foto_e_repeticao(portao):
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            cam = (await c.pedir("subir", nome="../../foto da loja.jpg"))["d"]["caminho"]
            base = f"http://127.0.0.1:{portao.porta}"
            r = await (await c.s.post(base + cam, data=b"\xff\xd8foto")).json()
            assert r["ok"] and ".." not in r["arquivo"] and "/" not in r["arquivo"]
            assert (await c.s.post(base + cam, data=b"de novo")).status == 404     # bilhete vale uma vez
            um = await c.pedir("nova", texto="faz um site dessa loja", quem="claude_code", anexos=[r["arquivo"]], unico="abc")
            dois = await c.pedir("nova", texto="faz um site dessa loja", quem="claude_code", anexos=[r["arquivo"]], unico="abc")
            assert um["ok"] and um["d"]["id"] == dois["d"]["id"] and len(fila.listar()) == 1
            assert fila.pegar(um["d"]["id"])["origem"] == "celular"
            await c.ate(lambda e: e.get("e") == "tarefa" and e["d"]["id"] == um["d"]["id"])
            assert not (await c.pedir("nova", texto="x", anexos=["../nucleo.token"]))["ok"]
            assert (await c.pedir("tarefa", id=um["d"]["id"]))["d"]["anexos"] == [r["arquivo"]]
            assert (await c.pedir("parar_tudo"))["ok"]
    rodar(t())


def test_senha_so_com_digital(portao):
    ap = cp.novo_aparelho()
    l = cofre.guardar("exemplo.com", "eu", "segredo-123")
    t_ = fila.criar("entra no site", quem="pc")
    a = gerente._pedir(t_["id"], "senha", "Usar a senha de exemplo.com?")
    b = gerente._pedir(t_["id"], "pagar", "Pagar R$ 10?")

    async def t():
        async with Cel(portao, ap) as c:
            ini = (await c.pedir("inicio"))["d"]
            assert {x["tipo"] for x in ini["aprovacoes"]} == {"senha", "pagar"}
            assert "digital" in (await c.pedir("aprovar", id=a["id"], sim=True))["erro"]
            assert fila.aprovacao(a["id"])["estado"] == "pendente"
            assert (await c.pedir("aprovar", id=a["id"], sim=True, digital=True, sempre=True))["ok"]
            assert fila.aprovacao(a["id"])["resposta"] == "sempre"
            assert (await c.pedir("aprovar", id=b["id"], sim=True, digital=True, sempre=True))["ok"]
            assert fila.aprovacao(b["id"])["resposta"] != "sempre"          # pagar nunca vira regra
            assert not (await c.pedir("cofre", acao="nivel", id=l["id"], nivel="regra"))["ok"]
            v = await c.pedir("cofre")
            assert "segredo-123" not in json.dumps(v) and v["d"]["logins"][0]["usuario"] == "eu"
            for x in ("guardar", "apagar"):
                assert not (await c.pedir("cofre", acao=x, id=l["id"]))["ok"]
            assert not (await c.pedir("pc_acao", acao="digitar", valor="x"))["ok"]
    rodar(t())


def test_entrega_e_previa_por_bilhete(portao, pasta, tmp_path):
    site = tmp_path / "site"
    (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text("<h1>oi</h1>")
    (site / "assets" / "a.css").write_text("a{}")
    (tmp_path / "segredo.txt").write_text("não")
    (pasta / "entregas").mkdir()
    t_ = fila.criar("site", quem="claude_code")
    (pasta / "entregas" / f"{t_['id']}.zip").write_bytes(b"PK")
    fila.mudar(t_["id"], estado="pronta", titulo="Site", entrega={"zip": "x", "previa": "x", "previa_dir": str(site), "links": []})
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            base = f"http://127.0.0.1:{portao.porta}"
            z = (await c.pedir("arquivo", tarefa=t_["id"], o="zip"))["d"]
            assert await (await c.s.get(base + z["caminho"])).read() == b"PK"
            v = (await c.pedir("arquivo", tarefa=t_["id"], o="previa"))["d"]["caminho"]
            async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as nav:
                assert "oi" in await (await nav.get(base + v)).text()
                assert (await nav.get(base + "/assets/a.css")).status == 200       # caminho da raiz, pelo cookie
                assert (await nav.get(base + v + "..%2fsegredo.txt")).status == 404
            async with aiohttp.ClientSession() as fora:
                assert (await fora.get(base + "/assets/a.css")).status == 404
                assert (await fora.get(base + "/v/errado/")).status == 404
                for r in ("/estado", "/app/index.html", "/cofre", "/api/estado"):
                    assert (await fora.get(base + r)).status == 404
            for b in portao.bilhetes.values():
                b["ate"] = 0
            assert (await c.s.get(base + z["caminho"])).status == 404
    rodar(t())


def test_tirar_o_celular_derruba(portao):
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            assert (await c.pedir("inicio"))["ok"]
            assert portao.situacao()["aparelhos"][0]["online"]
            await asyncio.to_thread(portao.acao, {"acao": "tirar", "id": ap["id"]})
            assert (await c.ws.receive(timeout=5)).type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSING)
        async with Cel(portao, ap) as c:
            assert not c.dentro
    rodar(t())


# ---------------- voz ----------------
@pytest.fixture
def ilha_voz(portao, monkeypatch):
    """A ilha de verdade no HTTP; só o cérebro é de mentira."""
    import cerebros
    visto = {}

    def conversar(estado, ativas, texto="", microfone=None, ao_audio=None, ao_texto=None, ao_falar=None, parar=None, tocar=True, **_):
        visto["tocar"] = tocar
        if microfone:
            microfone.acabou.wait(20)
            if not microfone.wav:
                import aovivo
                raise aovivo.SemFala()
            visto["bytes"] = len(microfone.wav)
        ao_texto("eu", "oi")
        ao_falar("Olá")
        for _i in range(visto.get("pedacos", 3)):
            if parar.is_set():
                visto["parou"] = True
                break
            ao_audio(b"\x10\x20" * 2400)
            time.sleep(0.02)
        return {"ouvi": texto or "oi", "resposta": "Olá!", "humor": "feliz", "modelo": "x", "tocou": True}
    monkeypatch.setattr(cerebros, "conversar", conversar)
    monkeypatch.setattr(servidor, "ilha", lambda *a, **k: None)
    monkeypatch.setattr(servidor, "_guardar_conversa", lambda r, o: visto.update(origem=o))
    monkeypatch.setattr(servidor, "_ativas", set)
    monkeypatch.setattr(servidor, "PENDENTES", [])
    s = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Tratador)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(cp, "ILHA", f"http://127.0.0.1:{s.server_address[1]}")
    yield visto
    s.shutdown()


def test_voz_vai_e_volta(portao, ilha_voz):
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            await c.ws.send_json({"t": "voz", "a": "comecar", "s": 7})
            for _ in range(10):
                await c.ws.send_bytes(b"\x01\x07" + b"\x80" * 1600)
            await c.ws.send_bytes(b"\x01\x06" + b"\x80" * 1600)          # sobra de outra fala: ignorada
            await c.ws.send_json({"t": "voz", "a": "fim"})
            await c.ate(lambda e: e.get("e") == "fim")
            sons = [e["bin"] for e in c.eventos if "bin" in e]
            assert len(sons) == 3 and all(s[:2] == b"\x02\x07" and len(s) == 2402 for s in sons)
            assert any(e.get("e") == "legenda" and e["texto"] == "oi" for e in c.eventos)
            assert any(e.get("e") == "resposta" for e in c.eventos)
            assert ilha_voz["bytes"] == 44 + 10 * 3200 and ilha_voz["origem"] == "celular" and ilha_voz["tocar"] is False
    rodar(t())


def test_interromper_e_falar_de_novo(portao, ilha_voz):
    ilha_voz["pedacos"] = 400
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            await c.ws.send_json({"t": "voz", "a": "comecar", "texto": "conta uma história", "s": 1})
            await c.ate(lambda e: "bin" in e)
            ilha_voz["pedacos"] = 2
            await c.ws.send_json({"t": "voz", "a": "comecar", "texto": "para", "s": 2})
            await c.ate(lambda e: e.get("e") == "fim" and e.get("s") == 2)
            assert ilha_voz["parou"]
    rodar(t())


def test_voz_com_a_ilha_fechada_avisa(portao):
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            await c.ws.send_json({"t": "voz", "a": "comecar", "texto": "oi", "s": 1})
            await c.ate(lambda e: e.get("e") == "erro")
            assert (await c.pedir("nova", texto="oi", quem="pc"))["ok"]
    rodar(t())


# ---------------- túnel ----------------
CHAVE = bytes(range(32))
VETOR = ("AAAAAAAAAAAAAAAABdogmgte4dGGHiAdsiS0Kz08H5QAXb4UWVlIH7qFT37107E5bn4a-IAntMjx3oNLsq0b8mcUR7BGjObD5gOr5JnhKv0Gu5em")
CANAL = "jie0214f772ab415d78514d0c1ac4f21eef898e06f"


def test_endereco_cifrado():
    # o mesmo vetor é conferido no app (Kotlin): celular/app/src/test
    t = tunel.cifrar(CHAVE, "https://um-dois.trycloudflare.com", 1700000000, bytes(12))
    assert t == VETOR and tunel.canal(CHAVE) == CANAL
    assert tunel.decifrar(CHAVE, t)["u"] == "https://um-dois.trycloudflare.com"
    with pytest.raises(Exception):
        tunel.decifrar(b"y" * 32, t)


def test_tunel_religa_e_publica(pasta, monkeypatch):
    import sys
    falso = pasta / "falso.py"
    falso.write_text("import sys,time\nprint('INF |  https://a-b.trycloudflare.com  |',file=sys.stderr)\n"
                     "print('INF Registered tunnel connection',file=sys.stderr,flush=True)\ntime.sleep(1)\n")
    real = tunel.subprocess.Popen
    monkeypatch.setattr(tunel.subprocess, "Popen", lambda c, **k: real([sys.executable, str(falso)], **k))
    monkeypatch.setattr(tunel, "achar_exe", lambda: falso)
    monkeypatch.setattr(tunel, "nome_existe", lambda u: True)
    saiu = []
    monkeypatch.setattr(tunel, "publicar", lambda k, u: saiu.append(u) or True)
    t = tunel.Tunel(1, lambda: [CHAVE])
    t.ligar()
    fim = time.time() + 25
    while len(saiu) < 2 and time.time() < fim:
        time.sleep(0.2)
    t.desligar()
    assert saiu[:2] == ["https://a-b.trycloudflare.com"] * 2 and t.estado == "desligado"


def test_so_mostra_o_endereco_quando_ele_existe(monkeypatch):
    t, perguntas = tunel.Tunel(1, lambda: []), []
    monkeypatch.setattr(t._parar, "wait", lambda s: perguntas.append(s) and False)
    respostas = iter([False, False, True])
    monkeypatch.setattr(tunel, "nome_existe", lambda u: next(respostas))
    t._esperar_nome("https://a-b.trycloudflare.com")
    assert perguntas == [0.7, 0.7, 1.5]                         # duas vezes "ainda não", depois a folga
    perguntas.clear()
    monkeypatch.setattr(tunel, "nome_existe", lambda u: (_ for _ in ()).throw(OSError("bloqueado")))
    t._esperar_nome("https://a-b.trycloudflare.com")
    assert perguntas == [5]                                     # consulta bloqueada não prende o celular


def test_comecar_conversa_nao_espera_o_whatsapp(monkeypatch):
    import conexoes
    monkeypatch.setattr(conexoes, "whatsapp_estado", lambda: pytest.fail("custa 2 s com o WhatsApp desligado"))
    servidor._ativas()


# ---------------- 2.0: o PC manda no celular e o celular manda no PC ----------------
def test_comando_no_celular_e_foto_fica_no_pc(portao, monkeypatch, tmp_path):
    import celular_mao
    monkeypatch.setattr(celular_mao, "PASTA_FOTOS", tmp_path / "fotos")
    with pytest.raises(RuntimeError, match="não está ligado"):
        celular_mao.fazer({"acao": "lanterna"})
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            with pytest.raises(RuntimeError, match="antigo"):
                await asyncio.to_thread(celular_mao.fazer, {"acao": "bateria"})
            await c.ws.send_json({"t": "sobre", "bateria": 80, "versao": "2.0", "permissoes": {"camera": True}})
            await c.pedir("conversa")
            assert portao.situacao()["aparelhos"][0]["sobre"]["bateria"] == 80
            f = asyncio.create_task(asyncio.to_thread(celular_mao.fazer, {"acao": "lanterna", "valor": "nao"}))
            m = await c.ate(lambda e: e.get("t") == "comando")
            assert m["acao"] == "lanterna" and m["ligar"] is False
            await c.ws.send_json({"t": "feito", "i": m["i"], "ok": True, "texto": "Lanterna desligada."})
            assert await f == "Lanterna desligada."
            c.eventos.clear()
            f = asyncio.create_task(asyncio.to_thread(celular_mao.foto))
            m = await c.ate(lambda e: e.get("t") == "comando")
            await c.ws.send_bytes(b"\x04" + m["i"].to_bytes(2, "big") + b"\xff\xd8foto")
            await c.ws.send_json({"t": "feito", "i": m["i"], "ok": True, "texto": ""})
            b, arq = await f
            assert b == b"\xff\xd8foto" and arq.read_bytes() == b and arq.parent == tmp_path / "fotos"
    rodar(t())


def test_ligar_e_mandar_so_com_o_sim(portao):
    import celular_mao
    for a in ({"acao": "ligar", "alvo": "Mãe"}, {"acao": "whatsapp", "alvo": "Mãe", "texto": "oi"}, {"acao": "responder", "alvo": "Mãe", "texto": "oi"}):
        with pytest.raises(PermissionError):
            celular_mao.montar(a)
        assert celular_mao.montar({**a, "conferir": True})["conferir"] is True
        assert celular_mao.montar({**a, "confirmado": True})["conferir"] is False
    assert celular_mao.montar({"acao": "despertador", "valor": "6h30"}) == {"acao": "despertador", "hora": 6, "minuto": 30, "texto": ""}
    with pytest.raises(ValueError):
        celular_mao.montar({"acao": "mandar_link", "alvo": "javascript:alert(1)"})


def test_mexer_no_pc_e_webcam_pedem_a_digital(portao, monkeypatch):
    import maos
    feito = []

    class S:
        def mouse(self, x, y): feito.append((x, y))
        def botao(self, q, b): feito.append((q, b))
        def roda(self, v): feito.append(("roda", v))
        def teclas(self, e): feito.append(("teclas", len(e)))
    monkeypatch.setattr(maos, "_sis", S())
    monkeypatch.setattr(cp, "MONITOR", lambda tela="": (0, 0, 1001, 501))
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            await c.ws.send_json({"t": "mao", "a": "clicar", "x": 0.5, "y": 0.5})
            await c.ate(lambda e: e.get("t") == "trancou")
            c.eventos.clear()
            await c.ws.send_json({"t": "vivo", "on": True, "fonte": "camera"})
            await c.ate(lambda e: e.get("t") == "trancou")
            assert not feito and not (await c.pedir("liberar"))["ok"]
            assert (await c.pedir("liberar", digital=True))["ok"]
            for g in ({"a": "clicar", "x": 0.5, "y": 0.5}, {"a": "clicar", "botao": "dir", "x": 2, "y": -1}, {"a": "rolar", "v": 3}, {"a": "texto", "texto": "oi"}):
                await c.ws.send_json({"t": "mao", **g})
            await c.pedir("mao", soltar=True)
            await c.ws.send_json({"t": "mao", "a": "clicar", "x": 0.1, "y": 0.1})
            c.eventos.clear()
            await c.ate(lambda e: e.get("t") == "trancou")
            await asyncio.sleep(0.2)
            assert feito == [(500, 250), ("esq", True), ("esq", False), (1000, 0), ("dir", True), ("dir", False), ("roda", -3), ("teclas", 4)]
    rodar(t())


def test_quadro_novo_so_depois_do_confirmado(portao, monkeypatch):
    n = []
    monkeypatch.setattr(cp.Vivo, "_quadro", lambda self: n.append(1) or b"\xff\xd8" + bytes([len(n)]))
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            await c.ws.send_json({"t": "vivo", "on": True, "fonte": "tela"})
            q = await c.ate(lambda e: "bin" in e)
            assert q["bin"][:2] == b"\x05\x01"
            await asyncio.sleep(0.5)
            assert len(n) == 1                       # sem confirmar, não junta atraso
            c.eventos.clear()
            await c.ws.send_json({"t": "vivo", "ok": 1})
            assert (await c.ate(lambda e: "bin" in e))["bin"][1] == 2
            await c.ws.send_json({"t": "vivo", "on": False})
            await c.pedir("conversa")
            assert next(iter(portao.clientes)).vivo is None
    rodar(t())


def test_microfone_que_nao_mandou_nada_libera_e_conta_por_que(portao, ilha_voz, pasta):
    import registro
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            await c.ws.send_json({"t": "voz", "a": "comecar", "s": 1})
            await c.ws.send_json({"t": "diag", "fonte": "", "quadros": 0, "erro": "nenhuma fonte abriu"})
            await c.ws.send_json({"t": "voz", "a": "fim"})
            assert (await c.ate(lambda e: e.get("e") == "vazio"))
            await c.ate(lambda e: e.get("e") == "fim")
    rodar(t())
    assert [l for l in registro.ultimos(5) if l["tipo"] == "voz_celular"][0]["aparelho"]["erro"] == "nenhuma fonte abriu"


def test_ocupado_nao_prende_o_celular(portao, ilha_voz):
    """O PC estava no meio de outra conversa: o celular passa na frente, sem esperar."""
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            t0 = time.time()
            await c.ws.send_json({"t": "voz", "a": "comecar", "texto": "oi", "s": 1})
            await c.ate(lambda e: e.get("e") == "resposta", 5)
            await c.ate(lambda e: e.get("e") == "fim", 3)
            assert time.time() - t0 < 3
    with servidor.vez.abrir("pc") as presa:
        rodar(t())
        assert not presa.viva


def test_pagina_de_baixar_o_app_nao_tem_segredo(portao, tmp_path, monkeypatch):
    """O QR do PC abre esta página no celular: ela entrega só os dois APKs e nunca mostra a chave."""
    monkeypatch.setattr(cp.Portao, "app_pronto", staticmethod(lambda nome=cp.APKS[0]: (tmp_path / nome) if nome in cp.APKS and (tmp_path / nome).is_file() else None))
    (tmp_path / cp.APKS[0]).write_bytes(b"PK-app")
    ap = cp.novo_aparelho()

    async def t():
        base = f"http://127.0.0.1:{portao.porta}"
        async with aiohttp.ClientSession() as s:
            async with s.get(base + "/baixar") as r:
                pagina = await r.text()
                assert r.status == 200 and ap["chave"] not in pagina and cp.APKS[0] in pagina
            async with s.get(f"{base}/baixar/{cp.APKS[0]}") as r:
                assert r.status == 200 and await r.read() == b"PK-app"
            for ruim in (cp.APKS[1], "estado.json", "..%2Fservidor.py"):
                async with s.get(f"{base}/baixar/{ruim}") as r:
                    assert r.status == 404
    rodar(t())


def test_chave_copiada_so_pega_chave(monkeypatch):
    avisos = []
    monkeypatch.setattr(servidor, "publicar", lambda t, d: avisos.append((t, d)))
    monkeypatch.setattr(servidor, "CHAVE_COPIADA", "")
    chave = "AIza" + "x" * 35
    assert not servidor.chave_copiada("minha senha") and not servidor.chave_copiada("") and not servidor.chave_copiada("veja " + chave)
    assert servidor.chave_copiada(f" {chave}\n") and not servidor.chave_copiada(chave)
    assert avisos == [("chave_copiada", {})]


A_, B_ = ({"id": "A", "x": 0, "y": 0, "w": 200, "h": 100, "principal": True}, {"id": "B", "x": 200, "y": 0, "w": 400, "h": 300, "principal": False})


def test_escolher_o_monitor_e_trocar_sem_parar(portao, monkeypatch):
    """O celular escolhe o monitor, o dedo mexe naquele, e se tirarem da tomada volta sozinho para o principal."""
    import cv2
    import maos
    import numpy as np
    import telas
    ligados, foi = [A_, B_], []
    monkeypatch.setattr(telas, "LER", lambda: [dict(m) for m in ligados])
    monkeypatch.setattr(telas, "foto", lambda m: np.random.randint(0, 255, (m["h"], m["w"], 3), np.uint8))
    monkeypatch.setattr(maos, "_sis", type("S", (), {"mouse": lambda s, x, y: foi.append((x, y))})())
    ap = cp.novo_aparelho()

    def tamanho(b):
        h, w = cv2.imdecode(np.frombuffer(b[2:], np.uint8), 1).shape[:2]
        return w, h

    async def t():
        async with Cel(portao, ap) as c:
            async def quadro():
                c.eventos.clear()
                await c.ws.send_json({"t": "vivo", "ok": next(iter(portao.clientes)).vivo.n})
                return tamanho((await c.ate(lambda e: "bin" in e))["bin"])
            assert [m["id"] for m in (await c.pedir("pc"))["d"]["telas"]["lista"]] == ["A", "B"]
            await c.ws.send_json({"t": "vivo", "on": True, "fonte": "tela", "tela": ""})
            assert tamanho((await c.ate(lambda e: "bin" in e))["bin"]) == (200, 100)
            await c.ws.send_json({"t": "vivo", "trocar": "B"})
            assert (await c.ate(lambda e: e.get("e") == "telas" and e["d"]["atual"] == "B"))
            await quadro()                                    # pode ser o que já estava a caminho
            assert await quadro() == (400, 300)
            await c.pedir("liberar", digital=True)
            await c.ws.send_json({"t": "mao", "a": "mover", "x": 0, "y": 1})
            await c.pedir("mao")
            await asyncio.sleep(0.1)
            assert foi == [(200, 299)]
            await c.ws.send_json({"t": "vivo", "trocar": "todas"})
            await c.ate(lambda e: e.get("e") == "telas" and e["d"]["atual"] == "todas")
            await quadro()
            assert await quadro() == (600, 300)
            await c.ws.send_json({"t": "vivo", "trocar": "B"})
            await c.ate(lambda e: e.get("e") == "telas" and e["d"]["atual"] == "B")
            c.eventos.clear()
            ligados.pop()
            await c.ate(lambda e: e.get("e") == "telas" and "mudou" in e["d"] and e["d"]["atual"] == "A", 8)
            await quadro()
            assert await quadro() == (200, 100)
    rodar(t())


def test_tela_de_verdade_deste_pc(portao):
    """Sem nada falso: cada monitor ligado neste PC chega inteiro pelo portão."""
    import cv2
    import numpy as np
    import telas
    try:
        ms = telas.listar()
        telas.foto(ms[0])
    except Exception:  # noqa: BLE001 — máquina sem tela (servidor de testes)
        pytest.skip("sem monitor")
    ap = cp.novo_aparelho()

    async def t():
        async with Cel(portao, ap) as c:
            for m in ms:
                c.eventos.clear()
                await c.ws.send_json({"t": "vivo", "on": True, "fonte": "tela", "tela": m["id"]})
                h, w = cv2.imdecode(np.frombuffer((await c.ate(lambda e: "bin" in e, 8))["bin"][2:], np.uint8), 1).shape[:2]
                assert abs(w / h - m["w"] / m["h"]) < 0.02
    rodar(t())

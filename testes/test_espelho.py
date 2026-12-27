"""A tela do celular no PC: imagem pelo app e pela Depuração sem fio, toque, teclado, pareamento e o caminho até a janela."""
import asyncio
import threading
import time
import urllib.request

import cv2
import numpy as np
import pytest

import adb
import celular_mao
import celular_portao as cp
import espelho
import nucleo
import nucleo_cliente
import rapido
import servidor
from test_celular import Cel, portao, rodar  # noqa: F401

JPG = cv2.imencode(".jpg", np.full((80, 40, 3), 120, np.uint8))[1].tobytes()


class Adb:
    """Um ADB de mentira que se comporta como o do Google: anota o que pediram e responde no formato dele."""

    def __init__(self):
        self.pedidos, self.ditos, self.pareou = [], [], False
        self.servicos, self.tela, self.dump = "", np.full((234, 108, 3), 200, np.uint8), ""
        self.servico_atual = "com.outro/com.outro.Leitor"

    def rodar(self, args, espera=15, entrada=None):
        self.pedidos.append(args)
        j, out = " ".join(args), ""
        if args[:2] == ["devices", "-l"]:
            out = "List of devices attached\n" + ("adb-R5-x._adb-tls-connect._tcp device product:dm1q model:SM_S911B device:dm1q\n" if self.pareou else "")
        elif args[:2] == ["mdns", "services"]:
            out = "List of discovered mdns services\n" + self.servicos
        elif args[0] == "pair":
            self.pareou = args[2] in ("482913", self.senha if hasattr(self, "senha") else "")
            out = "Successfully paired to " + args[1] if self.pareou else "Failed: Wrong password"
        elif "screencap" in j:
            return 0, b"aviso qualquer\n" + cv2.imencode(".png", self.tela)[1].tobytes(), b""
        elif "wm size" in j:
            out = "Physical size: 1440x3088\nOverride size: 1080x2340\n"
        elif "uiautomator" in j:
            out = self.dump
        elif "dumpsys package" in j:
            out = "Package [app.jarvis.ilha] (1):\n  app.jarvis.ilha/.Dedos\n"
        elif "settings get" in j:
            out = self.servico_atual + "\n"
        elif "install" in j:
            out = "Performing Streamed Install\nSuccess"
        return 0, out.encode(), b""


@pytest.fixture
def fone(pasta, monkeypatch):
    f = Adb()
    monkeypatch.setattr(adb, "PASTA", pasta)
    monkeypatch.setattr(adb, "RODAR", f.rodar)
    monkeypatch.setattr(adb, "DIZER", lambda s, l: f.ditos.append(l))
    monkeypatch.setattr(adb, "_memo", {"t": 0.0, "v": None})
    monkeypatch.setattr(adb, "baixar_exe", lambda: None)
    return f


def ligar(f):
    f.pareou = True
    adb._ligou(True)


def espera(cond, t=5):
    fim = time.time() + t
    while time.time() < fim:
        if cond():
            return True
        time.sleep(0.02)
    return False


# ---------- Depuração sem fio ----------
def test_sem_ligar_nao_procuro_ninguem(fone):
    fone.pareou = True
    assert adb.aparelho() is None and fone.pedidos == []        # quem nunca ligou isso não ganha um programa rodando à toa
    adb._ligou(True)
    assert adb.aparelho()["modelo"] == "SM S911B"
    adb.desligar()
    assert adb.aparelho() is None


def test_parear_pelo_qr_e_pelo_codigo(fone):
    q = adb.qr()
    assert q["texto"] == f"WIFI:T:ADB;S:{q['nome']};P:{q['senha']};;" and q["nome"] != adb.qr()["nome"]
    fone.senha = q["senha"]
    fone.servicos = "outro-qr\t_adb-tls-pairing._tcp\t192.168.0.9:41000\n" + f"{q['nome']}\t_adb-tls-pairing._tcp\t192.168.0.7:37123\n"
    assert adb.esperar_qr(q, threading.Event(), 3)["sem_fio"]
    assert ["pair", "192.168.0.7:37123", q["senha"]] in fone.pedidos          # só quem leu ESTE QR
    fone.pareou = False
    adb._memo.update(t=0.0)
    with pytest.raises(RuntimeError, match="não aceitou"):
        adb.parear_codigo("111 111")
    assert adb.parear_codigo("482 913")["modelo"] == "SM S911B"
    for ruim in ("48291", "", "rm -rf"):
        with pytest.raises(ValueError):
            adb.parear_codigo(ruim)
    with pytest.raises(ValueError):
        adb.parear_codigo("482913", "golpe.com:99; reboot")


def test_o_que_ele_digita_nunca_vira_comando(fone):
    adb.texto("s", "it's $(reboot); `x` 100%sim ação\nfim")
    assert fone.ditos == ["input text 'it'\\''s%s$(reboot);%s`x`%s100%'", "input text 'sim%sacao'", "input keyevent 66", "input text 'fim'"]
    with pytest.raises(ValueError):
        adb.entre_aspas("quebra\nreboot")
    with pytest.raises(ValueError):
        adb.tecla("s", "66; reboot")


def test_ler_e_tocar_pelo_nome(fone):
    fone.dump = ('UI hierchary dumped to: /dev/tty\n<?xml version="1.0"?><hierarchy><node text="Enviar para todos" package="com.whatsapp" clickable="true" bounds="[0,0][100,50]"/>'
                 '<node text="Enviar" package="com.whatsapp" clickable="true" bounds="[900,2000][1000,2100]"/><node text="segredo" password="true" class="android.widget.EditText" bounds="[0,60][9,70]"/></hierarchy>')
    assert adb.tocar_em("s", "enviar") == "Toquei em “Enviar”." and fone.ditos == ["input tap 950 2050"]
    t = adb.ler_tela("s")
    assert "Enviar para todos [botão]" in t and "com.whatsapp" in t and "segredo" not in t
    with pytest.raises(ValueError, match="Na tela tem"):
        adb.tocar_em("s", "pagar boleto")
    fone.dump = '<!DOCTYPE x [<!ENTITY a "b">]><hierarchy></hierarchy>'
    with pytest.raises(RuntimeError):
        adb.itens("s")


def test_liberar_sem_cabo_nao_desliga_os_outros_apps(fone):
    feito = adb.preparar("s")
    assert "mexer na tela" in feito
    posto = next(p for p in fone.pedidos if "enabled_accessibility_services" in p and "put" in p)
    assert posto[-1] == "com.outro/com.outro.Leitor:app.jarvis.ilha/app.jarvis.ilha.Dedos"
    assert all("app.jarvis.ilha" in " ".join(p) for p in fone.pedidos if "grant" in p or "appops" in p)


# ---------- pelo app ----------
def ligado(p):
    return asyncio.to_thread(espera, lambda: any(c.sobre for c in p.clientes))


def test_tela_pelo_app_vai_e_para_quando_ninguem_olha(portao, fone):  # noqa: F811
    async def f():
        async with Cel(portao, cp.novo_aparelho()) as c:
            await c.ws.send_json({"t": "sobre", "versao": "3.4", "bateria": 80, "permissoes": {"tela": True}})
            assert await ligado(portao)
            vistos, parar = [], threading.Event()

            def olhar():
                g = portao.espelho.quadros()
                for j in g:
                    if j:
                        vistos.append(j)
                    if parar.is_set():
                        break
                g.close()
            t = threading.Thread(target=olhar)
            t.start()
            m = await c.ws.receive_json(timeout=5)
            assert m == {"t": "espelho", "on": True, "largura": 720}
            await c.ws.send_json({"t": "espelho", "e": "aovivo", "w": 1080, "h": 2340})
            await c.ws.send_bytes(bytes([6, 7]) + JPG)
            assert await c.ws.receive_json(timeout=5) == {"t": "espelho", "ok": 7}
            assert await asyncio.to_thread(espera, lambda: vistos == [JPG])
            s = portao.espelho.situacao()
            assert (s["estado"], s["fonte"], s["controle"], s["w"]) == ("aovivo", "app", "app", 1080)
            # o mouse do PC
            await asyncio.to_thread(portao.acao, {"acao": "dedo", "d": {"a": "tocar", "x": .5, "y": 1.7, "lixo": 1}})
            assert await c.ws.receive_json(timeout=5) == {"a": "tocar", "x": .5, "y": 1.0, "t": "dedo"}
            await asyncio.to_thread(portao.acao, {"acao": "dedo", "d": {"a": "texto", "texto": "olá"}})
            assert (await c.ws.receive_json(timeout=5))["texto"] == "olá"
            with pytest.raises(ValueError):
                portao.acao({"acao": "dedo", "d": {"a": "apagar_tudo"}})
            await c.ws.send_json({"t": "espelho", "e": "naodeu", "texto": "Toque antes no campo"})
            assert await asyncio.to_thread(espera, lambda: portao.espelho.situacao()["recado"] == "Toque antes no campo")
            parar.set()
            assert await c.ws.receive_json(timeout=5) == {"t": "espelho", "on": False}
            await asyncio.to_thread(t.join, 5)
            assert portao.espelho.estado == "desligado"
            await c.ws.send_bytes(bytes([6, 8]) + JPG)               # quadro atrasado: manda parar, não guarda
            assert await c.ws.receive_json(timeout=5) == {"t": "espelho", "on": False}
            assert portao.espelho.jpg == b""
    rodar(f())


def test_ele_disse_nao_ou_a_ligacao_caiu(portao, fone):  # noqa: F811
    async def f():
        g = portao.espelho.quadros()
        puxa = lambda: next(g)  # noqa: E731
        ap = cp.novo_aparelho()
        async with Cel(portao, ap) as c:
            await c.ws.send_json({"t": "sobre", "permissoes": {"tela": False}})
            assert await ligado(portao)
            await asyncio.to_thread(puxa)
            assert (await c.ws.receive_json(timeout=5))["on"] is True
            await c.ws.send_json({"t": "espelho", "e": "negou"})
            assert await asyncio.to_thread(espera, lambda: portao.espelho.estado == "negou")
            with pytest.raises(PermissionError, match="falta liberar o toque"):
                portao.espelho.dedo({"a": "tocar", "x": 0, "y": 0})
        assert await asyncio.to_thread(espera, lambda: portao.espelho.estado == "sem")
        async with Cel(portao, ap) as c:             # voltou: peço de novo sozinho
            await c.ws.send_json({"t": "sobre", "permissoes": {"tela": False}})
            assert (await c.ws.receive_json(timeout=5)) == {"t": "espelho", "on": True, "largura": 720}
        await asyncio.to_thread(g.close)
    rodar(f())


# ---------- pelo Wi-Fi ----------
def test_tela_e_toque_pela_depuracao_sem_fio(portao, fone):  # noqa: F811
    ligar(fone)
    e, g = portao.espelho, portao.espelho.quadros()
    j = next(x for x in g if x)
    assert cv2.imdecode(np.frombuffer(j, np.uint8), 1).shape == (234, 108, 3)
    assert e.situacao()["fonte"] == "wifi" and e.controle() == "wifi"
    e.dedo({"a": "tocar", "x": 1, "y": .5})
    e.dedo({"a": "arrastar", "pontos": [[0, 0], [.5, .5], [1, 1]], "ms": 200})
    e.dedo({"a": "tecla", "tecla": "voltar"})
    assert portao.acao({"acao": "espelhar"})["estado"] == "aovivo"
    e.dedo({"a": "texto", "texto": "oi"})
    assert fone.ditos == ["input tap 107 116", "input swipe 0 0 107 233 200", "input keyevent 4", "input text 'oi'"]
    portao.acao({"acao": "espelhar", "fechar": True})       # fechou a janela: para na hora, sem esperar a ligação cair
    assert list(g) in ([], [b""]) and e.estado == "desligado"


def test_ordens_de_sempre_pelo_wifi_quando_o_app_nao_alcanca(portao, fone, monkeypatch, tmp_path):  # noqa: F811
    ligar(fone)
    fone.dump = '<hierarchy><node text="Curtir" package="a" bounds="[0,0][10,10]"/></hierarchy>'
    monkeypatch.setattr(celular_mao, "PASTA_FOTOS", tmp_path)
    assert celular_mao.fazer({"acao": "tocar", "alvo": "curtir"}) == "Toquei em “Curtir”."
    assert celular_mao.fazer({"acao": "rolar", "valor": "baixo"}) == "Rolei para baixo."
    assert fone.ditos == ["input tap 5 5", "input swipe 540 1684 540 819 260"]
    b, arq = celular_mao.foto(tela=True)
    assert b[:2] == b"\xff\xd8" and arq.is_file()
    with pytest.raises(RuntimeError, match="não está ligado a mim"):
        celular_mao.fazer({"acao": "lanterna"})        # isso só o app faz


def test_ligar_sem_cabo_pela_tela(portao, fone):  # noqa: F811
    r = portao.acao({"acao": "sem_fio", "o": "qr"})
    assert "<svg" in r["qr"] and portao.acao({"acao": "sem_fio"})["par"]["estado"] == "esperando"
    portao.acao({"acao": "sem_fio", "o": "parar"})
    assert portao.acao({"acao": "sem_fio", "o": "codigo", "codigo": "482913", "endereco": "192.168.0.7:37000"})["modelo"] == "SM S911B"
    assert "câmera" in " ".join(portao.acao({"acao": "sem_fio", "o": "liberar"})["feito"])
    assert portao.acao({"acao": "sem_fio"})["wifi"] == {"modelo": "SM S911B"}
    portao.acao({"acao": "sem_fio", "o": "desligar"})
    with pytest.raises(RuntimeError, match="não está ligado"):
        portao.acao({"acao": "sem_fio", "o": "liberar"})


def test_imagem_chega_ate_a_janela(portao, fone, monkeypatch):  # noqa: F811
    """Núcleo e ilha de verdade: o mesmo endereço que a janela usa, e ela fechar faz o celular parar."""
    from http.server import ThreadingHTTPServer
    ligar(fone)
    monkeypatch.setattr(nucleo, "CELULAR", portao)
    n = ThreadingHTTPServer(("127.0.0.1", 0), nucleo.Tratador)
    i = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Tratador if hasattr(servidor, "Tratador") else servidor.Handler)
    for s in (n, i):
        s.daemon_threads = True
        threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(nucleo_cliente, "URL", f"http://127.0.0.1:{n.server_port}")
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(f"http://127.0.0.1:{n.server_port}/celular/espelho.mjpg", timeout=5)      # sem o token
    r = urllib.request.urlopen(f"http://127.0.0.1:{i.server_port}/api/espelho.mjpg", timeout=10)
    assert r.headers["Content-Type"].endswith("boundary=quadro")
    b = b""
    while b.count(b"--quadro") < 2:
        b += r.read1(65536)
    assert b"\xff\xd8" in b and portao.espelho.olhando == 1
    r.close()
    assert espera(lambda: portao.espelho.olhando == 0, 12)
    for s in (n, i):
        s.shutdown()


def test_por_voz(monkeypatch):
    for f in ("Mostra o celular aqui no PC", "abre a tela do meu celular", "quero mexer no celular pelo computador"):
        assert rapido.entender(f) == [{"tipo": "celular", "acao": "espelhar"}], f
    assert rapido.entender("mostra o whatsapp do celular") != [{"tipo": "celular", "acao": "espelhar"}]
    ordens = []
    monkeypatch.setattr(servidor, "HOST", type("H", (), {"comando": lambda s, n, d: ordens.append((n, d))})())
    assert "Abrindo" in rapido.executar([{"tipo": "celular", "acao": "espelhar"}])
    assert ordens == [("abrir_app", {"pagina": "espelho"})]
    with pytest.raises(ValueError):
        celular_mao.montar({"acao": "espelhar"})
    assert espelho.PELO_WIFI | espelho.PRIMEIRO_WIFI | espelho.SEM_APP <= set(celular_mao.ACOES) | {"print", "itens"}


# ---------- a câmera ao vivo ----------
def _olhar(fonte):
    """Uma janela aberta: guarda o que viu até mandarem fechar."""
    vistos, parar = [], threading.Event()

    def f():
        g = fonte.quadros()
        for j in g:
            if j:
                vistos.append(j)
            if parar.is_set():
                break
        g.close()
    t = threading.Thread(target=f)
    t.start()
    return vistos, parar, t


def test_camera_ao_vivo_vira_acende_e_fecha(portao, fone):  # noqa: F811
    async def f():
        async with Cel(portao, cp.novo_aparelho()) as c:
            async def ate(t):
                while True:
                    m = await c.ws.receive_json(timeout=5)
                    if m["t"] == t:
                        return m
            acao = lambda **d: asyncio.to_thread(portao.acao, {"acao": "camera", **d})  # noqa: E731
            await c.ws.send_json({"t": "sobre", "versao": "3.6", "permissoes": {"tela": False}})
            assert await ligado(portao)
            assert (await acao(frente=True))["estado"] == "desligado"          # escolhe antes de abrir: não liga nada
            vistos, parar, t = _olhar(portao.camera)
            assert await ate("camera") == {"t": "camera", "on": True, "frente": True, "luz": False}
            await c.ws.send_json({"t": "camera", "e": "aovivo", "frente": True, "luz": False, "temluz": False})
            for n in (1, 2, 3):                                                  # não para no primeiro: segue mandando
                await c.ws.send_bytes(bytes([7, n]) + JPG + bytes([n]))
                assert await ate("camera") == {"t": "camera", "ok": n}
            assert await asyncio.to_thread(espera, lambda: vistos and vistos[-1] == JPG + b"\x03")
            assert portao.espelho.estado == "desligado"                          # a câmera não mexe na tela, nem o contrário
            # "olha isso" com ela aberta: a mesma câmera que ele está vendo
            q = asyncio.create_task(asyncio.to_thread(portao.comandar, {"acao": "foto", "frente": False}, 5))
            o = await ate("comando")
            assert o["frente"] is True
            await c.ws.send_bytes(bytes([4, o["i"] >> 8, o["i"] & 255]) + JPG)
            await c.ws.send_json({"t": "feito", "i": o["i"], "ok": True, "texto": ""})
            assert (await q)["feito"]
            await acao(frente=False, luz=True)
            assert await ate("camera") == {"t": "camera", "on": True, "frente": False, "luz": True}
            await c.ws.send_json({"t": "camera", "e": "aovivo", "frente": False, "luz": True, "temluz": True})
            assert await asyncio.to_thread(espera, lambda: portao.camera.situacao()["tem_luz"] and portao.camera.situacao()["luz"])
            await c.ws.send_json({"t": "camera", "e": "naodeu", "texto": "Outro app do celular abriu a câmera."})
            assert await asyncio.to_thread(espera, lambda: portao.camera.situacao()["motivo"].startswith("Outro app"))
            assert (await acao())["estado"] == "pedindo" and (await ate("camera"))["on"] is True       # "Abrir de novo"
            parar.set()
            await acao(fechar=True)
            assert await ate("camera") == {"t": "camera", "on": False}
            await asyncio.to_thread(t.join, 5)
            await c.ws.send_bytes(bytes([7, 9]) + JPG)                          # quadro atrasado: não guarda, manda fechar
            assert await ate("camera") == {"t": "camera", "on": False}
            s = portao.camera.situacao()
            assert s["estado"] == "desligado" and not s["frente"] and portao.camera.jpg == b""
    rodar(f())


def test_camera_com_app_antigo_ou_sem_celular_diz_o_que_falta(portao, fone):  # noqa: F811
    async def f():
        vistos, parar, t = _olhar(portao.camera)
        assert await asyncio.to_thread(espera, lambda: "Abra o app" in portao.camera.situacao()["motivo"])
        async with Cel(portao, cp.novo_aparelho()) as c:
            await c.ws.send_json({"t": "sobre", "versao": "3.5", "permissoes": {"tela": True}})
            assert await asyncio.to_thread(espera, lambda: "Instale o app novo" in portao.camera.situacao()["motivo"])
            q = asyncio.create_task(asyncio.to_thread(portao.comandar, {"acao": "itens"}, 5))
            o = await c.ws.receive_json(timeout=5)
            await c.ws.send_json({"t": "feito", "i": o["i"], "ok": False, "texto": "Não sei fazer isso no celular."})
            assert "é antigo (3.5)" in (await q)["texto"]
        async with Cel(portao, cp.novo_aparelho()) as c:          # atualizou: abre sozinho, sem ele pedir de novo
            await c.ws.send_json({"t": "sobre", "versao": "3.10", "permissoes": {}})
            assert (await c.ws.receive_json(timeout=5)) == {"t": "camera", "on": True, "frente": False, "luz": False}
            portao.parar_tudo()                                     # "para tudo" fecha a câmera também
            assert (await c.ws.receive_json(timeout=5)) == {"t": "camera", "on": False}
        await asyncio.to_thread(t.join, 5)
        assert not vistos
    rodar(f())


def test_camera_por_voz(monkeypatch):
    for f in ("Mostra a câmera do celular no PC", "quero ver a câmera do meu celular ao vivo", "liga a câmera do celular"):
        assert rapido.entender(f) == [{"tipo": "celular", "acao": "camera_viva"}], f
    assert rapido.entender("mostra a câmera da frente do celular") == [{"tipo": "celular", "acao": "camera_viva", "valor": "frente"}]
    assert rapido.entender("olha isso pela câmera do celular") is None        # isso é uma pergunta: quem responde é a IA
    ordens = []
    monkeypatch.setattr(servidor, "HOST", type("H", (), {"comando": lambda s, n, d: ordens.append((n, d["pagina"]))})())
    for f in ("abre a câmera do celular", "abre a câmera da frente do celular"):
        assert "ao vivo" in rapido.executar(rapido.entender(f))
    assert ordens == [("abrir_app", "camera"), ("abrir_app", "camera-frente")]
    with pytest.raises(ValueError):
        celular_mao.montar({"acao": "camera_viva"})

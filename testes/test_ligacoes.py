"""Ligações do WhatsApp numa página de mentira (telefone_falso.html), com uma IA de mentira. Precisa do Chrome ou do Edge."""
import asyncio
import http.server
import threading
import time
from pathlib import Path

import pytest

import dados
import ligacoes
import navegador
import servidor

PAGINA = (Path(__file__).parent / "telefone_falso.html").read_bytes()
TOM = b"\x00\x20\x00\xe0" * 6000            # meio segundo de um som bem audível, em 24 kHz


class _Http(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(PAGINA)

    def log_message(self, *a):
        pass


@pytest.fixture
def linha(pasta, monkeypatch):
    if not navegador._chrome():
        pytest.skip("sem Chrome neste PC")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Http)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(ligacoes, "URL", f"http://127.0.0.1:{srv.server_port}")
    tel = ligacoes.Telefone()
    monkeypatch.setattr(ligacoes, "tel", tel)
    monkeypatch.setattr(servidor, "PENDENTES", [])
    monkeypatch.setattr(servidor, "falar", lambda *a, **k: None)
    monkeypatch.setattr(servidor, "_falar_aviso", lambda *a, **k: None)
    monkeypatch.setattr(ligacoes, "_resumir", lambda reg: "resumo")
    servidor.ILHA["modo"] = "repouso"
    dados.mudar(lambda d: d["ligacoes"].update(ligado=True, atender=True, segundos=0))
    ouvido = []

    async def ia(self, c, chave, modelo, volta):         # fala um tom, espera a pessoa e se despede
        import base64
        await self._pegar(c)
        while not c.ativa_em:
            if c.fim.is_set():
                return
            await asyncio.sleep(0.05)
        await self._pg.evaluate("(d) => __jv.tocar(d)", base64.b64encode(TOM).decode())
        c.fala("jarvis", "oi")
        while not c.fim.is_set():
            pedaco = await asyncio.wait_for(c.som.get(), 20)
            if ligacoes._alto(pedaco):
                ouvido.append(pedaco)
                c.pessoa_falou = True
                c.fala("pessoa", "alô ")
                return await self._despedir(c)
    monkeypatch.setattr(ligacoes.Telefone, "_falar", ia)
    import cerebro
    monkeypatch.setattr(cerebro, "chaves", lambda: ["chave-de-teste"])
    monkeypatch.setattr("aovivo._descanso", {})
    tel.ouvido = ouvido
    servidor._telefone()
    tel.ligar()
    _ate(tel.pronta)
    yield tel
    tel.desligar()
    tel._t.join(15)
    srv.shutdown()


def _ate(fn, seg=25):
    fim = time.time() + seg
    while time.time() < fim:
        try:
            if fn():
                return
        except Exception:  # noqa: BLE001  (a página está trocando)
            pass
        time.sleep(0.1)
    raise AssertionError("não aconteceu a tempo")


def _js(tel, t):
    return asyncio.run_coroutine_threadsafe(tel._pg.evaluate(t), tel._loop).result(10)


def _pessoa_fala(tel):
    _js(tel, "{ const o = ctx.createOscillator(); o.connect(saida); o.start(); o.stop(ctx.currentTime + .6); 1 }")


def test_atende_ouve_fala_e_guarda(linha):
    _js(linha, "tocar()")
    _ate(lambda: _js(linha, "!!window.ultimaVoz"))          # a voz do Jarvis chegou pelo "microfone"
    _pessoa_fala(linha)
    _ate(lambda: ligacoes.historico())
    r = ligacoes.historico()[0]
    assert (r["quem"], r["minha"], r["fim"], r["resumo"]) == ("Mãe", False, "conversa terminada", "resumo")
    assert linha.ouvido and _js(linha, "eventos") == ["atendeu", "ativa", "desligou", "fim"]
    assert "Mãe" in ligacoes.texto("mae") and linha.ch is None and not servidor.PENDENTES


def test_ligar_so_depois_do_sim_e_para_a_pessoa_certa(linha):
    fala = servidor.ao_ferramenta("ligacao", {"acao": "ligar", "quem": "pedro silva", "texto": "perguntar o preço"})
    assert "Pedro Silva" in fala and linha.ch is None
    p = servidor.PENDENTES[0]
    assert (p["tipo"], p["dados"]["numero"]) == ("ligar", "5511933334444")
    assert servidor.resolver_pendente(p["id"], True)["ok"]
    _ate(lambda: linha.ch and linha.ch.ativa_em)
    assert _js(linha, "eventos")[:2] == ["abriu 5511933334444", "ligou"]
    _pessoa_fala(linha)
    _ate(lambda: ligacoes.historico())
    assert ligacoes.historico()[0]["objetivo"] == "perguntar o preço"


def test_nao_liga_sem_o_sim_e_pergunta_qual_pedro(linha):
    with pytest.raises(RuntimeError, match="Pedro Silva, Pedro Souza"):
        servidor.ao_ferramenta("ligacao", {"acao": "ligar", "quem": "pedro"})
    servidor.ao_ferramenta("ligacao", {"acao": "ligar", "quem": "(11) 95555-6666"})
    servidor.resolver_pendente(servidor.PENDENTES[0]["id"], False)
    assert linha.ch is None and _js(linha, "eventos") == []


def test_quem_nao_atende_cai_sozinho(linha, monkeypatch):
    monkeypatch.setattr(ligacoes, "SEM_ATENDER", 2)
    linha.chamar("Pedro Souza", "avisar")
    _ate(lambda: ligacoes.historico())
    assert ligacoes.historico()[0]["fim"] == "não atendeu" and _js(linha, "eventos")[-2:] == ["desligou", "fim"]


def test_sem_atender_por_mim_so_mostra(linha):
    dados.mudar(lambda d: d["ligacoes"].update(atender=False))
    _js(linha, "tocar()")
    _ate(lambda: servidor.PENDENTES)
    p = servidor.PENDENTES[0]
    assert p["tipo"] == "tocando" and p["titulo"] == "Mãe está ligando"
    servidor.resolver_pendente(p["id"], False)
    _ate(lambda: ligacoes.historico())
    assert _js(linha, "eventos") == ["recusou", "fim"] and ligacoes.historico()[0]["fim"] == "recusada"


def test_grupo_e_video_ele_nao_atende_sozinho(linha):
    _js(linha, "tocar(); col.activeCall.isGroup = true; 1")
    _ate(lambda: linha.ch)
    time.sleep(1.5)
    assert "atendeu" not in _js(linha, "eventos")


def test_o_microfone_do_pc_nunca_abre(linha):
    r = _js(linha, "(async () => { const s = await navigator.mediaDevices.getUserMedia({ audio: true }); const d = await navigator.mediaDevices.enumerateDevices();"
                   "let camera = ''; try { await navigator.mediaDevices.getUserMedia({ video: true }); } catch (e) { camera = e.name; }"
                   "return [s.getAudioTracks()[0].label, d.filter(x => x.kind === 'audioinput').map(x => x.label), camera]; })()")
    assert "MediaStreamAudioDestinationNode" in r[0] and r[1] == ["Jarvis"] and r[2] == "NotFoundError"


def test_nao_encerra_antes_de_a_pessoa_falar():
    c = ligacoes.Chamada("Ana", False)
    c.estado, c.ativa_em = "conversando", time.time()
    assert "Não invente" in c.pode_encerrar()
    c.pessoa_falou = True
    assert not c.pode_encerrar()
    c.pessoa_falou, c.ativa_em = False, time.time() - ligacoes.SEM_FALA - 1
    assert not c.pode_encerrar()


def test_papel_se_apresenta_e_nao_inventa(pasta):
    dados.mudar(lambda d: (d["perfil"].update(nome="Ana"), d["ligacoes"].update(instrucoes="atendo até as 18h")))
    p = ligacoes._papel(ligacoes.Chamada("Loja", True, "perguntar o preço"))
    for t in ("assistente virtual de Ana", "Não invente", "perguntar o preço", "atendo até as 18h"):
        assert t in p


def test_ligacoes_desligadas_explicam_como_ligar(pasta):
    assert "Configurações, Ligações" in servidor.ao_ferramenta("ligacao", {"acao": "ligar", "quem": "Ana"})

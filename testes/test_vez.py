"""Ele sempre pode falar, e o Jarvis nunca fica mudo."""
import asyncio
import threading
import time

import pytest

import aovivo
import cerebro
import cerebros
import dados
import servidor
import vez


class Host:
    def __init__(self):
        self.falas, self.cmds = [], []

    def falar(self, caminho, texto, mudar_ilha=True):
        self.falas.append(texto)
        servidor.FALA_ACABOU.set()

    def comando(self, nome, d):
        self.cmds.append((nome, d))


@pytest.fixture
def pc(pasta, monkeypatch):
    h = Host()
    monkeypatch.setattr(servidor, "HOST", h)
    monkeypatch.setattr(servidor, "CEL", None)
    monkeypatch.setattr(servidor, "_ativas", set)
    monkeypatch.setattr(servidor, "PENDENTES", [])
    monkeypatch.setattr(servidor.voz, "preparar_fala", lambda t, v: "x.mp3")
    monkeypatch.setattr(vez, "_atual", [None])
    servidor.ILHA.clear()
    servidor.ILHA.update({"modo": "repouso", "texto": ""})
    yield h
    vez.cortar()


def falas():
    return [(m["de"], m["texto"]) for m in dados.ler()["conversa"]]


def ate(cond, seg=3):
    fim = time.time() + seg
    while not cond():
        assert time.time() < fim, "demorou"
        time.sleep(0.02)


def conversa(texto):
    t = threading.Thread(target=servidor.conversar_texto, args=(texto,), daemon=True)
    t.start()
    return t


# ---------- a vez ----------
def test_fala_nova_passa_na_frente_da_que_travou(pc, monkeypatch):
    """O defeito: a IA ficou muda 2 minutos e tudo o que ele falava era barrado."""
    presa = threading.Event()

    def conversar(estado, ativas, texto="", parar=None, **k):
        if texto == "primeira":
            presa.wait(20)                                   # IA muda, nem olha o parar
            return {"ouvi": texto, "resposta": "resposta velha", "humor": "feliz"}
        return {"ouvi": texto, "resposta": "resposta nova", "humor": "feliz"}
    monkeypatch.setattr(cerebros, "conversar", conversar)
    velha = conversa("primeira")
    ate(lambda: servidor.ILHA["modo"] == "pensando")
    t0 = time.time()
    conversa("segunda").join(3)
    assert time.time() - t0 < 1 and pc.falas == ["resposta nova"]
    presa.set()
    velha.join(3)
    assert pc.falas == ["resposta nova"]                     # a velha não fala por cima nem entra no histórico
    assert falas() == [("eu", "primeira"), ("eu", "segunda"), ("jarvis", "resposta nova")]


def test_ia_muda_ele_diz_que_nao_conseguiu_e_libera(pc, monkeypatch):
    monkeypatch.setattr(servidor, "PRAZO_RESPOSTA", 0.4)
    monkeypatch.setattr(cerebros, "conversar", lambda *a, **k: time.sleep(5))
    conversa("oi")
    ate(lambda: pc.falas)
    assert "Não consegui" in pc.falas[0]
    ate(lambda: vez.atual() is None)
    assert falas()[0] == ("eu", "oi") and "Não consegui" in falas()[1][1]


def test_todas_as_ias_falharam_ele_fala_que_nao_deu(pc, monkeypatch):
    def cai(*a, **k):
        raise RuntimeError("fora do ar")
    monkeypatch.setattr(cerebros, "conversar", cai)
    monkeypatch.setattr(cerebro, "pensar", cai)
    servidor.conversar_texto("oi")
    assert "Não consegui" in pc.falas[0] and vez.atual() is None


def test_cancelar_libera_na_hora(pc, monkeypatch):
    monkeypatch.setattr(cerebros, "conversar", lambda *a, parar=None, **k: parar.wait(9) and (_ for _ in ()).throw(aovivo.Parou()))
    t = conversa("oi")
    ate(lambda: servidor.ILHA["modo"] == "pensando")
    servidor.calar()
    assert servidor.ILHA["modo"] == "repouso" and vez.atual() is None
    t.join(2)
    assert not pc.falas and servidor.ILHA["modo"] == "repouso"


# ---------- ferramentas ----------
def test_ferramenta_lenta_nao_segura_e_avisa_depois(pc, monkeypatch):
    monkeypatch.setattr(servidor, "PRAZO_PADRAO", 0.2)
    monkeypatch.setattr(servidor, "executar", lambda a: time.sleep(0.8))
    monkeypatch.setattr(servidor, "_falar_aviso", pc.falas.append)
    visto = []

    def conversar(estado, ativas, texto="", ao_agir=None, **k):
        visto.append(ao_agir({"tipo": "abrir", "alvo": "x"}))
        return {"ouvi": texto, "resposta": "Está demorando, já aviso.", "humor": "feliz"}
    monkeypatch.setattr(cerebros, "conversar", conversar)
    t0 = time.time()
    servidor.conversar_texto("faz aquilo")
    assert time.time() - t0 < 0.7 and visto[0].startswith("AINDA NÃO")
    servidor.fala_acabou()
    ate(lambda: len(pc.falas) == 2)
    assert pc.falas[1] == "Feito."


def test_ferramenta_que_falha_depois_dele_falar_por_cima_e_contada(pc, monkeypatch):
    def executar(a):
        time.sleep(0.5)
        raise RuntimeError("não achei como abrir “x”")
    monkeypatch.setattr(servidor, "executar", executar)
    monkeypatch.setattr(servidor, "_falar_aviso", pc.falas.append)
    with vez.abrir("pc") as v:
        threading.Timer(0.1, lambda: v.parar.set()).start()
        assert servidor._com_prazo(v, "fazer", {"tipo": "abrir", "alvo": "x"}, lambda: servidor.executar({})).startswith("AINDA")
    ate(lambda: pc.falas)
    assert pc.falas == ["Não consegui abrir x: não achei como abrir “x”."]


def test_conversa_que_passou_nao_age_mais(pc):
    feito = []
    with vez.abrir("pc") as velha:
        pass
    servidor._com_prazo(velha, "fazer", {}, lambda: feito.append(1))
    assert not feito


def test_acao_que_nao_deu_nao_vira_feito(pc):
    import ferramentas
    for a in ({"tipo": "concluir_tarefa", "texto": "nada disso"}, {"tipo": "rotina", "nome": "não existe"}, {"tipo": "tarefa"}):
        assert ferramentas.despachar("fazer", a, ao_agir=servidor.executar).startswith("erro:")


# ---------- Gemini ao vivo ----------
class _Msg:
    def __init__(self, **k):
        self.server_content = self.tool_call = self.data = None
        self.__dict__.update(k)


class _Sessao:
    def __init__(self, roteiro):
        self.roteiro = roteiro

    async def send_client_content(self, **k):
        pass

    async def send_tool_response(self, **k):
        pass

    async def receive(self):
        for m in self.roteiro:
            yield m
        self.roteiro = []
        await asyncio.sleep(60)               # muda, como nos 124 s do registro


def _vivo(monkeypatch, *roteiro):
    from google import genai
    from google.genai import live, types  # noqa: F401 — importar conta segundos na 1ª vez
    tentativas = []

    class Conecta:
        async def __aenter__(self):
            tentativas.append(1)
            return _Sessao(list(roteiro))

        async def __aexit__(self, *a):
            await asyncio.sleep(3)            # fechar a ligação também demora: ninguém espera por isso

    class Cliente:
        def __init__(self, **k):
            self.aio = self
            self.live = self

        def connect(self, **k):
            return Conecta()
    monkeypatch.setattr(genai, "Client", Cliente)
    monkeypatch.setattr(cerebro, "chaves", lambda: ["k" * 20])
    monkeypatch.setattr(cerebro, "_contexto", lambda *a: {})
    monkeypatch.setattr(aovivo.ferramentas, "SISTEMA", "oi")
    monkeypatch.setattr(aovivo.ferramentas, "ias_disponiveis", lambda: [])     # procurar os programas do PC leva segundos sem o mapa pronto
    monkeypatch.setattr(aovivo, "_descanso", {})
    monkeypatch.setattr(aovivo, "PRIMEIRO_SINAL", 0.4)
    monkeypatch.setattr(aovivo, "DEPOIS_DA_FERRAMENTA", 0.4)
    return tentativas


def test_gemini_mudo_desiste_no_prazo(pasta, monkeypatch):
    n = _vivo(monkeypatch)
    t0 = time.time()
    with pytest.raises(aovivo.SemResposta):
        aovivo.conversar({"conversa": []}, set(), texto="oi", tocar=False)
    assert time.time() - t0 < 1.5 and len(n) == 1


def test_gemini_para_na_hora_quando_ele_fala_por_cima(pasta, monkeypatch):
    _vivo(monkeypatch)
    monkeypatch.setattr(aovivo, "PRIMEIRO_SINAL", 30)
    parar = threading.Event()
    threading.Timer(0.2, parar.set).start()
    t0 = time.time()
    with pytest.raises(aovivo.Parou):
        aovivo.conversar({"conversa": []}, set(), texto="oi", tocar=False, parar=parar)
    assert time.time() - t0 < 0.8


def test_calou_depois_de_agir_nao_repete_a_acao(pasta, monkeypatch):
    from types import SimpleNamespace as N
    n = _vivo(monkeypatch, _Msg(tool_call=N(function_calls=[N(id="1", name="fazer", args={"tipo": "abrir", "alvo": "steam"})])))
    feito = []
    with pytest.raises(aovivo.SemVoz) as e:
        aovivo.conversar({"conversa": []}, set(), texto="abre", tocar=False, ao_agir=feito.append)
    assert len(feito) == 1 and len(n) == 1 and e.value.feitos[0][2] == "feito"


# ---------- a ilha ----------
def test_tirar_e_voltar_a_ilha(pc):
    import rapido
    for frase, ligada in (("Jarvis, desativar ilha", False), ("ativa a ilha", True), ("tira a ilha da tela", False), ("volta com a ilha", True)):
        assert rapido.tentar(frase), frase
        assert servidor.ilha_ligada() is ligada and ("ilha", {"ligada": ligada}) in pc.cmds
    servidor.executar({"tipo": "ilha", "cmd": "desligar"})
    assert not servidor.ilha_ligada()
    servidor.ilha("ouvindo", "Fale…")
    assert pc.cmds[-1][0] == "sem_ilha" and pc.cmds[-1][1]["modo"] == "ouvindo"


def test_so_barulho_nao_prende(pasta, monkeypatch):
    """Chiado sem voz: solta em segundos, e uma fala de verdade continua valendo."""
    import io
    import wave

    import numpy as np

    import voz
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes((np.random.default_rng(1).standard_normal(16000) * 60).astype("int16").tobytes())
    assert voz.tem_fala(b.getvalue()) is False
    assert voz.tem_fala(b"isto nem e audio") is True          # na dúvida, ouve


def test_fala_longa_espera_o_fim_do_som(pasta, monkeypatch):
    """O "terminei" do Gemini só vem quando a fala acabaria de tocar: resposta longa não pode virar queda."""
    from types import SimpleNamespace as N
    _vivo(monkeypatch)
    fala = N(input_transcription=None, output_transcription=N(text="uma resposta comprida"), turn_complete=False)
    fim = N(input_transcription=None, output_transcription=None, turn_complete=True)

    async def receive(self):
        yield _Msg(data=b"\0" * int(48000 * 1.2), server_content=fala)
        await asyncio.sleep(1.0)
        yield _Msg(server_content=fim)
    monkeypatch.setattr(_Sessao, "receive", receive)
    monkeypatch.setattr(aovivo, "PRIMEIRO_SINAL", 5)
    monkeypatch.setattr(aovivo, "ENTRE_SINAIS", 0.3)
    r = aovivo.conversar({"conversa": []}, set(), texto="conta", tocar=False, ao_audio=lambda b: None)
    assert r["resposta"] == "uma resposta comprida"

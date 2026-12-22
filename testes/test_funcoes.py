"""Funções que nascem na conversa: só dados, conferidos, e que não estragam o que já existe."""
import time
from datetime import datetime

import pytest

import funcoes


def test_todos_os_modelos_valem():
    ms = funcoes.modelos()
    assert len(ms) >= 70 and len({m["modelo"] for m in ms}) == len(ms)
    for m in ms:
        assert m["icone"] in funcoes.ICONES and m["campos"], m["nome"]


def test_criar_registrar_ver_e_voltar(pasta):
    f = funcoes.criar("Triatlo")
    assert funcoes.criar("triatlo")["ja_tinha"]
    r = funcoes.registrar("triatlo", "modalidade=corrida; distancia=5,5 km; tempo=27 min; esforco=4")
    assert "Corrida, 5,5 km, 27 min" in r and "de 5h" in r
    v = funcoes.ver(f["id"])
    assert v["registros"][0]["contas"][0]["texto"].startswith("12,2 km/h") and v["metas"][0]["pct"] == 9
    funcoes.registrar("triatlo", {"modalidade": "Bike", "tempo": "1h20"})
    assert funcoes.ver("triatlo")["registros"][0]["texto"] == "Bike, 1h20"
    assert funcoes.ver("triatlo")["grafico"]["barras"][-1]["v"] == 107
    funcoes.apagar_registro("triatlo")
    funcoes.tirar("triatlo")
    assert funcoes.resumo() == []
    assert len(funcoes.criar("Triatlo")["registros"]) == 1            # o histórico volta


def test_o_que_a_ia_escreve_e_conferido(pasta, monkeypatch):
    monkeypatch.setattr(funcoes, "IA", lambda s, p: {
        "nome": "Pombos", "icone": "<img>", "cor": "red", "campos": [{"nome": "Voo", "tipo": "numero", "unidade": "km"}, {"nome": "Cor", "tipo": "opcao", "opcoes": ["só um"]}],
        "contas": [{"nome": "ruim", "expressao": "__import__('os').system('x')"}, {"nome": "Dobro", "expressao": "voo*2"}],
        "metas": [{"campo": "voo", "conta": "soma", "periodo": "semana", "alvo": 10}, {"campo": "nada", "conta": "soma", "periodo": "dia", "alvo": 1}],
        "lembretes": [{"hora": "25:00", "texto": "x"}, {"hora": "08:00", "dias": [datetime.now().weekday()], "texto": "soltar"}],
        "botoes": [{"nome": "Mal", "passos": [{"tipo": "pc", "acao": "lixeira", "alvo": "C:/"}, {"tipo": "celular", "acao": "whatsapp", "alvo": "x"}]},
                   {"nome": "Bem", "passos": [{"tipo": "pc", "acao": "volume", "valor": 20}]}]})
    f = funcoes.criar("cuidar dos meus pombos-correio")
    assert f["icone"] == "estrela" and f["cor"].startswith("#") and f["campos"][1]["tipo"] == "texto"
    assert [c["nome"] for c in f["contas"]] == ["Dobro"] and len(f["metas"]) == 1 and [b["nome"] for b in f["botoes"]] == ["Bem"]
    assert funcoes.lembretes_de(datetime.now().replace(hour=8, minute=0)) == [("Pombos", "soltar")]
    monkeypatch.setattr(funcoes, "IA", lambda s, p: {"nome": "Vazia"})
    with pytest.raises(ValueError):
        funcoes.criar("nada")


def test_mudar_guarda_os_registros(pasta, monkeypatch):
    funcoes.criar("Corrida")
    funcoes.registrar("corrida", {"distancia": 5})
    monkeypatch.setattr(funcoes, "IA", lambda s, p: {"nome": "Corrida", "campos": [{"id": "distancia", "nome": "Distância", "tipo": "numero", "unidade": "km"},
                                                                                 {"nome": "Batimento", "tipo": "numero", "unidade": "bpm"}]})
    funcoes.mudar("corrida", "coloca batimento")
    v = funcoes.ver("corrida")
    assert v["total"] == 1 and [c["id"] for c in v["campos"]] == ["distancia", "batimento"]


def test_a_ferramenta_e_o_botao(pasta, monkeypatch):
    import maos
    import servidor
    monkeypatch.setattr(servidor, "ilha", lambda *a, **k: None)
    assert "Criei a função Gastos" in servidor._ferramenta_funcao({"acao": "criar", "nome": "Gastos"})
    assert "R$ 30" in servidor._ferramenta_funcao({"acao": "registrar", "nome": "gastos", "valores": "valor=30; em=Comida"})
    assert "Comida" in servidor._ferramenta_funcao({"acao": "ver", "nome": "gastos"})
    monkeypatch.setattr(funcoes, "perguntar", lambda n, p: "corte o lanche")
    assert servidor._rota_funcoes("botao", {"id": "gastos", "i": 0})["texto"] == "corte o lanche"
    feito = []
    monkeypatch.setattr(maos, "fazer", lambda a: feito.append(a) or "ok")
    monkeypatch.setattr(funcoes, "IA", lambda s, p: {"nome": "Estudo", "campos": [{"nome": "Matéria"}], "botoes": [
        {"nome": "Foco", "passos": [{"tipo": "pc", "acao": "volume", "valor": "10"}, {"tipo": "falar", "texto": "Bora."}]}]})
    funcoes.criar("um cantinho de estudo só meu")
    assert servidor.botao_funcao("Estudo", 0) == "Bora." and feito == [{"acao": "volume", "valor": "10"}]


def test_numeros_do_jeito_que_se_fala():
    n = funcoes._num
    assert (n("1h20"), n("1:05"), n("R$ 1.500,50"), n("5.2"), n("2.000"), n("27 min"), n("nada")) == (80, 65, 1500.5, 5.2, 2000, 27, None)


def test_dois_processos_no_mesmo_estado(pasta, monkeypatch):
    import dados
    dados.mudar(lambda d: d["tarefas"].append({"id": "1", "texto": "a"}))
    antigo = dados._cache
    novo = {**dados.ler(), "tarefas": [{"id": "2", "texto": "do outro processo"}]}
    time.sleep(0.02)
    import json
    dados.ARQ.write_text(json.dumps(novo), encoding="utf-8")
    assert dados.ler()["tarefas"][0]["id"] == "2" and dados._cache is not antigo

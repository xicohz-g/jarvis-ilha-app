"""A ilha (servidor.py) com mãos: recusa quem vem de fora e nunca libera senha/pagamento por voz."""
import json
import urllib.error
import urllib.request

import pytest

import servidor


@pytest.fixture
def ilha(monkeypatch):
    monkeypatch.setattr(servidor, "PENDENTES", [])
    monkeypatch.setattr(servidor, "ilha", lambda *a, **k: None)
    from http.server import ThreadingHTTPServer
    import threading
    s = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Tratador)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}"
    s.shutdown()


def _codigo(url, dados=None, **h):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=dados, headers=h), timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def test_site_de_fora_nao_manda_na_ilha(ilha):
    corpo = json.dumps({"id": "x", "mandar": True}).encode()
    assert _codigo(ilha + "/api/pendente", corpo, Origin="https://golpe.com") == 403
    assert _codigo(ilha + "/api/pendente", corpo, Origin="null") == 403
    assert _codigo(ilha + "/app.html", Host="golpe.com") == 403
    assert _codigo(ilha + "/api/pendente", corpo) == 200


def test_senha_e_pagamento_nao_por_voz(monkeypatch):
    import nucleo_cliente
    mandou = []
    monkeypatch.setattr(nucleo_cliente, "garantir_ligado", lambda *a: True)
    monkeypatch.setattr(nucleo_cliente, "post", lambda *a, **k: mandou.append(a) or {"ok": True})
    for tipo in ("senha", "pagar"):
        monkeypatch.setattr(nucleo_cliente, "get", lambda *a, **k: {"tarefas": [], "aprovacoes": [{"id": "a1", "tipo": tipo, "titulo": "?"}]})
        assert "apertando" in servidor._ferramenta_trabalho("decidir", {"sim": True})
    assert not mandou


def test_lixeira_espera_o_sim(monkeypatch, tmp_path):
    import maos
    alvo = tmp_path / "velho.txt"
    alvo.write_text("x")
    monkeypatch.setattr(servidor, "PENDENTES", [])
    monkeypatch.setattr(servidor, "ilha", lambda *a, **k: None)
    monkeypatch.setattr(maos, "_um", lambda c: alvo)
    feito = []
    monkeypatch.setattr(maos, "fazer", lambda a: feito.append(a) or "ok")
    assert "confirmar" in servidor.ao_ferramenta("pc", {"acao": "lixeira", "alvo": "velho", "confirmado": True})
    assert not feito and len(servidor.PENDENTES) == 1
    servidor.resolver_pendente(servidor.PENDENTES[0]["id"], True)
    assert feito[0]["confirmado"] is True


def test_cerebro_nao_consegue_se_dar_o_sim(monkeypatch):
    import maos
    visto = []
    monkeypatch.setattr(maos, "fazer", lambda a: visto.append(a) or "ok")
    servidor.ao_ferramenta("pc", {"acao": "volume", "valor": 30, "confirmado": True})
    assert "confirmado" not in visto[0]

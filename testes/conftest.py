import sys
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "jarvis")]


@pytest.fixture(autouse=True)
def _cota_a_parte(tmp_path, monkeypatch):
    """O contador e o descanso dos modelos nunca passam de um teste para outro nem vão para os dados de verdade."""
    import cota
    monkeypatch.setattr(cota, "PASTA", tmp_path / "cota")


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    """Tudo o que a base e o gerente gravam vai para uma pasta temporária."""
    import celular_portao
    import adb
    import cofre
    import contas
    import ligacoes
    import dados
    import executores
    import extensoes
    import fila
    import gerente
    import ias_web
    import navegador
    import nucleo
    import orcamento
    import registro
    import tunel
    d = tmp_path / "dados"
    d.mkdir()
    fila.fechar()
    for m in (fila, registro, orcamento, gerente, nucleo, cofre, ias_web, navegador, celular_portao, tunel, contas, ligacoes, extensoes, adb):
        monkeypatch.setattr(m, "PASTA", d)
    monkeypatch.setattr(dados, "PASTA", d)
    monkeypatch.setattr(dados, "ARQ", d / "estado.json")
    monkeypatch.setattr(dados, "_cache", None)
    monkeypatch.setattr(gerente, "ouvintes", [])
    monkeypatch.setattr(cofre, "CHAVEIRO", cofre.Falso())
    monkeypatch.setattr(contas, "_do_jarvis_x", dict)
    monkeypatch.setattr(contas, "_cache", {})
    monkeypatch.setattr(cofre, "_liberados", {})
    monkeypatch.setattr(executores, "ativas", {})
    monkeypatch.setattr(executores, "ROTEADOR", lambda i: "pc")
    monkeypatch.setattr(gerente, "REDATOR_LLM", lambda s, p: (_ for _ in ()).throw(RuntimeError("sem IA")))
    monkeypatch.setattr(gerente.ecossistema, "texto", lambda com_mapa=True: gerente.ecossistema.REGRA)
    gerente.salvar_config(pasta_projetos=str(tmp_path / "projetos"))
    yield d
    gerente.desligar()
    fila.fechar()

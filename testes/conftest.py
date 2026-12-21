import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    """Tudo o que a base e o gerente gravam vai para uma pasta temporária."""
    import fila
    import gerente
    import nucleo
    import orcamento
    import registro
    d = tmp_path / "dados"
    d.mkdir()
    fila.fechar()
    for m in (fila, registro, orcamento, gerente, nucleo):
        monkeypatch.setattr(m, "PASTA", d)
    monkeypatch.setattr(gerente, "ouvintes", [])
    monkeypatch.setattr(gerente, "REDATOR_LLM", lambda s, p: (_ for _ in ()).throw(RuntimeError("sem IA")))
    monkeypatch.setattr(gerente.ecossistema, "texto", lambda com_mapa=True: gerente.ecossistema.REGRA)
    gerente.salvar_config(pasta_projetos=str(tmp_path / "projetos"))
    yield d
    gerente.desligar()
    fila.fechar()

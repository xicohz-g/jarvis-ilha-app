"""A página O que instalar: diz o que falta, nunca cai, e só abre endereço oficial."""
import re
from pathlib import Path

import preparo

JS = (Path(__file__).resolve().parent.parent / "web" / "config.js").read_text(encoding="utf-8")


def test_todo_item_tem_botao_que_leva_a_algum_lugar(pasta):
    paginas = set(re.findall(r'\{ id: "([a-z]+)", nome', JS))
    for i, _g, _ic, nome, para, botao, pagina, _tem in preparo.ITENS:
        assert nome and para and botao
        assert pagina in paginas or i in preparo.SITES or i == "ouvido", i


def test_um_item_que_da_erro_aparece_como_falta(monkeypatch):
    def quebra():
        raise OSError
    monkeypatch.setattr(preparo, "ITENS", [("x", "g", "chip", "X", "serve", "Baixar", "", quebra), ("y", "g", "chip", "Y", "serve", "Baixar", "", lambda: 1)])
    assert [x["tem"] for x in preparo.itens()] == [False, True]
    assert "X (serve)" in preparo.texto() and "Y" not in preparo.texto()


def test_baixa_o_ouvido_e_conta_quando_nao_deu(monkeypatch):
    import threading

    import pipeline
    monkeypatch.setattr(preparo, "_tem_ouvido", lambda: False)
    monkeypatch.setattr(preparo, "ITENS", [("ouvido", "g", "som", "Ouvido", "serve", "Baixar", "", lambda: False)])
    pode = threading.Event()

    def sem_internet():
        pode.wait(5)
        raise OSError("sem internet")
    monkeypatch.setattr(pipeline, "whisper", sem_internet)
    preparo.fazer("ouvido")
    assert preparo.itens()[0]["estado"] == "baixando"
    pode.set()
    for t in threading.enumerate():
        if t is not threading.current_thread() and t.daemon and "_baixar_ouvido" in t.name:
            t.join(5)
    x = preparo.itens()[0]
    assert x["estado"] == "erro" and "sem internet" in x["erro"]
    preparo._ouvido.update(estado="", erro="")


def test_so_abre_endereco_da_lista(monkeypatch):
    import pytest
    import sistema
    abriu = []
    monkeypatch.setattr(sistema, "abrir", abriu.append)
    preparo.fazer("claude")
    assert abriu == ["https://claude.com/claude-code"]
    with pytest.raises(ValueError):
        preparo.fazer("https://outro.site")

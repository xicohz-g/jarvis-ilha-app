"""As telas do PC e do celular: peças iguais nos dois, ícones que existem e nada apontando para o que saiu."""
import re
from pathlib import Path

import pytest

import funcoes
import modelos_funcoes  # noqa: F401
import servidor

B = Path(__file__).resolve().parent.parent
WEB, CEL = B / "web", B / "celular" / "app" / "src" / "main" / "assets"


def ler(p):
    return p.read_text(encoding="utf-8")


@pytest.mark.parametrize("n", ["cena.js", "partes.js", "partes.css", "mascote.js"])
def test_pecas_iguais_no_pc_e_no_celular(n):
    assert ler(WEB / n) == ler(CEL / n), f"copie web/{n} para os assets do celular"


def test_todo_icone_de_funcao_tem_desenho():
    js = ler(WEB / "partes.js")
    tem = set(re.findall(r"(?:^\s+|, )([a-z]+): '<", js, re.M))
    assert set(funcoes.ICONES) <= tem, set(funcoes.ICONES) - tem


def test_nada_aponta_para_o_que_saiu():
    for p in [*WEB.glob("*.js"), *WEB.glob("*.html"), WEB / "app.css", B / "jarvis_ilha.py", B / "jarvis/cerebro.py"]:
        t = ler(p)
        for morto in ("copiados", "gaveta", "meupc", "/api/gravar", "novo_copiado", "GRAVADOR"):
            assert morto not in t, f"{p.name} ainda fala de {morto}"


def test_paginas_do_app_sao_as_que_a_ia_pode_abrir():
    js = ler(WEB / "app.js")
    do_app = set(re.findall(r'\{ id: "([a-z]+)", nome', js))
    assert do_app == {"inicio", "funcoes", "conversa", "trabalhos", "cofre", "memoria", "afazer", "rotinas", "celular", "eu"}
    for p in do_app:
        assert f"PG.{p} = {{" in js, p


def test_abas_do_celular_existem_no_html():
    js, html = ler(CEL / "app.js"), ler(CEL / "index.html")
    for a in ("jarvis", "funcoes", "fazer", "pc", "mais"):
        assert f'id="p-{a}"' in html
    for a in ("jarvis", "funcoes", "fazer", "pc"):
        assert f'data-aba="{a}"' in html
    assert "verTela" not in js and "pararTela" not in js


def test_olha_isso_ja_abre_a_camera_enquanto_a_ia_pensa(monkeypatch, tmp_path):
    import celular_mao
    import visao
    vezes = []
    monkeypatch.setattr(celular_mao, "foto", lambda tela=False, frente=False: (vezes.append(tela), (b"jpg", tmp_path / "Jarvis" / "a.jpg"))[1])
    monkeypatch.setattr(visao, "olhar", lambda p, onde="tela", imagem=None: "uma maçã" if imagem == b"jpg" else "?")
    monkeypatch.setattr(servidor, "publicar", lambda *a, **k: None)
    monkeypatch.setattr(servidor, "ilha", lambda *a, **k: None)
    assert servidor._OLHA.match("Olha isso") and servidor._OLHA.match("olha isso aqui, quanto custa?") and not servidor._OLHA.match("abre a Steam")
    servidor._FOTO_JA[0] = (servidor.time.time(), servidor._FOTOGRAFO.submit(celular_mao.foto))
    assert "uma maçã" in servidor.ao_ferramenta("ver", {"onde": "celular", "pergunta": "o que é?"})
    assert len(vezes) == 1 and servidor._FOTO_JA[0] is None
    servidor.ao_ferramenta("ver", {"onde": "celular"})
    assert len(vezes) == 2, "a segunda pergunta tira outra foto"


def test_a_voz_ao_vivo_recebe_a_imagem_e_as_outras_ias_a_descricao(monkeypatch):
    import cv2
    import numpy as np

    import ferramentas
    import visao
    jpg = cv2.imencode(".jpg", np.zeros((900, 1600, 3), np.uint8))[1].tobytes()
    monkeypatch.setattr(visao, "capturar", lambda onde="tela", tela="": jpg)
    monkeypatch.setattr(visao, "gemini", lambda *a, **k: "uma tela preta")
    monkeypatch.setattr(servidor, "ilha", lambda *a, **k: None)
    v = ferramentas.despachar("ver", {"onde": "tela", "_junto": True}, ao_ferramenta=servidor.ao_ferramenta)
    assert v.jpg[:2] == b"\xff\xd8" and len(v.jpg) < len(jpg) + 9000
    d = ferramentas.despachar("ver", {"onde": "tela"}, ao_ferramenta=servidor.ao_ferramenta)
    assert d == "uma tela preta" and not getattr(d, "jpg", b"")


def test_a_ilha_do_topo_declara_o_que_usa():
    t = ler(WEB / "ilha.html")
    assert re.search(r"let digitar, avisoTimer;", t) and "grav" not in t

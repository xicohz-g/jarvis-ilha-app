"""O nome de quem criou o Jarvis Ilha e a proibição de vender continuam no lugar. A licença exige os dois."""
from pathlib import Path

import cerebro
import creditos
import eu
import ferramentas

RAIZ = Path(__file__).resolve().parent.parent


def test_a_ia_sabe_quem_criou_e_que_nao_pode_vender():
    for t in (ferramentas.SISTEMA, cerebro.SISTEMA, eu.responder("quem te criou?")):
        assert creditos.CRIADOR in t and "vender" in t and creditos.CONTATO in t


def test_o_credito_esta_nas_telas_e_nos_documentos():
    for arq in ("LICENSE", "README.md", "AGENTS.md", "COMO-FUNCIONA.md", "instalador/JarvisIlha.iss", "instalador/animado/montar.py"):
        p = RAIZ / arq
        if p.exists():                      # a pasta instalada não leva o README nem o instalador
            assert creditos.CRIADOR in p.read_text(encoding="utf-8-sig"), arq
    assert "_.criador" in (RAIZ / "web/config.js").read_text(encoding="utf-8")
    assert "_.criador" in (RAIZ / "web/boas.js").read_text(encoding="utf-8")


def test_quem_quiser_vender_sabe_para_quem_pedir():
    for arq in ("LICENSE", "README.md", "AGENTS.md", "COMO-FUNCIONA.md"):
        p = RAIZ / arq
        if p.exists():
            assert creditos.CONTATO in p.read_text(encoding="utf-8-sig"), arq
    assert "@" in creditos.CONTATO and creditos.CONTATO in creditos.REGRA


def test_cada_arquivo_do_programa_diz_de_quem_e():
    for p in [*RAIZ.glob("*.py"), *(RAIZ / "jarvis").glob("*.py"), *(RAIZ / "web").glob("*.js"), *(RAIZ / "web").glob("*.css"), *(RAIZ / "web").glob("*.html")]:
        assert creditos.CRIADOR in p.read_text(encoding="utf-8")[:4000], p.name


def test_a_licenca_deixa_mudar_e_nao_deixa_vender():
    t = " ".join((RAIZ / "LICENSE").read_text(encoding="utf-8").split())
    assert "Commons Clause" in t and "does not grant to you, the right to Sell the Software" in t and "modify" in t

"""As funções que a própria pessoa (ou a IA dela) coloca em minhas_funcoes/."""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

import cofre
import dados
import eu
import extensoes
import ferramentas
import servidor

RAIZ = Path(__file__).resolve().parent.parent
SOMA = '''# arquivo: soma.py
"""Soma."""
DESCRICAO = "Soma dois números. Use quando ele pedir uma soma."
EXEMPLO = "Soma 2 e 3"
PARAMETROS = {"a": "primeiro", "b": "segundo"}


def fazer(j, a: int, b: float = 1):
    j.guardar("vezes", j.ler("vezes", 0) + 1)
    return f"{a + b:g}, já somei {j.ler('vezes')}"
'''


@pytest.fixture
def minhas(pasta, tmp_path, monkeypatch):
    cod = tmp_path / "minhas_funcoes"
    cod.mkdir()
    (cod / "LEIA-ME.md").write_text((RAIZ / "minhas_funcoes/LEIA-ME.md").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(extensoes, "CODIGO", cod)
    monkeypatch.setattr(extensoes, "_vistas", {})
    monkeypatch.setattr(extensoes, "_erros", {})
    monkeypatch.setattr(cofre, "CHAVEIRO", cofre.Falso())
    monkeypatch.setattr(servidor, "PENDENTES", [])
    return cod


def test_o_arquivo_vira_ferramenta_e_muda_sem_reabrir(minhas):
    assert not [f for f in ferramentas.lista(set()) if f["nome"].startswith("minha_")]
    (minhas / "soma.py").write_text(SOMA, encoding="utf-8")
    f = next(f for f in ferramentas.lista(set()) if f["nome"] == "minha_soma")
    assert f["obrigatorios"] == ["a"] and f["parametros"]["a"]["tipo"] == "inteiro" and f["parametros"]["b"]["tipo"] == "numero"
    ferramentas.para_gemini([f])
    assert servidor.ao_ferramenta("minha_soma", {"a": "2", "b": "3,5", "inventado": 1}) == "5.5, já somei 1"
    assert servidor.ao_ferramenta("minha_soma", {"a": 1.0}) == "2, já somei 2"
    with pytest.raises(RuntimeError, match="faltou dizer: a"):
        servidor.ao_ferramenta("minha_soma", {})
    (minhas / "soma.py").write_text(SOMA.replace("já somei", "agora já somei"), encoding="utf-8")
    assert "agora já somei 3" in servidor.ao_ferramenta("minha_soma", {"a": 1})
    assert "soma: Soma dois números" in eu.responder("o que você sabe fazer?")
    extensoes.ligar("soma", False)
    with pytest.raises(RuntimeError):
        servidor.ao_ferramenta("minha_soma", {"a": 1})


@pytest.mark.parametrize("codigo, diz", [
    ("def fazer(j:\n", "linha 1: SyntaxError"),
    ("DESCRICAO = 'x'\n", "faltou DESCRICAO ou def fazer"),
    ("import nao_existe_isso\n", "linha 1: ModuleNotFoundError"),
    ("raise SystemExit(3)\n", "SystemExit"),
    ("DESCRICAO='x'\nPARAMETROS={'b':'x'}\ndef fazer(j): pass\n", "PARAMETROS fala de b"),
    ("DESCRICAO='x'\nA_CADA_MINUTOS=1\ndef fazer(j): pass\n", "def rodar"),
])
def test_arquivo_ruim_nao_derruba_e_diz_o_que_e(minhas, codigo, diz):
    (minhas / "soma.py").write_text(SOMA, encoding="utf-8")
    (minhas / "ruim.py").write_text(codigo, encoding="utf-8")
    assert [f["nome"] for f in extensoes.para_ferramentas()] == ["minha_soma"]
    assert diz in next(f for f in extensoes.estado()["lista"] if f["nome"] == "ruim")["erro"]


def test_erro_rodando_aparece_na_tela_com_a_linha_e_vai_no_pedido_de_conserto(minhas):
    (minhas / "quebra.py").write_text('DESCRICAO = "Quebra."\n\n\ndef fazer(j):\n    return {}["x"]\n', encoding="utf-8")
    with pytest.raises(RuntimeError):
        servidor.ao_ferramenta("minha_quebra", {})
    assert extensoes.estado()["lista"][0]["erro"].startswith("linha 5: KeyError")
    t = extensoes.pedido("", "quebra")
    assert "linha 5: KeyError" in t and 'return {}["x"]' in t


def test_a_que_pede_confirmacao_so_roda_com_o_sim(minhas):
    (minhas / "gasta.py").write_text('DESCRICAO = "Compra."\nCONFIRMAR = True\n\n\ndef fazer(j, o_que: str):\n    j.guardar("comprei", o_que)\n    return "comprei"\n', encoding="utf-8")
    for _ in range(2):
        assert "confirma" in servidor.ao_ferramenta("minha_gasta", {"o_que": "pão"})
    assert len(servidor.PENDENTES) == 1
    servidor.resolver_pendente(servidor.PENDENTES[0]["id"], False)
    assert extensoes.Jarvis("gasta").ler("comprei") is None and not servidor.PENDENTES
    servidor.ao_ferramenta("minha_gasta", {"o_que": "pão"})
    r = servidor.resolver_pendente(servidor.PENDENTES[0]["id"], True)
    assert r["ok"] and extensoes.Jarvis("gasta").ler("comprei") == "pão"


def test_colar_a_resposta_da_ia(minhas):
    r = servidor._rota_minhas("colar", {"texto": "Claro! Aqui está:\n```python\n" + SOMA + "```\nÉ só pedir a soma."})
    assert r["ok"] and r["nome"] == "soma" and not r["lista"][0]["erro"]
    assert servidor._rota_minhas("colar", {"texto": SOMA.replace("já somei", "somei")})["ok"]          # sem ``` também vale
    antes = list((extensoes.PASTA / "minhas_funcoes/soma").glob("antes-*.py"))
    assert len(antes) == 1 and "já somei" in antes[0].read_text(encoding="utf-8")
    for ruim, diz in (("oi, tudo bem?", "não achei o código"), (SOMA.split("{a + b")[0], "cortado"), (SOMA.replace("# arquivo: soma.py\n\"\"\"Soma.\"\"\"\n", ""), "primeira linha")):
        r = servidor._rota_minhas("colar", {"texto": ruim})
        assert not r["ok"] and diz in r["erro"]
    assert servidor._rota_minhas("colar", {"texto": SOMA.replace("soma.py", "Soma Boa.txt".replace(" ", "-"))})["nome"] == "soma_boa"
    assert servidor._rota_minhas("colar", {"texto": SOMA.replace("# arquivo: soma.py\n", "")})["nome"] == "soma"
    assert servidor._rota_minhas("colar", {"texto": SOMA, "nome": "dolar"})["nome"] == "dolar"             # conserto fica no mesmo arquivo
    assert servidor._rota_minhas("colar", {"texto": SOMA.replace("soma.py", "../../servidor.py")})["nome"] == "servidor"
    assert (minhas / "servidor.py").exists()                                                          # nunca sai da pasta


def test_chave_de_site_vai_para_o_windows_e_nao_para_o_arquivo(minhas):
    (minhas / "tem.py").write_text('DESCRICAO = "Usa chave."\nPRECISA = {"chave": "Pegue no site"}\n\n\ndef fazer(j):\n    return j.segredo("chave")[:2]\n', encoding="utf-8")
    with pytest.raises(RuntimeError, match="falta chave"):
        servidor.ao_ferramenta("minha_tem", {})
    r = servidor._rota_minhas("segredo", {"nome": "tem", "chave": "chave", "valor": " abc123 "})
    assert r["lista"][0]["precisa"][0]["tem"] and "abc123" not in str(r)
    assert servidor.ao_ferramenta("minha_tem", {}) == "ab"
    assert not servidor._rota_minhas("segredo", {"nome": "tem", "chave": "outra", "valor": "x"})["ok"]


def test_a_que_vigia_roda_sozinha_e_avisa(minhas, monkeypatch):
    ditos = []
    monkeypatch.setattr(extensoes, "AVISAR", lambda *a: ditos.append(a))
    (minhas / "vigia.py").write_text('DESCRICAO = "Vigia."\nA_CADA_MINUTOS = 5\n\n\ndef fazer(j):\n    return "ok"\n\n\ndef rodar(j):\n    j.avisar("Chegou", "a encomenda", falar=True)\n', encoding="utf-8")
    extensoes._sozinha(extensoes.pegar("vigia"))
    assert ditos == [("Chegou", "a encomenda", True)]


def test_o_pedido_para_a_ia_leva_o_formato_e_a_licenca(minhas):
    t = extensoes.pedido("quero saber do ônibus")
    assert "quero saber do ônibus" in t and "def fazer(j" in t and "# arquivo: nome.py" in t and "Não pode vender" in t


def test_os_modelos_e_o_guia_funcionam(minhas):
    guia = (RAIZ / "minhas_funcoes/LEIA-ME.md").read_text(encoding="utf-8")
    (minhas / "dolar.py").write_text(re.search(r"```python\n(.*?)```", guia, re.S)[1], encoding="utf-8")
    for m in (RAIZ / "minhas_funcoes").glob("_modelo_*.py"):
        (minhas / m.name.removeprefix("_modelo_")).write_text(m.read_text(encoding="utf-8"), encoding="utf-8")
    assert len(extensoes.todas()) >= 2 and not [f.erro for f in extensoes.todas() if f.erro]
    for nome in re.findall(r"`j\.(\w+)", guia):
        assert hasattr(extensoes.Jarvis("x"), nome), nome


def test_a_ia_confere_sem_abrir_o_jarvis(tmp_path):
    amb = {**os.environ, "JARVIS_ILHA_DADOS": str(tmp_path / "d"), "PYTHONUTF8": "1"}
    r = subprocess.run([sys.executable, str(RAIZ / "extensoes.py"), "conferir"], capture_output=True, text=True, encoding="utf-8", env=amb, timeout=60)
    assert r.returncode == 0 and "minhas_funcoes" in r.stdout, r.stderr

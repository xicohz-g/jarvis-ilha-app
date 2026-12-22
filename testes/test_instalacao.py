"""O instalador: traz os dados sem estragar a cópia antiga e só mexe no que é do Jarvis."""
from pathlib import Path

import instalacao


def _velha(tmp_path):
    v = tmp_path / "agente" / "jarvis-ilha"
    (v / "dados" / "bin").mkdir(parents=True)
    (v / "servico.py").write_text("")
    for n, t in {"estado.json": "{}", "funcoes.json": "[1]", "celular.json": "{}", "nucleo.token": "t", "nucleo.log": "x", "bin/cloudflared.exe": "x"}.items():
        (v / "dados" / n).write_text(t)
    (tmp_path / "agente/jarvis-x/motor/config").mkdir(parents=True)
    (tmp_path / "agente/jarvis-x/nucleo/.venv").mkdir(parents=True)
    (tmp_path / "agente/jarvis-x/motor/config/api_keys.json").write_text("{}")
    return v


def test_traz_os_dados_uma_vez(tmp_path):
    v, n = _velha(tmp_path), tmp_path / "nova"
    (n / "dados" / "bin").mkdir(parents=True)
    assert instalacao.trazer(v, n)
    assert {p.name for p in (n / "dados").iterdir()} == {"bin", "estado.json", "funcoes.json", "celular.json", "raiz.txt"}
    assert (n / "dados/raiz.txt").read_text() == str(tmp_path / "agente") and (v / "dados/estado.json").exists()
    (n / "dados/estado.json").write_text('{"novo": 1}')
    assert not instalacao.trazer(v, n) and "novo" in (n / "dados/estado.json").read_text()      # atualizar não passa por cima
    assert not instalacao.trazer(None, n) and not instalacao.trazer(n, n)


def test_so_para_processo_do_jarvis(tmp_path):
    b = [Path("C:/Jarvis Ilha")]
    assert instalacao._do_jarvis(["pythonw.exe", '"C:/Jarvis Ilha/servico.py"'], b)
    assert instalacao._do_jarvis(["python.exe", "C:/Jarvis Ilha/nucleo.py", "--x"], b)
    assert not instalacao._do_jarvis(["python.exe", "C:/outro/servico.py"], b)
    assert not instalacao._do_jarvis(["python.exe", "-m", "http.server"], b)


def test_acha_a_antiga_pela_tarefa(tmp_path, monkeypatch):
    v = _velha(tmp_path)
    import servico
    xml = servico.xml_tarefa("PC\\eu", "pythonw.exe", str(v / "servico.py"), str(v))
    monkeypatch.setattr(instalacao.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0, "stdout": xml})())
    assert instalacao.base_antiga() == v


def test_para_o_tunel_so_o_da_pasta_dele():
    b = [Path("C:/Jarvis Ilha")]
    assert instalacao._do_jarvis(["C:/Jarvis Ilha/dados/bin/cloudflared.exe", "tunnel"], b)
    assert not instalacao._do_jarvis(["C:/outro/cloudflared.exe", "tunnel"], b)
    assert not instalacao._do_jarvis(["notepad.exe", "C:/Jarvis Ilha/servico.py"], b) and not instalacao._do_jarvis([], b)


def test_arquivo_preso_nao_para_a_instalacao(tmp_path, monkeypatch):
    v, n = _velha(tmp_path), tmp_path / "nova"
    certo = instalacao.shutil.copytree

    def preso(a, b, **k):
        certo(a, b, **k)
        raise instalacao.shutil.Error([("x", "y", "em uso")])
    monkeypatch.setattr(instalacao.shutil, "copytree", preso)
    assert instalacao.trazer(v, n) and (n / "dados/raiz.txt").exists()

"""O instalador: traz os dados sem estragar a cópia antiga e só mexe no que é do Jarvis."""
import os
import subprocess
import sys
from pathlib import Path

import instalacao
import onde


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
    assert instalacao._do_jarvis(["C:/Jarvis Ilha/bin/cloudflared.exe", "tunnel"], b)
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


def _escolhe(app, pasta):
    (app / "onde.txt").write_text(str(pasta) + "\n", encoding="utf-8-sig")      # o Inno grava assim, com BOM e linha no fim


def test_pasta_escolhida_no_instalador(tmp_path):
    app, minha = tmp_path / "app", tmp_path / "Meus Dados ção"
    app.mkdir()
    assert onde.achar(app) == app / "dados"
    _escolhe(app, minha)
    assert onde.achar(app) == minha


def test_trocar_a_pasta_leva_os_dados_junto(tmp_path):
    app, antes, nova = tmp_path / "app", tmp_path / "antes", tmp_path / "nova"
    for p in (app, antes, nova):
        p.mkdir()
    (antes / "estado.json").write_text('{"a": 1}')
    (antes / "cofre.json").write_text("{}")
    (app / "onde-antes.txt").write_text(str(antes), encoding="utf-8-sig")
    _escolhe(app, nova)
    assert instalacao.trazer(None, app) and (nova / "cofre.json").exists() and (antes / "estado.json").exists()
    assert (nova / "raiz.txt").read_text() == "" if (nova / "raiz.txt").exists() else True


def test_sai_de_dentro_do_programa_para_a_pasta_nova(tmp_path):
    app, nova = tmp_path / "app", tmp_path / "nova"
    (app / "dados").mkdir(parents=True)
    (app / "dados/estado.json").write_text('{"v": 31}')
    _escolhe(app, nova)
    assert instalacao.trazer(None, app) and "31" in (nova / "estado.json").read_text()


def test_pasta_que_ja_tem_dados_vale_mais(tmp_path):
    app, nova = tmp_path / "app", tmp_path / "nova"
    (app / "dados").mkdir(parents=True)
    nova.mkdir()
    (app / "dados/estado.json").write_text("{}")
    (nova / "estado.json").write_text('{"meu": 1}')
    _escolhe(app, nova)
    assert not instalacao.trazer(None, app) and "meu" in (nova / "estado.json").read_text()


def test_nenhum_modulo_guarda_fora_da_pasta_escolhida(tmp_path):
    """Com outra pasta escolhida, todo mundo grava nela."""
    cod = ("import sys; sys.path[:0] = ['.', 'jarvis']\nimport onde, dados, cofre, fila, gerente, ias_web, navegador, nucleo, orcamento, registro, tunel, celular_portao, maos, politica, habilidades\n"
           "for m in (dados, cofre, fila, gerente, ias_web, navegador, nucleo, orcamento, registro, tunel, celular_portao):\n"
           "    assert m.PASTA == onde.DADOS, m\n"
           "assert maos.PASTA_DADOS == politica.PASTA_DADOS == onde.DADOS and onde.DADOS in habilidades.PASTAS[1].parents or onde.DADOS in habilidades.PASTAS[0].parents\n"
           "print(onde.DADOS)")
    r = subprocess.run([sys.executable, "-c", cod], capture_output=True, text=True, cwd=onde.BASE, env={**os.environ, "JARVIS_ILHA_DADOS": str(tmp_path)})
    assert r.returncode == 0 and str(tmp_path) in r.stdout, r.stderr


def test_nada_ligado_ao_banco_de_ninguem():
    """O Jarvis Ilha não conversa com banco de dados nem site do autor."""
    for a in [*onde.BASE.glob("*.py"), *(onde.BASE / "jarvis").glob("*.py"), *(onde.BASE / "web").glob("*.*")]:
        t = a.read_text(encoding="utf-8", errors="ignore").lower()
        assert not any(x in t for x in ("supabase", "vercel.app", "firebaseio")), a.name


def test_as_funcoes_da_pessoa_vao_para_a_pasta_nova(tmp_path):
    velha, nova = tmp_path / "velha", tmp_path / "nova"
    for p, arqs in ((velha, {"dolar.py": "do dono", "_modelo_dolar.py": "x", "treino.py": "velho"}), (nova, {"treino.py": "novo"})):
        (p / "minhas_funcoes").mkdir(parents=True)
        for n, c in arqs.items():
            (p / "minhas_funcoes" / n).write_text(c, encoding="utf-8")
    assert instalacao.trazer_funcoes(velha, nova) == 1 and instalacao.trazer_funcoes(nova, nova) == 0
    assert sorted(a.name for a in (nova / "minhas_funcoes").iterdir()) == ["dolar.py", "treino.py"]
    assert (nova / "minhas_funcoes/treino.py").read_text(encoding="utf-8") == "novo"

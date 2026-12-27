"""A caixa onde as funções da pessoa rodam: o que ela segura de verdade, com processos de verdade."""
import http.server
import os
import threading
import time
from pathlib import Path

import pytest

import caixa
import cofre
import extensoes
import servidor
from test_extensoes import SOMA, minhas  # noqa: F401


def _faz(minhas, corpo, extra="", args=None, permitir=False):  # noqa: F811
    (minhas / "xis.py").write_text(f'DESCRICAO = "x"\n{extra}\n\n\ndef fazer(j, a: str = ""):\n    ' + corpo.replace("\n", "\n    ") + "\n", encoding="utf-8")
    if permitir:
        extensoes.permitir("xis", True)
    return servidor.ao_ferramenta("minha_xis", args or {})


@pytest.mark.parametrize("corpo, diz", [
    ('import subprocess\nsubprocess.run(["cmd", "/c", "echo oi"])', "programas"),
    ('import os\nos.system("echo oi")', "programas"),
    ('import os\nos.startfile("calc")', "programas"),
    ('import ctypes\nctypes.WinDLL("user32")', "programas"),
    ('import cofre\nreturn "peguei"', "No module"),
    ('import urllib.request\nurllib.request.urlopen("http://127.0.0.1:8795/estado", timeout=3)', "Jarvis|programas|rede_local"),
    ('from pathlib import Path\nreturn str(list((Path.home() / "Desktop").iterdir()))', "arquivos"),
    ('from pathlib import Path\n(Path.home() / "peguei.txt").write_text("x")', "arquivos"),
    ('j.abrir(str(j.pasta / "virus.bat"))', "programas"),
    ('j._f', "_f"),
])
def test_sem_permissao_nao_sai_da_caixa(minhas, corpo, diz):  # noqa: F811
    with pytest.raises(RuntimeError, match=diz):
        _faz(minhas, corpo)
    assert not (Path.home() / "peguei.txt").exists()


def test_o_windows_segura_mesmo_sem_o_vigia(minhas, tmp_path, monkeypatch):  # noqa: F811
    """Tira o vigia do Python e confere que a integridade baixa sozinha impede escrever fora."""
    sem = tmp_path / "filha.py"
    sem.write_text(caixa.FILHA.read_text(encoding="utf-8").replace("        vigiar(p)\n", ""), encoding="utf-8")
    monkeypatch.setattr(caixa, "FILHA", sem)
    fora = tmp_path / "fora.txt"
    with pytest.raises(RuntimeError, match="Permission|Errno 13"):
        _faz(minhas, f"open({str(fora)!r}, 'w').write('x')")
    with pytest.raises(RuntimeError):
        _faz(minhas, 'import subprocess\nsubprocess.run(["cmd", "/c", "echo oi"], check=True)')
    assert not fora.exists()


def test_senhas_e_dados_do_jarvis_ficam_fechados_ate_com_permissao(minhas):  # noqa: F811
    segredo = extensoes.PASTA / "estado.json"
    segredo.write_text("{}", encoding="utf-8")
    with pytest.raises(RuntimeError, match="senhas ou dados do Jarvis"):
        _faz(minhas, f"return open({str(segredo)!r}).read()", 'PERMISSOES = ["arquivos", "programas"]', permitir=True)


def test_permissao_so_vale_depois_do_sim_e_cai_se_pedir_mais(minhas, tmp_path):  # noqa: F811
    alvo = tmp_path / "nota.txt"
    corpo = f"open({str(alvo)!r}, 'w').write('oi')\nreturn 'escrevi'"
    with pytest.raises(RuntimeError, match="pede a sua permissão"):
        _faz(minhas, corpo, 'PERMISSOES = ["arquivos"]')
    assert _faz(minhas, corpo, 'PERMISSOES = ["arquivos"]', permitir=True) == "escrevi" and alvo.read_text() == "oi"
    with pytest.raises(RuntimeError, match="abrir programas"):
        _faz(minhas, corpo, 'PERMISSOES = ["arquivos", "programas"]')
    (minhas / "xis.py").write_text('DESCRICAO="x"\nPERMISSOES=["tudo"]\ndef fazer(j): pass\n', encoding="utf-8")
    assert "PERMISSOES só aceita" in extensoes.estado()["lista"][0]["erro"]


def test_a_pasta_dela_a_ia_e_a_internet_funcionam(minhas, monkeypatch):  # noqa: F811
    monkeypatch.setattr(extensoes.Jarvis, "perguntar", lambda self, t: "resposta para " + t)
    assert _faz(minhas, '(j.pasta / "a.txt").write_text("oi")\nreturn (j.pasta / "a.txt").read_text() + " " + j.perguntar("isto") + " " + str(j.ler("nada", 7))') == "oi resposta para isto 7"
    with pytest.raises(RuntimeError, match="gaierror|getaddrinfo|resolve"):        # sai para a rede: quem recusa é o DNS, não a caixa
        _faz(minhas, 'import httpx\nhttpx.get("https://nao-existe.invalid", timeout=5)')


def test_servidor_da_casa_so_com_permissao(minhas):  # noqa: F811
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"tv ligada")

        def log_message(self, *a):
            pass
    s = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    corpo = f'import urllib.request\nreturn urllib.request.urlopen("http://127.0.0.1:{s.server_port}", timeout=5).read().decode()'
    try:
        with pytest.raises(RuntimeError, match="rede_local"):
            _faz(minhas, corpo)
        assert _faz(minhas, corpo, 'PERMISSOES = ["rede_local"]', permitir=True) == "tv ligada"
    finally:
        s.shutdown()
        s.server_close()


def test_a_que_trava_ou_come_memoria_e_encerrada(minhas, monkeypatch):  # noqa: F811
    monkeypatch.setitem(caixa.PRAZO, "fazer", 2)
    t = time.time()
    with pytest.raises(RuntimeError, match="demorou demais"):
        _faz(minhas, "while True: pass")
    assert time.time() - t < 8
    monkeypatch.setitem(caixa.PRAZO, "fazer", 20)
    monkeypatch.setattr(caixa, "MEMORIA", 200 * 2**20)
    with pytest.raises(RuntimeError, match="MemoryError|parou no meio"):
        _faz(minhas, "return len(bytearray(900 * 2**20))")
    assert not caixa._vivas


def test_parar_todas_encerra_no_meio(minhas):  # noqa: F811
    erro = []

    def roda():
        try:
            _faz(minhas, "import time\ntime.sleep(30)")
        except RuntimeError as e:
            erro.append(str(e))
    th = threading.Thread(target=roda)
    th.start()
    fim = time.time() + 15
    n = 0
    while not n and time.time() < fim:
        time.sleep(0.3)
        n = caixa.parar_todas() if any(True for _ in caixa._vivas) and extensoes._vistas else 0
    th.join(10)
    assert erro and not th.is_alive()


def test_chave_de_ambiente_nao_vai_junto(minhas, monkeypatch):  # noqa: F811
    monkeypatch.setenv("GEMINI_API_KEY", "segredo-123")
    assert "segredo" not in _faz(minhas, "import os\nreturn str(dict(os.environ))")


def test_versoes_vao_e_voltam(minhas):  # noqa: F811
    extensoes.colar(SOMA)
    extensoes.colar(SOMA.replace("já somei", "SOMEI"))
    assert "SOMEI" in servidor.ao_ferramenta("minha_soma", {"a": 1})
    assert len(extensoes.estado()["lista"][0]["versoes"]) == 1
    r = servidor._rota_minhas("voltar", {"nome": "soma"})
    assert r["ok"] and "já somei" in servidor.ao_ferramenta("minha_soma", {"a": 1})
    assert "SOMEI" in extensoes._pasta_versoes("soma").joinpath(extensoes.versoes("soma")[0]["id"] + ".py").read_text(encoding="utf-8")      # voltar também dá para desfazer
    assert not servidor._rota_minhas("voltar", {"nome": "soma", "versao": "../../x"})["ok"]


def test_ele_escreve_testa_conserta_e_so_entao_guarda(minhas, monkeypatch):  # noqa: F811
    boa = SOMA.replace('PARAMETROS =', 'TESTE = {"a": 2}\nPARAMETROS =')
    ruim = boa.replace("{a + b:g}", "{a + c:g}")
    respostas, pedidos = [ruim, f"```python\n{boa}```"], []
    monkeypatch.setattr(extensoes, "IA", lambda t: pedidos.append(t) or respostas.pop(0))
    r = extensoes.inventar("somar dois números")
    assert r["nome"] == "soma" and r["testada"] and r["resultado"].startswith("3") and "NameError" in pedidos[1]
    assert servidor.ao_ferramenta("minha_soma", {"a": 5}).startswith("6")
    monkeypatch.setattr(extensoes, "IA", lambda t: ruim)
    with pytest.raises(RuntimeError, match="tentei 3 vezes"):
        extensoes.inventar("estragar", "soma")
    assert servidor.ao_ferramenta("minha_soma", {"a": 5}).startswith("6")            # a que funcionava continua


def test_funcao_nova_que_pede_permissao_espera_o_sim(minhas, monkeypatch):  # noqa: F811
    monkeypatch.setattr(extensoes, "IA", lambda t: '# arquivo: abre.py\nDESCRICAO = "Abre."\nPERMISSOES = ["programas"]\n\n\ndef fazer(j):\n    import subprocess\n    return subprocess.run(["cmd", "/c", "echo oi"], capture_output=True, text=True).stdout.strip()\n')
    servidor._aprender("abrir programas")
    p = servidor.PENDENTES[-1]
    assert p["tipo"] == "permitir" and "abrir programas" in p["titulo"]
    with pytest.raises(RuntimeError, match="permissão"):
        servidor.ao_ferramenta("minha_abre", {})
    servidor.resolver_pendente(p["id"], True)
    assert servidor.ao_ferramenta("minha_abre", {}) == "oi"

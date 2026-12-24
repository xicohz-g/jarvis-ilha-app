import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "jarvis")]

import recursos  # noqa: E402


def test_listar_apps_sem_duplicatas(tmp_path):
    (tmp_path / "A.lnk").write_text("x")
    sub = tmp_path / "Pasta"
    sub.mkdir()
    (sub / "a.lnk").write_text("x")
    (sub / "Desinstalar A.lnk").write_text("x")
    (tmp_path / "x.txt").write_text("x")
    apps = recursos.listar_apps([tmp_path])
    assert [a["nome"] for a in apps] == ["A"]


def _mapa(n_apps=3, contas=None):
    return {
        "pc": {"nome": "PC", "ram_gb": 16, "monitores": 2},
        "apps": [{"nome": f"App {i}", "caminho": f"C:/x/{i}.lnk"} for i in range(n_apps)],
        "navegadores": ["Brave", "Edge"],
        "ias": {"claude_code": {"ok": True, "caminho": "C:/claude"}, "ollama": {"ok": False, "modelos": []}},
        "conexoes": ["e-mail"],
        "contas": contas or [],
        "atualizado": 0,
    }


def test_resumo_cabe_no_limite():
    texto = recursos.resumo(_mapa(300))
    assert len(texto) <= 1400
    assert "Claude Code" in texto


def test_resumo_mostra_contas():
    texto = recursos.resumo(_mapa(contas=[{"site": "Hotmart", "para": "vendas"}]))
    assert "Hotmart" in texto and "vendas" in texto

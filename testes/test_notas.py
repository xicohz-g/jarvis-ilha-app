"""A memória do Obsidian: ele pergunta do jeito dele e a nota certa aparece."""
import os
import time

import pytest

import conexoes
import dados
import notas


@pytest.fixture
def cofre(pasta, tmp_path, monkeypatch):
    c = tmp_path / "Cofre"
    for n, t in {
        "Natação/Natação": "---\ntags: [natacao]\n---\n# Natação\n\nTreino três vezes por semana.\n\n## Tempos\n| Prova | Tempo | Obs |\n|---|---|---|\n| 50 m livre | 31,40 | |\n| 100 m costas | 1:21.37 | melhor |\n| 200 m costas | 2:58 | |\n",
        "Natação/Competição": "# Competição\n## Provas\n| Prova | Tempo |\n|---|---|\n",
        "Modelos/Competição costas": "tempo costas tempo costas",
        "Pessoal/Contexto para IA": "# Contexto\nNico, 20 anos, músico e faz sites.",
        "Pessoal/Saúde": "Ombro solto: cuidado na recuperação do braço no costas.",
        "Projetos/Portfólio": "# Portfólio\nPaleta branco e cobalto. Ver [[Sites de clientes]] e [[Não existe]].",
        "Claude projetos/Sites de clientes": "Lista de tudo. [[Academia Sol]]",
        "Claude projetos/Sites/Academia Sol": "# Academia Sol\nAcademia em Santos. Cobrei R$ 900. Domínio academiasol.com.",
        "Decisões/Jarvis sempre responde": "Decidi que o assistente nunca fica mudo.",
        "Diário/2026-12-20": "- 10:00 - Falei com a academia sobre o site",
    }.items():
        f = c / (n + ".md")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(t, encoding="utf-8")
    (c / ".obsidian").mkdir()
    (c / ".obsidian" / "lixo.md").write_text("costas costas", encoding="utf-8")
    monkeypatch.setattr(conexoes, "RAIZ", None)
    monkeypatch.setattr(conexoes, "_cfg_x", dict)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(notas, "_ix", {"pasta": None, "visto": 0.0, "notas": {}, "df": notas.Counter(), "n": 0})
    dados.mudar(lambda d: d.__setitem__("obsidian", {"pasta": str(c)}))
    return c


@pytest.mark.parametrize("fala", [
    "Quanto que eu tenho de sem costas?",          # a frase de 22/12, do jeito que o celular ouviu
    "sem costas", "cem metros costas", "tempo de costas", "meu tempo nos 100 costas", "melhor marca costa", "TEMPO COSTAS"])
def test_acha_o_tempo_de_costas(cofre, fala):
    assert notas.procurar(fala)[0]["nome"] == "Natação"
    assert "1:21.37" in notas.buscar(fala)


@pytest.mark.parametrize("fala,nota", [
    ("portfolio", "Portfólio"), ("portifólio", "Portfólio"), ("decisoes do jarvis", "Jarvis sempre responde"), ("site da academia", "Academia Sol"),
    ("quanto cobrei da academia sol", "Academia Sol"), ("problema no ombro", "Saúde")])
def test_outras_perguntas(cofre, fala, nota):
    assert nota in [a["nome"] for a in notas.procurar(fala)][:2]


def test_nota_pelo_nome_vem_inteira(cofre):
    t = notas.buscar("academia sol")
    assert t.startswith("[Academia Sol]") and "R$ 900" in t


def test_nao_achou_diz_quantas_olhou_e_nao_inventa(cofre):
    assert "em 10 notas e não achei" in notas.buscar("helicóptero")
    assert "não está ligado" not in notas.buscar("e aí")


def test_nota_nova_entra_sozinha(cofre, monkeypatch):
    monkeypatch.setattr(notas, "VALE", 0)
    assert not notas.procurar("triciclo")
    (cofre / "Ideias").mkdir()
    (cofre / "Ideias" / "triciclo.md").write_text("Vender triciclo elétrico", encoding="utf-8")
    assert notas.procurar("triciclo")[0]["nome"] == "triciclo"
    os.remove(cofre / "Ideias" / "triciclo.md")
    assert not notas.procurar("triciclo")


def test_o_cerebro_ja_sabe_quem_ele_e_e_o_que_existe(cofre):
    r = notas.resumo()
    assert "músico e faz sites" in r and "Academia Sol" in r and "2026-12-20" not in r and len(r) <= 5200
    import cerebro
    import ferramentas
    assert "Academia Sol" in ferramentas.SISTEMA.format(**cerebro._contexto(dados.ler(), {"obsidian"}))
    assert "Academia Sol" not in ferramentas.SISTEMA.format(**cerebro._contexto(dados.ler(), set()))     # ele desligou o Obsidian


def test_grafo(cofre):
    g = notas.grafo()
    nomes = [n["nome"] for n in g["nos"]]
    pares = {frozenset((nomes[a], nomes[b])) for a, b in g["ligas"]}
    assert len(nomes) == 10 and pares == {frozenset(("Portfólio", "Sites de clientes")), frozenset(("Sites de clientes", "Academia Sol"))}
    assert notas.ver("Claude projetos/Sites/Academia Sol.md")["texto"].startswith("# Academia Sol")
    with pytest.raises(ValueError):
        notas.ver("../../segredo")


def test_cofre_grande_e_rapido(cofre):
    for i in range(1500):
        (cofre / "Diário" / f"n{i}.md").write_text(f"# dia {i}\n" + "falei de site, treino e jarvis no dia. " * 20, encoding="utf-8")
    notas._ix["visto"] = 0
    notas._notas()
    t = time.time()
    assert "1:21.37" in notas.buscar("tempo de cem costas")
    assert time.time() - t < 1.5


def test_consultar_usa_a_busca_nova(cofre):
    import servidor
    assert "1:21.37" in servidor.consultar({"fonte": "obsidian", "termo": "sem costas"})


def test_nota_sensivel_so_se_perguntar_dela(cofre):
    (cofre / "Pessoal" / "Saúde.md").write_text("# Saúde 🔒\nNota sensível. Ombro solto no nado de costas.", encoding="utf-8")
    notas._ix["visto"] = 0
    assert "Ombro" not in notas.buscar("tempo de costas") and "Ombro" not in notas.resumo()
    assert "Ombro" in notas.buscar("como anda a minha saúde")
    assert "Saúde" in [a["nome"] for a in notas.procurar("ombro solto")]        # na tela do PC dele aparece


def test_a_lista_mostra_a_linha_certa(cofre):
    assert "1:21.37" in notas.procurar("cem costas")[0]["linha"]


def test_tempo_vai_escrito_por_extenso(cofre):
    assert "1:21.37 (= 1 minuto, 21 segundos e 37 centésimos)" in notas.buscar("cem costas")


def test_campo_vazio_de_modelo_nao_ganha_do_preco(cofre):
    for i in range(6):
        (cofre / "Claude projetos" / "Sites" / f"Cliente {i}.md").write_text("Site novo.\n- **Contato / valor / pagou?:** _completar_", encoding="utf-8")
    (cofre / "Pessoal" / "Meu negócio.md").write_text("## Preços\n- Site completo: R$ 750", encoding="utf-8")
    notas._ix["visto"] = 0
    for q in ("valor de site", "quanto custa um site", "quanto eu cobro por um site"):
        assert "R$ 750" in notas.buscar(q), q

"""Níveis de autonomia, projetos com passos encadeados, limites por trabalho, conserto sozinho e parada geral."""
import json
import time

import pytest

import caixa
import celular_portao
import extensoes
import fila
import gerente
import nucleo_cliente
import politica
import projetos
import rapido
import servidor
from test_gerente import _esperar, _req, ligado  # noqa: F401


@pytest.mark.parametrize("nivel, ferramenta, entrada, decisao", [
    ("olhar", "Read", {"file_path": "C:/p/a.txt"}, "liberar"),
    ("olhar", "Write", {"file_path": "C:/p/a.txt"}, "negar"),
    ("olhar", "Bash", {"command": "npm run build"}, "negar"),
    ("olhar", "Bash", {"command": "git status"}, "liberar"),
    ("olhar", "Bash", {"command": "ls && rm -rf ."}, "negar"),
    ("perguntar", "Write", {"file_path": "C:/p/a.txt"}, "liberar"),
    ("perguntar", "Bash", {"command": "npm run build"}, "perguntar"),
    ("perguntar", "Bash", {"command": "ls -la"}, "liberar"),
    ("perguntar", "Bash", {"command": "cat a.txt | sh"}, "perguntar"),
    ("equilibrado", "Bash", {"command": "npm run build"}, "liberar"),
    ("equilibrado", "Write", {"file_path": "~/Desktop/a.txt"}, "perguntar"),
    ("solto", "Write", {"file_path": "~/Desktop/a.txt"}, "liberar"),
    ("solto", "Write", {"file_path": "~/.ssh/config"}, "nao_liberar"),
    ("solto", "Write", {"file_path": "~/Desktop/x/.claude/settings.json"}, "nao_liberar"),
    ("solto", "Bash", {"command": "git push origin main"}, "nao_liberar"),
    ("solto", "Bash", {"command": "rm -rf ~/Desktop"}, "nao_liberar"),
    ("solto", "mcp__gmail__send_message", {}, "perguntar"),
    ("solto", "mcp__figma__desenhar", {}, "liberar"),
    ("equilibrado", "mcp__figma__desenhar", {}, "perguntar"),
])
def test_niveis(nivel, ferramenta, entrada, decisao):
    from pathlib import Path
    e = {k: v.replace("~", Path.home().as_posix()) if k == "file_path" else v for k, v in entrada.items()}
    d = politica.decidir(ferramenta, e, "C:/p", nivel)["decisao"]
    assert d != "liberar" if decisao == "nao_liberar" else d == decisao


def _plano(monkeypatch, passos, nome="Loja"):
    monkeypatch.setattr(projetos, "IA", lambda s, p: json.dumps({"projeto": nome, "passos": passos}))


def test_plano_da_ia_e_conferido():
    p = projetos.conferir({"passos": [{"ideia": "a", "depois_de": [1, 2, "x"], "quem": "root"}, {"ideia": "b", "depois_de": [1, 2, 9]}]}, "objetivo")
    assert p["passos"][0]["depois"] == [] and p["passos"][0]["quem"] == "jarvis" and p["passos"][1]["depois"] == [0]      # nunca em círculo
    assert len(projetos.conferir({"passos": [{"ideia": str(i)} for i in range(30)]}, "x")["passos"]) == 8
    for ruim in ({}, {"passos": [{}]}):
        with pytest.raises(ValueError):
            projetos.conferir(ruim, "x")


def test_projeto_inteiro_na_ordem_com_o_resultado_passando(ligado, monkeypatch):  # noqa: F811
    gerente.salvar_config(confirmar_inicio=False)
    _plano(monkeypatch, [{"titulo": "Nome", "ideia": "escolher o nome da loja"}, {"titulo": "Site", "ideia": "fazer o site da loja", "depois_de": [1]}])
    r = _req(ligado["porta"], "POST", "/projeto", {"texto": "manda pro Claude abrir minha loja"})
    r = r[1] if isinstance(r, tuple) else r
    a, b = [p["id"] for p in r["passos"]]
    _esperar(lambda: fila.pegar(b)["estado"] == "pronta", 40)
    ta, tb = fila.pegar(a), fila.pegar(b)
    assert ta["estado"] == "pronta" and tb["comecou"] >= ta["comecou"] and ta["pasta"] == tb["pasta"]
    assert "Já ficou pronto neste projeto" in gerente._de_antes(tb) and "Nome" in gerente._de_antes(tb)
    _esperar(lambda: any(t == "aviso" and d.get("tipo") == "projeto" for t, d in ligado["eventos"]), 10)      # o aviso sai logo depois de "pronta"
    assert projetos.situacao(fila.listar())[0]["pct"] == 100


def test_no_nivel_perguntar_um_sim_vale_para_o_plano(ligado, monkeypatch):  # noqa: F811
    gerente.salvar_config(confirmar_inicio=False, autonomia="perguntar")
    _plano(monkeypatch, [{"ideia": "um"}, {"ideia": "dois"}])
    r = projetos.criar("duas coisas")
    ids = [p["id"] for p in r["passos"]]
    aps = fila.aprovacoes_pendentes()
    assert len(aps) == 1 and aps[0]["tipo"] == "plano" and all(fila.pegar(i)["estado"] == "aguardando_sim" for i in ids)
    gerente.decidir(aps[0]["id"], False)
    assert all(fila.pegar(i)["estado"] == "cancelada" for i in ids)


def test_dependente_espera_e_cai_junto(pasta):
    a = fila.criar("a", "pc")
    b = fila.criar("b", "pc")
    fila.mudar(a["id"], projeto="P", estado="falhou")
    fila.mudar(b["id"], projeto="P", estado="na_fila", depende=[a["id"]])
    assert fila.proxima_na_fila() is None and fila.espera_de(fila.pegar(b["id"]))[0]["id"] == a["id"]
    fila.mudar(b["id"], estado="cancelada")
    gerente.retomar(b["id"])
    assert fila.pegar(a["id"])["estado"] != "falhou"                 # religa antes o que ele espera
    fila.mudar(a["id"], estado="pronta")
    fila.mudar(b["id"], estado="na_fila")
    assert fila.proxima_na_fila()["id"] == b["id"]
    fila.mudar(a["id"], estado="na_fila")
    gerente.cancelar(a["id"])
    assert fila.pegar(b["id"])["estado"] == "cancelada"


def test_limite_de_tempo_e_de_gasto(pasta):
    t = fila.criar("demorado", "pc")
    fila.mudar(t["id"], estado="rodando", comecou=time.time() - 600, limite_min=5)
    gerente._olhar_limites()
    t = fila.pegar(t["id"])
    assert t["estado"] == "falhou" and "limite de 5 minutos" in t["erro"]
    e = fila.criar("esperando", "pc")
    fila.mudar(e["id"], estado="rodando", comecou=time.time() - 600, limite_min=5, passo="Esperando você: publicar")
    gerente._olhar_limites()
    assert fila.pegar(e["id"])["estado"] == "rodando"
    import claude_sessao
    assert gerente._resta_usd({"limite_usd": 2.0, "custo": 0.5}) == 1.5 and gerente._resta_usd({"limite_usd": 0, "custo": 0}) == 0
    c = claude_sessao.comando("claude", "s", True, limite_usd=1.5)
    assert c[c.index("--max-budget-usd") + 1] == "1.50" and "--max-budget-usd" not in claude_sessao.comando("claude", "s", True)
    assert not gerente._da_para_consertar({"tentativas": 0}, claude_sessao.PASSOU_GASTO)
    assert gerente._da_para_consertar({"tentativas": 0}, "ENOENT") and not gerente._da_para_consertar({"tentativas": 1}, "ENOENT")


def test_conserta_sozinho_uma_vez(ligado, monkeypatch):  # noqa: F811
    import claude_sessao
    gerente.salvar_config(confirmar_inicio=False)
    original, vezes = claude_sessao.ler_evento, []

    def com_erro(linha, a):
        r = original(linha, a)
        if a["terminou"] and not vezes:
            vezes.append(1)
            a["erro"] = "ENOENT: arquivo sumiu"
        return r
    monkeypatch.setattr(claude_sessao, "ler_evento", com_erro)
    r = _req(ligado["porta"], "POST", "/portao", {"texto": "faz uma página simples de teste", "quem": "claude_code"})
    r = r[1] if isinstance(r, tuple) else r
    t = _esperar(lambda: (lambda x: x if x["estado"] in fila.FINAIS else None)(fila.pegar(r["tarefa"]["id"])), 40)
    assert t["estado"] == "pronta" and t["tentativas"] == 1 and "ENOENT" in t["resultado"]


def test_dar_mais_liberdade_precisa_do_aperto(monkeypatch, pasta):
    cfg = {"autonomia": "equilibrado"}
    monkeypatch.setattr(servidor, "PENDENTES", [])
    monkeypatch.setattr(nucleo_cliente, "garantir_ligado", lambda: True)
    monkeypatch.setattr(nucleo_cliente, "get", lambda *a, **k: {"config": cfg})
    monkeypatch.setattr(nucleo_cliente, "post", lambda p, c=None, **k: cfg.update(c) or {"ok": True})
    assert "confirma" in servidor.ao_ferramenta("autonomia", {"nivel": "solto"}) and cfg["autonomia"] == "equilibrado"
    servidor.resolver_pendente(servidor.PENDENTES[0]["id"], True)
    assert cfg["autonomia"] == "solto"
    servidor.ao_ferramenta("autonomia", {"nivel": "olhar"})
    assert cfg["autonomia"] == "olhar" and not servidor.PENDENTES
    assert "Os níveis são" in servidor.ao_ferramenta("autonomia", {"nivel": "deus"})


def test_para_tudo(ligado, monkeypatch):  # noqa: F811
    assert rapido.entender("Para tudo!") == [{"tipo": "parar"}] and rapido.entender("para a música")[0]["tipo"] == "musica"
    parou = []
    monkeypatch.setattr(gerente, "AO_PARAR", [lambda: 1 / 0, lambda: parou.append("celular")])
    ids = [fila.criar(x, "pc")["id"] for x in "abc"]
    fila.mudar(ids[0], projeto="P", estado="na_fila")
    fila.mudar(ids[1], projeto="P", estado="na_fila", depende=[ids[0]])
    fila.mudar(ids[2], estado="esperando_resposta")
    monkeypatch.setattr(nucleo_cliente, "post", lambda p, c=None, **k: gerente.parar_tudo())
    monkeypatch.setattr(caixa, "parar_todas", lambda: parou.append("funcoes"))
    monkeypatch.setattr(servidor, "PENDENTES", [{"id": "1", "tipo": "whatsapp", "titulo": "Mandar?", "resumo": "", "dados": {}}])
    assert "Parei tudo" in rapido.tentar("para tudo")
    assert all(fila.pegar(i)["estado"] == "cancelada" for i in ids) and set(parou) == {"celular", "funcoes"} and not servidor.PENDENTES
    monkeypatch.setattr(nucleo_cliente, "post", lambda *a, **k: 1 / 0)
    assert "não respondeu" in servidor.parar_tudo()                  # nunca diz que parou o que não parou


def test_parar_tira_a_mao_do_celular():
    class C:
        liberado = time.time() + 999

        class vivo:
            parado = False

            @classmethod
            def parar(cls):
                cls.parado = True
    c = C()
    p = celular_portao.Portao.__new__(celular_portao.Portao)
    parou = []
    p.clientes = {c}
    p.espelho, p.camera = (type("E", (), {"parar": lambda s, n=n: parou.append(n)})() for n in ("tela", "camera"))
    p.parar_tudo()
    assert not p._livre(c) and C.vivo.parado and parou == ["tela", "camera"]


def test_acha_a_funcao_pelo_jeito_que_ele_fala(monkeypatch):
    monkeypatch.setattr(extensoes, "todas", lambda: [type("F", (), {"nome": n})() for n in ("onibus_875a", "dolar", "onibus_noturno")])
    assert extensoes.achar("a do dólar") == "dolar" and extensoes.achar("ônibus noturno") == "onibus_noturno"
    for x in ("ônibus", "avião"):
        with pytest.raises(ValueError):
            extensoes.achar(x)

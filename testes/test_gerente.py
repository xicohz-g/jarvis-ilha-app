"""Fase 3: do pedido à entrega, com o núcleo de verdade e um Claude Code de mentira."""
import json
import socket
import time
import urllib.request
import zipfile
from pathlib import Path

import pytest

import aprovador_mcp
import claude_sessao
import fila
import gerente
import habilidades
import nucleo
import redator
import registro

FALSO = str(Path(__file__).resolve().parent / "claude_falso.py")


def _porta_livre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _esperar(cond, tempo=20):
    fim = time.time() + tempo
    while time.time() < fim:
        r = cond()
        if r:
            return r
        time.sleep(0.1)
    raise AssertionError("demorou demais")


@pytest.fixture
def ligado(pasta, monkeypatch):
    porta = _porta_livre()
    monkeypatch.setattr(nucleo, "PORTA", porta)
    gerente.salvar_config(claude=FALSO, confirmar_inicio=True)
    eventos = []
    gerente.ouvintes.append(lambda tipo, d: eventos.append((tipo, d)))
    srv = nucleo.iniciar(porta)
    yield {"porta": porta, "eventos": eventos}
    srv.shutdown()
    srv.server_close()


def _req(porta, metodo, caminho, corpo=None, token=True):
    h = {"Content-Type": "application/json"}
    if token:
        h["X-Jarvis-Token"] = nucleo.token()
    r = urllib.request.Request(f"http://127.0.0.1:{porta}{caminho}", method=metodo, headers=h,
                               data=json.dumps(corpo or {}).encode() if metodo == "POST" else None)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


# ---------- peças ----------
def test_habilidades_escolhe_pelo_pedido():
    nomes = [h["nome"] for h in habilidades.escolher("quero um site pra academia e publicar na vercel")]
    assert "site" in nomes and "deploy" in nomes
    assert habilidades.escolher("bom dia") == []


def test_redator_reserva_tem_tudo_sem_ia():
    r = redator.escrever("faz um site de pizzaria", pasta_base="C:/P", llm=lambda s, p: 1 / 0)
    assert r["por"] == "modelo fixo" and r["perguntas"] == []
    assert r["pasta"].replace("\\", "/") == "C:/P/site-pizzaria"
    for parte in ("Objetivo:", "Regras:", "Entrega:", "PERGUNTA:", "REGRA NÚMERO UM", "[site]"):
        assert parte in r["prompt"], parte


def test_redator_com_ia_corta_perguntas_e_nao_repergunta():
    ia = lambda s, p: json.dumps({"titulo": "Site", "pasta": "C:/x", "perguntas": ["a?", "b?", "c?"],
                                  "suposicoes": ["escuro"], "prompt": "Objetivo: site"})
    r = redator.escrever("site", llm=ia)
    assert r["perguntas"] == ["a?", "b?"] and r["por"] == "ia" and "PERGUNTA:" in r["prompt"]
    r2 = redator.escrever("site", respostas=[{"pergunta": "a?", "resposta": "sim"}], llm=ia)
    assert r2["perguntas"] == []


def test_redator_json_ruim_vai_para_reserva():
    assert redator.escrever("site", llm=lambda s, p: "isso não é json")["por"] == "modelo fixo"


def test_stream_vira_porcentagem_passo_e_custo():
    a = claude_sessao.novo_andamento()
    linhas = [
        {"type": "system", "subtype": "init", "session_id": "s1"},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "TodoWrite", "input": {"todos": [
            {"content": "a", "status": "completed"}, {"content": "b", "status": "in_progress", "activeForm": "Fazendo b"},
            {"content": "c", "status": "pending"}, {"content": "d", "status": "pending"}]}}]}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Edit",
                                                       "input": {"file_path": "C:/p/index.html"}}]}},
        {"type": "result", "subtype": "success", "result": "ok\nPERGUNTA: azul ou verde?", "total_cost_usd": 0.3},
    ]
    for l in linhas:
        claude_sessao.ler_evento(json.dumps(l), a)
    assert a["sessao"] == "s1" and a["custo"] == 0.3 and a["progresso"] == 100
    assert claude_sessao.pergunta(a["resultado"]) == "azul ou verde?"
    b = claude_sessao.novo_andamento()
    claude_sessao.ler_evento(json.dumps(linhas[1]), b)
    claude_sessao.ler_evento(json.dumps(linhas[2]), b)
    assert b["progresso"] == 25 and b["passo"] == "Editando index.html"


def test_comando_nova_e_retomada():
    c = claude_sessao.comando("claude", "abc", True, "cfg.json")
    assert "--session-id" in c and "--permission-prompt-tool" in c and "stream-json" in c
    assert "--resume" in claude_sessao.comando("claude", "abc", False)


def test_mcp_fala_o_protocolo(monkeypatch):
    monkeypatch.setattr(aprovador_mcp, "perguntar_ao_nucleo", lambda t, i, u="": {"behavior": "allow", "updatedInput": i})
    ini = aprovador_mcp.responder({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "x"}})
    assert ini["result"]["protocolVersion"] == "x"
    assert aprovador_mcp.responder({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert aprovador_mcp.responder({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"][0]["name"] == "aprovar"
    r = aprovador_mcp.responder({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
        "name": "aprovar", "arguments": {"tool_name": "Bash", "input": {"command": "ls"}}}})
    assert json.loads(r["result"]["content"][0]["text"])["behavior"] == "allow"


# ---------- ponta a ponta ----------
def test_portao_exige_token(ligado):
    st, _ = _req(ligado["porta"], "POST", "/portao", {"texto": "x"}, token=False)
    assert st == 401
    st, d = _req(ligado["porta"], "GET", "/saude", token=False)
    assert st == 200 and d["ok"]


def test_do_pedido_a_entrega(ligado):
    st, d = _req(ligado["porta"], "POST", "/portao", {"texto": "faz um site de pizzaria", "origem": "celular", "quem": "claude_code"})
    tid = d["tarefa"]["id"]
    a = _esperar(lambda: fila.aprovacoes_pendentes(tid))[0]
    assert a["tipo"] == "comecar" and fila.pegar(tid)["estado"] == "aguardando_sim"
    _req(ligado["porta"], "POST", f"/aprovacao/{a['id']}", {"sim": True})
    t = _esperar(lambda: (x := fila.pegar(tid))["estado"] in ("pronta", "falhou") and x)
    assert t["estado"] == "pronta", t["erro"]
    assert t["progresso"] == 100 and t["origem"] == "celular" and t["sessao"]
    e = t["entrega"]
    assert e["previa"] == f"/previa/{tid}/" and e["zip"]
    with urllib.request.urlopen(f"http://127.0.0.1:{ligado['porta']}{e['previa']}") as r:
        assert b"<h1>ok</h1>" in r.read()
    assert "index.html" in zipfile.ZipFile(nucleo.PASTA / "entregas" / f"{tid}.zip").namelist()
    tipos = [l["tipo"] for l in registro.ultimos(50, tarefa=tid)]
    for esperado in ("tarefa_nova", "prompt_escrito", "aprovacao_pedida", "claude_comecou", "pronta"):
        assert esperado in tipos
    assert any(t == "entrega" for t, _ in ligado["eventos"])


def test_dono_diz_nao_para_comecar(ligado):
    t = gerente.receber("faz um site", esperar=True, quem="claude_code")
    a = fila.aprovacoes_pendentes(t["id"])[0]
    gerente.decidir(a["id"], False)
    assert fila.pegar(t["id"])["estado"] == "cancelada"


def test_publicar_pede_sim_pelo_mcp(ligado):
    gerente.salvar_config(confirmar_inicio=False)
    t = gerente.receber("site PUBLICAR", esperar=True, quem="claude_code")
    a = _esperar(lambda: [x for x in fila.aprovacoes_pendentes(t["id"]) if x["tipo"] == "permissao"])[0]
    assert "publicar" in a["titulo"] and "git push" in a["detalhe"]
    gerente.decidir(a["id"], True)
    fim = _esperar(lambda: (x := fila.pegar(t["id"]))["estado"] in ("pronta", "falhou") and x)
    assert "Publicação: allow" in fim["resultado"]
    assert fim["entrega"]["links"] == ["https://exemplo-teste.vercel.app"]


def test_publicar_negado(ligado):
    gerente.salvar_config(confirmar_inicio=False)
    t = gerente.receber("site PUBLICAR", esperar=True, quem="claude_code")
    a = _esperar(lambda: [x for x in fila.aprovacoes_pendentes(t["id"]) if x["tipo"] == "permissao"])[0]
    gerente.decidir(a["id"], False)
    fim = _esperar(lambda: (x := fila.pegar(t["id"]))["estado"] in ("pronta", "falhou") and x)
    assert "Publicação: deny" in fim["resultado"] and fim["entrega"]["links"] == []


def test_pergunta_do_claude_e_retomada(ligado):
    gerente.salvar_config(confirmar_inicio=False)
    t = gerente.receber("site PERGUNTAR", esperar=True, quem="claude_code")
    q = _esperar(lambda: (x := fila.pegar(t["id"]))["estado"] == "esperando_resposta" and x)
    assert q["pergunta_claude"] == "Qual a cor principal?"
    gerente.responder(t["id"], "azul")
    fim = _esperar(lambda: (x := fila.pegar(t["id"]))["estado"] in ("pronta", "falhou") and x)
    assert fim["estado"] == "pronta" and "azul" in fim["resultado"] and q["sessao"] == fim["sessao"]


def test_nao_logado_vira_erro_amigavel(ligado):
    gerente.salvar_config(confirmar_inicio=False)
    t = gerente.receber("site LOGIN", esperar=True, quem="claude_code")
    fim = _esperar(lambda: (x := fila.pegar(t["id"]))["estado"] in ("pronta", "falhou") and x)
    assert fim["estado"] == "falhou" and "/login" in fim["erro"]
    assert gerente.retomar(t["id"])["ok"] and fila.pegar(t["id"])["estado"] == "na_fila"


def test_perguntas_do_jarvis_antes_de_mandar(pasta, monkeypatch):
    gerente.salvar_config(confirmar_inicio=True)
    monkeypatch.setattr(gerente, "REDATOR_LLM", lambda s, p: json.dumps(
        {"titulo": "Loja", "pasta": "", "perguntas": ["Vende o quê?"], "prompt": "Objetivo: loja"}
        if "RESPOSTAS DO DONO" not in p else {"titulo": "Loja", "perguntas": [], "prompt": "Objetivo: loja de roupa"}))
    t = gerente.receber("faz uma loja", esperar=True, quem="claude_code")
    assert fila.pegar(t["id"])["estado"] == "perguntando"
    gerente.responder(t["id"], "roupa")
    t2 = _esperar(lambda: (x := fila.pegar(t["id"]))["estado"] == "aguardando_sim" and x)
    assert "loja de roupa" in t2["prompt"] and t2["respostas"][0]["resposta"] == "roupa"


def test_batimento_retoma_morta_e_lembra(pasta, monkeypatch):
    t = fila.criar("x")
    fila.mudar(t["id"], estado="rodando", sessao="s")
    a = fila.pedir_aprovacao(t["id"], "comecar", "começar?")
    import sqlite3
    fila._db().execute("UPDATE aprovacoes SET criada=? WHERE id=?", (time.time() - 3600, a["id"]))
    fila._db().commit()
    feito = gerente.batimento()
    assert fila.pegar(t["id"])["estado"] == "na_fila"
    assert any("lembrei" in f for f in feito)
    assert registro.ultimos(1)[0]["tipo"] == "batimento"
    assert (pasta / "batimento.md").exists()


def test_sem_claude_code_avisa_antes_de_perguntar(pasta, monkeypatch):
    """Num PC sem o Claude Code, o pedido de site para logo com a explicação, sem gastar pergunta nem cota."""
    monkeypatch.setattr(gerente, "_claude_exe", lambda: None)
    monkeypatch.setattr(redator, "escrever", lambda *a, **k: pytest.fail("não era para escrever o prompt"))
    t = fila.nova("faz um site para uma padaria", quem="claude_code") if hasattr(fila, "nova") else gerente.receber("faz um site para uma padaria", quem="claude_code")
    gerente._preparar(t["id"])
    t = _esperar(lambda: (x := fila.pegar(t["id"]))["estado"] == "falhou" and x)
    assert "claude.com/claude-code" in t["erro"] and t["titulo"]

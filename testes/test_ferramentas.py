import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "jarvis")]

import ferramentas  # noqa: E402

FS = ferramentas.lista({"clima", "email"}, ias=["claude_code", "ollama"])


def test_pedir_ia_na_lista():
    assert "pedir_ia" in [f["nome"] for f in FS]


def test_para_gemini_tipos_maiusculos():
    decl = ferramentas.para_gemini(FS)[0]["function_declarations"]
    c = next(d for d in decl if d["name"] == "consultar")
    assert c["parameters"]["type"] == "OBJECT"
    assert c["parameters"]["properties"]["fonte"]["type"] == "STRING"
    assert c["parameters"]["properties"]["dias"]["type"] == "INTEGER"
    assert "programas" in c["parameters"]["properties"]["fonte"]["enum"]


def test_para_anthropic_input_schema():
    a = ferramentas.para_anthropic(FS)
    assert all(x["input_schema"]["type"] == "object" for x in a)
    assert a[0]["input_schema"]["properties"]["fonte"]["type"] == "string"


def test_para_openai_function():
    o = ferramentas.para_openai(FS)
    assert all(x["type"] == "function" for x in o)
    pedir = next(x for x in o if x["function"]["name"] == "pedir_ia")
    assert pedir["function"]["parameters"]["required"] == ["ia", "pedido"]
    assert pedir["function"]["parameters"]["properties"]["ia"]["enum"] == ["ollama"]   # Claude Code vai pelo gerente
    assert any(x["function"]["name"] == "mandar_tarefa" for x in o)


def test_despachar():
    feitos = []
    assert ferramentas.despachar("consultar", {"fonte": "clima"}, ao_consultar=lambda a: "27 graus") == "27 graus"
    assert ferramentas.despachar("fazer", {"tipo": "tarefa"}, ao_agir=feitos.append) == "feito"
    assert feitos == [{"tipo": "tarefa"}]
    assert ferramentas.despachar("pedir_ia", {}, ao_ferramenta=lambda n, a: 1 / 0).startswith("erro")


def test_sem_ias_nao_oferece_pedir_ia():
    assert "pedir_ia" not in [f["nome"] for f in ferramentas.lista({"clima"}, ias=[])]

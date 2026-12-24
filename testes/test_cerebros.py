import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "jarvis")]

import cerebros  # noqa: E402
import pipeline  # noqa: E402

ESTADO = {"perfil": {"nome": "Teste", "assistente": "Jarvis"}, "conversa": [], "memorias": [], "tarefas": [],
          "habitos": [], "rotinas": [], "conversar": {}, "cerebro": {"principal": "claude"}}


class _IAFalsa:
    """Pede uma tarefa na 1ª volta e responde texto na 2ª (ou pede ferramenta sempre)."""

    def __init__(self, sempre=False):
        self.sempre, self.voltas = sempre, 0

    def comecar(self, historico, texto):
        pass

    def pedir(self, sistema, fs):
        self.voltas += 1
        if self.sempre or self.voltas == 1:
            return "", [{"id": str(self.voltas), "nome": "fazer", "args": {"tipo": "tarefa", "texto": "x"}}]
        return "Tarefa criada!", []

    def resultados(self, pares):
        pass


def test_pipeline_executa_ferramenta(monkeypatch):
    monkeypatch.setattr(pipeline.cerebro, "_contexto", lambda e, a: {k: "" for k in (
        "assistente", "nome", "tom", "tamanho", "chamar", "regras", "consultas", "acoes_extra", "agora",
        "memorias", "tarefas", "habitos", "rotinas", "recursos", "ias_web", "eu", "funcoes", "origem", "notas")})
    feitos = []
    r = pipeline.conversar("claude", ESTADO, set(), texto="cria uma tarefa", ao_agir=feitos.append, ia=_IAFalsa())
    assert feitos == [{"tipo": "tarefa", "texto": "x"}]
    assert r["resposta"] == "Tarefa criada!" and r["tocou"] is False


def test_limite_de_voltas(monkeypatch):
    monkeypatch.setattr(pipeline.cerebro, "_contexto", lambda e, a: {k: "" for k in (
        "assistente", "nome", "tom", "tamanho", "chamar", "regras", "consultas", "acoes_extra", "agora",
        "memorias", "tarefas", "habitos", "rotinas", "recursos", "ias_web", "eu", "funcoes", "origem", "notas")})
    ia = _IAFalsa(sempre=True)
    r = pipeline.conversar("claude", ESTADO, set(), texto="loop", ao_agir=lambda a: None, ia=ia)
    assert ia.voltas == pipeline.MAX_VOLTAS
    assert "parar" in r["resposta"]


def test_reserva_sem_chave_cai_no_live(monkeypatch):
    monkeypatch.setattr(cerebros, "chaves", lambda: {})
    monkeypatch.setattr(cerebros.cerebro, "tem_chave", lambda: True)
    chamado = []
    monkeypatch.setattr(cerebros.aovivo, "conversar", lambda e, a, **k: chamado.append("live") or {"resposta": "oi"})
    assert cerebros.conversar(ESTADO, set(), texto="oi") == {"resposta": "oi"}
    assert chamado == ["live"]


def test_estado_lista_marca_sem_chave(monkeypatch):
    monkeypatch.setattr(cerebros, "chaves", lambda: {"openai": "sk-x"})
    monkeypatch.setattr(cerebros.cerebro, "tem_chave", lambda: True)
    est = {c["id"]: c for c in cerebros.estado_lista("openai")}
    assert est["claude"]["pronto"] is False and est["claude"]["motivo"] == "sem chave"
    assert est["openai"]["pronto"] is True and est["openai"]["em_uso"] is True

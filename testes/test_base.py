"""Fase 2: registro, fila, orçamento, supervisor."""
import fila
import orcamento
import registro
import servico


def test_registro_grava_e_le_do_mais_novo(pasta):
    registro.anotar("a", "um", tarefa="t1")
    registro.anotar("b", "dois", tarefa="t2")
    (pasta / "registro.jsonl").open("a", encoding="utf-8").write("linha quebrada\n")
    ult = registro.ultimos(10)
    assert [l["tipo"] for l in ult] == ["b", "a"]
    assert registro.ultimos(10, tarefa="t1")[0]["texto"] == "um"


def test_fila_sobrevive_a_reinicio(pasta):
    t = fila.criar("site da academia", "celular")
    fila.mudar(t["id"], estado="rodando", sessao="abc-123", iniciada=1, todos=[{"texto": "x", "estado": "pending"}])
    fila.fechar()                       # "desliga o PC"
    voltas = fila.recuperar_apos_reinicio()
    assert [v["id"] for v in voltas] == [t["id"]]
    t2 = fila.pegar(t["id"])
    assert t2["estado"] == "na_fila" and t2["sessao"] == "abc-123" and t2["iniciada"] == 1
    assert t2["todos"][0]["texto"] == "x" and t2["origem"] == "celular"
    assert fila.proxima_na_fila()["id"] == t["id"]


def test_aprovacao_responde_uma_vez_so(pasta):
    a = fila.pedir_aprovacao("t1", "permissao", "publicar?")
    assert fila.aprovacoes_pendentes()[0]["id"] == a["id"]
    assert fila.responder_aprovacao(a["id"], True)["estado"] == "sim"
    assert fila.responder_aprovacao(a["id"], False)["estado"] == "sim"
    assert fila.aprovacoes_pendentes() == []


def test_orcamento_aviso_e_passa(pasta):
    orcamento.configurar(limite=10, aviso_pct=80)
    assert orcamento.verificar(1)["nivel"] == "ok"
    orcamento.gastar(7.5, "api_x")
    assert orcamento.verificar(1)["nivel"] == "aviso"
    v = orcamento.verificar(3)
    assert v["ok"] is False and "Pode?" in v["texto"]
    assert orcamento.situacao()["gasto"] == 7.5


def test_orcamento_claude_code_so_conta_se_mandar(pasta):
    orcamento.configurar(limite=1)
    orcamento.gastar(5, "claude_code")
    assert orcamento.situacao()["gasto"] == 0
    orcamento.configurar(contar_claude_code=True)
    orcamento.gastar(0.5, "claude_code")
    assert orcamento.situacao()["gasto"] == 0.5


def test_orcamento_mes_novo_zera(pasta, monkeypatch):
    orcamento.gastar(3, "api")
    monkeypatch.setattr(orcamento, "mes_atual", lambda: "2099-01")
    assert orcamento.situacao()["gasto"] == 0


class _Filho:
    def __init__(self, morre_em):
        self.voltas, self.morre_em = 0, morre_em

    def poll(self):
        self.voltas += 1
        return 1 if self.voltas >= self.morre_em else None

    def kill(self):
        pass


def test_supervisor_religa_quando_cai(pasta):
    nascidos, dormidas = [], []
    vivo = {"v": False}

    def nasce():
        nascidos.append(_Filho(morre_em=2))
        return nascidos[-1]
    s = servico.Supervisor(iniciar_filho=nasce, vivo=lambda: vivo["v"], dormir=dormidas.append)
    s.passo()                 # liga
    assert len(nascidos) == 1
    s.passo()                 # 1ª volta: vivo? não responde ainda (poll None)
    s.passo()                 # morreu: religa com espera
    assert len(nascidos) == 2 and 2 in dormidas


def test_supervisor_nao_duplica_se_ja_tem_nucleo():
    nascidos = []
    s = servico.Supervisor(iniciar_filho=lambda: nascidos.append(1), vivo=lambda: True, dormir=lambda x: None)
    s.passo()
    assert nascidos == []


def test_xml_da_tarefa_tem_logon_e_reinicio():
    x = servico.xml_tarefa("PC\\eu", "C:/py/pythonw.exe", "C:/j/servico.py", "C:/j")
    assert "<LogonTrigger>" in x and "<RestartOnFailure>" in x and "<ExecutionTimeLimit>PT0S" in x
    assert "PC\\eu" in x and "servico.py" in x

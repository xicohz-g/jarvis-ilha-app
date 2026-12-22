"""O Jarvis toma a iniciativa: fala o que precisa e entende o sim/não falado."""
import pytest

import iniciativa
import politica


@pytest.mark.parametrize("fala,esperado", [
    ("sim", True), ("Pode mandar!", True), ("beleza, libera", True), ("uhum", True), ("pode sim", True),
    ("não", False), ("Não, espera.", False), ("agora não", False), ("cancela isso", False), ("não pode", False),
    ("o quê?", None), ("", None), ("hmm", None),
])
def test_entende_sim_nao(fala, esperado):
    assert iniciativa.entender_sim_nao(fala) is esperado


def test_ler_arquivos_com_format_table_nao_pede_sim():
    cmd = ('$b="C:\\x\\Cantagalo"; Get-Content "$b\\package.json"; Get-ChildItem "$b\\src" -Recurse -File | '
           'Select-Object FullName, Length | Format-Table -AutoSize | Out-String -Width 250')
    assert politica.decidir("PowerShell", {"command": cmd}, "C:/proj")["decisao"] == "liberar"
    assert politica.classificar_comando("format C: /q") == "apagar"
    assert politica.classificar_comando("Format-List *") == ""


class _Host:
    def __init__(self):
        self.falas = []

    def falar(self, caminho, texto, mudar_ilha=True):
        import servidor
        self.falas.append(texto)
        servidor.FALA_ACABOU.set()

    def comando(self, nome, d):
        pass


@pytest.fixture
def srv(monkeypatch):
    import nucleo_cliente
    import servidor
    host = _Host()
    posts = []
    monkeypatch.setattr(servidor, "HOST", host)
    monkeypatch.setattr(servidor.voz, "preparar_fala", lambda t, v: "x.mp3")
    monkeypatch.setattr(servidor, "_ainda_espera", lambda tipo, alvo: True)
    monkeypatch.setattr(servidor, "publicar", lambda *a, **k: None)
    monkeypatch.setattr(servidor.time, "sleep", lambda s: None)
    monkeypatch.setattr(nucleo_cliente, "post", lambda c, corpo=None, timeout=30: posts.append((c, corpo)) or {"ok": True})
    servidor.ILHA.update({"modo": "repouso"})
    return servidor, host, posts


def test_pede_sim_por_voz_e_aprova(srv):
    servidor, host, posts = srv
    r = servidor._iniciativa("aprovacao", "a1", "O Claude quer publicar: git push. Posso?", ouvir=lambda: "pode sim")
    assert r == "sim"
    assert "Posso?" in host.falas[0] and "sim ou não" in host.falas[0]
    assert posts == [("/aprovacao/a1", {"sim": True, "resposta": "pode sim"})]


def test_nao_entendeu_pergunta_de_novo_e_depois_nega(srv):
    servidor, host, posts = srv
    respostas = iter(["hmm", "não"])
    r = servidor._iniciativa("aprovacao", "a2", "Mandar para o Claude Code: Site?", ouvir=lambda: next(respostas))
    assert r == "nao" and "Não entendi" in host.falas[1]
    assert posts[0][1]["sim"] is False


def test_repassa_resposta_de_pergunta(srv):
    servidor, host, posts = srv
    r = servidor._iniciativa("resposta", "t9", "O Claude Code perguntou: qual a cor?", ouvir=lambda: "azul escuro")
    assert r == "respondido" and posts == [("/tarefa/t9/responder", {"texto": "azul escuro"})]


def test_silencio_deixa_na_ilha(srv):
    servidor, host, posts = srv
    assert servidor._iniciativa("aprovacao", "a3", "Posso?", ouvir=lambda: "") == ""
    assert posts == [] and servidor.vez.atual() is None

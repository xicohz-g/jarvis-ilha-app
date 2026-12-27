"""O Jarvis não pode ter uma parte que ele mesmo não conheça."""
import celular_mao
import celular_portao
import cerebro
import eu
import ferramentas
import maos


def _pecas():
    return {p for c in eu.capacidades() for p in c["pecas"]}


def test_toda_parte_do_jarvis_esta_no_que_ele_sabe_de_si():
    todas = {f["nome"] for f in ferramentas.lista(set(cerebro.CONSULTAS), ["ollama"])}
    todas |= {"tipo:" + t for t in ferramentas.TIPOS} | {"pc:" + a for a in maos.ACOES} | {"cel:" + a for a in celular_mao.ACOES}
    todas |= {"rota:" + r for r in celular_portao.Portao.ROTAS} | {"fonte:" + f for f in [*cerebro.CONSULTAS, "programas"]}
    assert not todas - _pecas(), "o Jarvis não sabe que faz isto"
    assert not _pecas() - todas, "o Jarvis acha que faz algo que não existe"


def test_diz_o_que_falta_e_como_ligar(pasta, monkeypatch):
    monkeypatch.setattr(eu, "_celular", lambda: {"nome": "S23", "sobre": {"bateria": 71, "permissoes": {"camera": True}}})
    monkeypatch.setattr(eu, "_tem_webcam", lambda: False)
    t = eu.responder("consegue ver minha webcam?")
    assert "AGORA NÃO DÁ: não achei webcam no PC" in t and "bateria 71%" in t and "libere a agenda" in t
    assert "libere a câmera" not in t and "Do que sou feito" not in t
    assert "celular_portao: Portão do celular" in eu.responder("como você funciona por dentro?")
    assert all(p in eu.FALTA for c in eu.capacidades() for p in c["precisa"])


def test_o_prompt_sabe_de_onde_ele_fala(pasta):
    import dados
    d = dados.ler()
    a = ferramentas.SISTEMA.format(**cerebro._contexto({**d, "_origem": "celular"}, set()))
    assert "falando pelo CELULAR" in a and "Olha isso".lower() in a.lower() and "nenhuma ainda" in a
    assert "falando pelo CELULAR" not in ferramentas.SISTEMA.format(**cerebro._contexto(d, set()))


def test_app_instalado_direto_nao_manda_ligar_o_que_nao_existe(monkeypatch):
    monkeypatch.setattr(eu, "_celular", lambda: {"sobre": {"permissoes": {"camera": True, "recados": False, "tela": False, "direto": True}}})
    f = eu.faltando()
    assert "app completo" in f["cel_recados"] and "app completo" in f["cel_tela"] and "cel_camera" not in f

"""Memória separada por assunto, contador do Gemini grátis e cópia de segurança."""
import json
import time
import zipfile

import pytest

import cerebro
import copia
import cota
import dados
import extensoes
import fila
import gerente
import memoria
import registro
import servidor


# ---------------- memória ----------------
def test_separa_por_assunto_e_acha_o_que_tem_a_ver(pasta):
    memoria.guardar("A mãe dele se chama Ana e faz aniversário em 3 de maio", "pessoas")
    memoria.guardar("Prefere resposta curta", "gostos")
    memoria.guardar("O site da academia Total Fit usa vermelho", "projetos")
    memoria.guardar("Decidiu cobrar 800 reais por site", "decisoes")
    for i in range(60):
        memoria.guardar(f"trabalho qualquer número {i}", "historico")
    assert memoria.contar()["pessoal"] == 1 and memoria.contar()["historico"] == 60
    assert "Ana" in memoria.procurar("quando é o aniversário da minha mae?")[0]["texto"]
    assert "800" in memoria.procurar("quanto eu cobro por um site?")[0]["texto"]
    t = memoria.contexto("qual a cor da academia?")
    assert t.startswith("O site da academia") and "resposta curta" in t and "fonte=memoria" in t and "número 40" not in t
    assert len(memoria.contexto(limite=60)) < 400
    assert memoria.procurar("xyzw") == []


def test_repetida_nao_dobra_e_senha_nao_entra(pasta):
    a = memoria.guardar("Treina às 18h", "outras")
    assert memoria.guardar("treina as 18h!", "outras") == a and len(memoria.listar()) == 1
    for ruim in ("a senha do banco é abc12345", "senha: gato123", "cartão 4111 1111 1111 1111", "chave AIzaSyA1234567890abcdef"):
        with pytest.raises(ValueError, match="Cofre"):
            memoria.guardar(ruim)
    memoria.guardar("Esqueceu a senha do Netflix e pediu ajuda")          # falar de senha pode; dizer qual é, não
    assert memoria.apagar(a) and not memoria.procurar("treina")


def test_a_lista_antiga_vem_junto_sem_perder_nada(pasta):
    dados.mudar(lambda d: d["memorias"].extend([{"id": "v1", "texto": "Tem um cachorro", "grupo": "outras", "t": 5.0}, {"id": "v2", "texto": "Gosta de trap", "grupo": "gostos", "t": 6.0}]))
    ms = memoria.listar()
    assert [(m["id"], m["area"]) for m in ms] == [("v1", "pessoal"), ("v2", "preferencias")] and dados.ler()["memorias"] == []
    memoria.apagar("v1")
    assert [m["id"] for m in memoria.listar()] == ["v2"]


def test_trabalho_ensina_erro_solucao_e_como_fazer(pasta):
    t = {"titulo": "Ver nota no site da escola", "ideia": "entra no site da escola e vê minha nota", "quem": "pc", "pasta": ""}
    memoria.trabalho(t, False, "a página pediu login")
    assert memoria.contar()["erros"] == 1
    memoria.trabalho(t, True, "A nota é 9", "abrir site https://escola.com > clicar Notas")
    e = memoria.listar(("erros",))[0]
    assert "Resolvido: A nota é 9" in e["detalhe"]
    assert "clicar Notas" in memoria.como_fazer("vê minha nota na escola de novo")
    assert "login" in memoria.para_trabalho("nota da escola")


def test_o_contexto_e_a_consulta_usam_a_memoria(pasta):
    servidor.nova_memoria("O irmão dele se chama Pedro", "pessoas")
    est = dados.ler()
    assert "Pedro" in cerebro._contexto(est, {"memoria"})["memorias"]
    assert "Pedro" in servidor.consultar({"fonte": "memoria", "termo": "como chama meu irmão"})
    est["conversar"]["usar_memoria"] = False
    assert "Pedro" not in cerebro._contexto(est, set())["memorias"]
    assert servidor.Tratador._rota(None, "/api/memorias", "apagar", {"id": memoria.listar()[0]["id"]}) == {"ok": True} and not memoria.listar()


# ---------------- cota ----------------
def test_conta_descansa_pelo_tempo_que_o_google_pede_e_sobrevive_a_reiniciar():
    cota.usou("k" * 30 + "abcdef", "models/gemini-3.8-live", entrada=100, saida=20)
    cota.somar_tokens("k" * 30 + "abcdef", "gemini-3.8-live", 10, 5)
    h = cota.hoje()
    assert h["pedidos"] == 1 and h["tokens"] == 135 and "kkkk" not in json.dumps(h)
    assert cota.falhou("chave1", "m1", "429 RESOURCE_EXHAUSTED ... 'retryDelay': '37s'") == 39
    cota.falhou("chave1", "m2", "429 quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier, 'quotaValue': '20'")
    cota._prontos.clear()                                                # outro processo abrindo o mesmo arquivo
    assert not cota.livre("chave1", "m1") and not cota.livre("chave1", "m2") and cota.livre("chave2", "m1")
    assert abs(cota.ate("chave1", "m2") - time.time() - cota.ate_virar()) < 5 and not cota.folga()
    cota.descansar("chave1", "m2", 5)                                    # não encurta o que já valia
    assert cota.ate("chave1", "m2") > time.time() + 60 or cota.ate_virar() < 60
    assert "Acabou por hoje em: m2" in cota.texto()


def test_mesma_pergunta_nao_gasta_de_novo():
    chamou = []

    def ia():
        chamou.append(1)
        return {"quem": "pc"}
    assert [cota.lembrar("oi", 60, ia) for _ in range(3)] == [{"quem": "pc"}] * 3 and len(chamou) == 1
    assert cota.lembrar("nada", 60, lambda: {}) == {} and cota.lembrar("nada", 60, ia) == {"quem": "pc"}


def test_modelo_no_descanso_nao_e_chamado(pasta, monkeypatch):
    import visao
    chamados = []

    class Cli:
        class models:
            @staticmethod
            def generate_content(model, contents, config):
                chamados.append(model)
                return type("R", (), {"text": "oi", "usage_metadata": None})
    monkeypatch.setattr(visao, "GEMINI", None)
    monkeypatch.setattr(visao, "_cliente", lambda c, s=30: Cli)
    monkeypatch.setattr(cerebro, "chaves", lambda: ["chaveA"])
    cota.falhou("chaveA", cerebro.MODELOS_RAPIDO[0], "429 PerDay")
    assert visao.gemini("s", "p", rapido=True) == "oi" and chamados == [cerebro.MODELOS_RAPIDO[1]]
    assert cota.hoje()["pedidos"] == 1


def test_conversa_longa_vira_resumo(pasta, monkeypatch):
    import visao
    monkeypatch.setattr(cerebro, "chaves", lambda: ["k"])
    monkeypatch.setattr(visao, "GEMINI", lambda s, p, i, j: "Falaram de triatlo. Ficou de comprar tênis.")
    agora = time.time()
    dados.mudar(lambda d: d["conversa"].extend({"id": str(i), "de": "eu", "texto": f"fala {i}", "t": agora - 100 + i} for i in range(35)))
    servidor._resumir_conversa()
    r = dados.ler()["resumo_conversa"]
    assert "triatlo" in r["texto"] and r["ate"] == dados.ler()["conversa"][24]["t"]
    monkeypatch.setattr(visao, "GEMINI", lambda *a: pytest.fail("não tem 20 falas novas: não gasta"))
    servidor._resumir_conversa()


# ---------------- cópia de segurança ----------------
def test_copia_sem_segredo_e_volta_tudo(pasta, tmp_path, monkeypatch):
    cod = tmp_path / "cod"
    cod.mkdir()
    (cod / "dolar.py").write_text("v1", encoding="utf-8")
    monkeypatch.setattr(extensoes, "CODIGO", cod)
    dados.mudar(lambda d: d["perfil"].update(nome="Bia"))
    memoria.guardar("Tem um gato", "pessoal")
    t = fila.criar("um site")
    for n in ("chave.txt", "chaves.json", "nucleo.token", "celular.json", "contas.json", "cofre.json"):
        (pasta / n).write_text("SEGREDO", encoding="utf-8")
    c = copia.fazer("antes de mexer")
    with zipfile.ZipFile(pasta / "copias" / c["nome"]) as z:
        assert set(z.namelist()) >= {"estado.json", "fila.db", "memoria.db", "codigo/dolar.py"} and not any(b"SEGREDO" in z.read(n) for n in z.namelist())
    dados.mudar(lambda d: d["perfil"].update(nome="Outro"))
    memoria.apagar(memoria.listar()[0]["id"])
    fila.mudar(t["id"], titulo="trocado")
    (cod / "dolar.py").write_text("v2", encoding="utf-8")
    r = copia.voltar(c["nome"])
    assert dados.ler()["perfil"]["nome"] == "Bia" and memoria.listar()[0]["texto"] == "Tem um gato"
    assert fila.pegar(t["id"])["titulo"] == "um site" and (cod / "dolar.py").read_text(encoding="utf-8") == "v1"
    assert (pasta / "chave.txt").read_text(encoding="utf-8") == "SEGREDO"
    copia.voltar(r["antes"])                                             # voltou errado? desvolta
    assert dados.ler()["perfil"]["nome"] == "Outro"
    with pytest.raises(ValueError):
        copia.voltar("../../estado.json")


def test_estado_estragado_volta_da_copia_e_nao_apaga_nada(pasta):
    dados.mudar(lambda d: d["perfil"].update(nome="Bia"))
    copia.fazer("diaria")
    dados.ARQ.write_text('{"perfil": {"nome": "Bi', encoding="utf-8")
    dados.esquecer_cache()
    assert dados.ler()["perfil"]["nome"] == "Bia"
    dados.mudar(lambda d: d["ajustes"].update(tema="claro"))
    assert json.loads(dados.ARQ.read_text(encoding="utf-8"))["perfil"]["nome"] == "Bia"
    assert len(list(pasta.glob("estado.estragado-*.json"))) == 1 and any("estragou" in l["texto"] for l in registro.ultimos(5))


def test_uma_por_dia_e_so_guarda_as_ultimas(pasta):
    dados.salvar()
    assert copia.diaria() and not copia.diaria()
    for i in range(1, 12):
        (pasta / "copias" / f"2026-01-{i:02d}_120000_diaria.zip").write_bytes(b"x")
    copia._limpar()
    assert len(copia.lista()) == copia.DIARIAS
    gerente.config()
    assert "cópia de segurança do dia" not in gerente.batimento()


def test_registro_gira_e_le_de_tras_para_frente(pasta, monkeypatch):
    monkeypatch.setattr(registro, "MAX", 3000)
    for i in range(80):
        registro.anotar("x", f"linha número {i} ção")
    assert (pasta / "registro.1.jsonl").exists() and registro.arquivo().stat().st_size < 3200
    assert [l["texto"] for l in registro.ultimos(60)] == [f"linha número {i} ção" for i in range(79, 19, -1)]


def test_copia_de_um_jarvis_que_ainda_nao_mudou_nada(pasta):
    assert not (dados.PASTA / "estado.json").exists()
    nome = copia.fazer("pedida por voce")["nome"]
    assert copia.voltar(nome)["ok"] and copia.lista()[0]["motivo"]

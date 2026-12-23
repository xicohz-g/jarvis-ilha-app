"""As contas que a pessoa liga: Gmail, Agenda, LG, Drive e Outlook. Nada aqui usa internet."""
import json
from datetime import date, datetime, timedelta

import pytest

import cofre
import conexoes
import contas
import contas_web
import dados

HOJE = date.today()


def _ics(*eventos):
    return "BEGIN:VCALENDAR\r\n" + "".join("BEGIN:VEVENT\r\n" + "\r\n".join(e) + "\r\nEND:VEVENT\r\n" for e in eventos) + "END:VCALENDAR"


def test_segredo_nunca_vai_para_o_arquivo_nem_para_a_tela(pasta):
    contas.salvar("gmail", {"conta": "a@gmail.com", "senha_app": "abcdabcdabcdabcd"})
    contas.salvar("lg", {"token": "thinqpat_segredo_segredo", "regiao": "america"})
    assert contas.ligada("gmail") and contas.ler("gmail")["senha_app"] == "abcdabcdabcdabcd"
    assert "abcdabcd" not in (pasta / "contas.json").read_text(encoding="utf-8")
    assert "segredo" not in (pasta / "contas.json").read_text(encoding="utf-8")
    assert "abcdabcd" not in json.dumps(conexoes.estado_todas(), default=str)
    conexoes.desligar_conta("email")
    assert not contas.ligada("gmail") and contas.ligada("lg")
    assert not cofre._ch().get_password(contas.SERVICO, "gmail:senha_app")


def test_agenda_repetida_excecao_e_dia_inteiro(pasta, monkeypatch):
    ini = HOJE - timedelta(days=14)
    d = lambda x: x.strftime("%Y%m%d")
    texto = _ics(
        [f"DTSTART;TZID=America/Sao_Paulo:{d(ini)}T190000", "RRULE:FREQ=WEEKLY", f"EXDATE;TZID=America/Sao_Paulo:{d(HOJE + timedelta(days=7))}T190000",
         "SUMMARY:Natação\\, treino", "UID:a"],
        [f"DTSTART;VALUE=DATE:{d(HOJE + timedelta(days=1))}", "SUMMARY:Feriado muito compr", " ido", "UID:b"],
        [f"DTSTART:{d(HOJE + timedelta(days=2))}T120000", "SUMMARY:Cancelado", "STATUS:CANCELLED", "UID:c"],
        [f"DTSTART:{d(HOJE - timedelta(days=1))}T100000", "RRULE:FREQ=DAILY;COUNT=2", "SUMMARY:Só ontem e hoje", "UID:d"])
    monkeypatch.setattr(contas, "_baixar", lambda url: texto)
    assert not contas.agenda_ligar("https://exemplo.com/x")["ok"]
    assert contas.agenda_ligar("https://calendar.google.com/calendar/ical/x/basic.ics")["ok"]
    itens = contas.agenda(8)
    assert [(e["titulo"], (e["inicio"].date() - HOJE).days) for e in itens] == [
        ("Só ontem e hoje", 0), ("Natação, treino", 0), ("Feriado muito comprido", 1)]
    assert itens[1]["inicio"].hour == 19 and itens[2]["dia_todo"]
    assert "Natação, treino" in conexoes.agenda_texto(8)


def test_regras_de_repeticao():
    d0 = date(2026, 1, 30)
    assert contas._cai(date(2026, 3, 27), d0, {"FREQ": "MONTHLY", "BYDAY": "-1FR"})
    assert not contas._cai(date(2026, 3, 20), d0, {"FREQ": "MONTHLY", "BYDAY": "-1FR"})
    assert contas._cai(date(2026, 2, 28), d0, {"FREQ": "MONTHLY", "BYMONTHDAY": "-1"})
    assert contas._cai(date(2027, 1, 30), d0, {"FREQ": "YEARLY"})
    assert not contas._cai(date(2026, 2, 6), d0, {"FREQ": "WEEKLY", "INTERVAL": "2"})
    ev = {"inicio": datetime(2026, 1, 5, 9), "regra": {"FREQ": "DAILY", "UNTIL": "20260107"}, "fora": set()}
    assert len(contas._vezes(ev, datetime(2026, 1, 1), datetime(2026, 2, 1))) == 3


def test_casa_liga_so_o_que_a_lg_deixa(pasta, monkeypatch):
    mandou = []

    def lg(metodo, caminho, corpo=None, conta=None):
        if caminho == "/devices":
            return [{"deviceId": "1", "deviceInfo": {"alias": "Ar da sala", "deviceType": "DEVICE_AIR_CONDITIONER"}},
                    {"deviceId": "2", "deviceInfo": {"alias": "Geladeira", "deviceType": "DEVICE_REFRIGERATOR"}}]
        mandou.append((metodo, caminho, corpo))
        return {}
    monkeypatch.setattr(contas, "_lg", lg)
    assert conexoes.ligar_conta("lg", {"token": "x" * 30}) == {"ok": True, "aparelhos": 2}
    assert contas.lg_mandar("o ar", True) == "Ar da sala: ligado."
    assert mandou == [("POST", "/devices/1/control", {"operation": {"airConOperationMode": "POWER_ON"}})]
    assert contas._lg_acha("Ar-condicionado da Sala")["id"] == "1"
    with pytest.raises(RuntimeError, match="não achei"):
        contas._lg_acha("ar do quarto")
    with pytest.raises(RuntimeError, match="só ler"):
        contas.lg_mandar("geladeira", False)
    with pytest.raises(RuntimeError, match="Ar da sala, Geladeira"):
        contas.lg_mandar("fogão", True)


def test_drive_e_outlook_sem_entrar_explicam_o_caminho(pasta):
    for fn in (contas_web.drive_buscar, contas_web.outlook_novos):
        with pytest.raises(RuntimeError, match="Conexões"):
            fn()


def test_fontes_novas_so_aparecem_para_a_ia_quando_ligadas(pasta):
    import servidor
    assert not {"drive", "outlook", "casa"} & set(servidor._ativas())
    contas.salvar("drive", {})
    assert "drive" in servidor._ativas()


def test_email_do_outlook_espera_o_sim(pasta, monkeypatch):
    import servidor
    monkeypatch.setattr(servidor, "PENDENTES", [])
    foi = []
    monkeypatch.setattr(contas_web, "outlook_mandar", lambda *a: foi.append(a) or "ok")
    servidor.executar({"tipo": "email_enviar", "para": "a@b.com", "assunto": "Oi", "texto": "Tudo bem?", "onde": "outlook"})
    servidor.executar({"tipo": "email_enviar", "para": "a@b.com", "assunto": "Oi", "texto": "Tudo bem?", "onde": "outlook"})
    assert not foi and len(servidor.PENDENTES) == 1, "a IA repetiu o pedido: um só na tela"
    servidor.resolver_pendente(servidor.PENDENTES[0]["id"], True)
    assert foi == [("a@b.com", "Oi", "Tudo bem?")]

"""Fase 3: o que o Claude pode fazer sozinho e o que pede o sim do dono."""
import pytest

import politica

P = "C:/projetos/site"


@pytest.mark.parametrize("cmd,motivo", [
    ("git push origin main", "publicar"),
    ("npx vercel --prod", "publicar"),
    ("vercel", "publicar"),
    ("vercel deploy", "publicar"),
    ("npm publish", "publicar"),
    ("gh pr create --fill", "publicar"),
    ("rm -rf src", "apagar"),
    ("Remove-Item -Recurse C:/fotos", "apagar"),
    ("git reset --hard HEAD~3", "apagar"),
    ("del /q *.txt", "apagar"),
    ("curl -X POST https://api.x.com/send -d 'oi'", "mandar"),
    ("Send-MailMessage -To a@b.c", "mandar"),
    ("shutdown /s /t 0", "mexer no sistema"),
])
def test_comandos_que_pedem_sim(cmd, motivo):
    d = politica.decidir("Bash", {"command": cmd}, P)
    assert d["decisao"] == "perguntar" and d["motivo"] == motivo, (cmd, d)


@pytest.mark.parametrize("cmd", ["npm install", "npm run build", "pytest -q", "git status", "git commit -m x",
                                 "vercel whoami", "rm -rf node_modules", "Remove-Item -Recurse dist",
                                 "curl https://exemplo.com", "ffmpeg -i a.mp4 b.mp4", "python -m http.server"])
def test_comandos_comuns_sao_liberados(cmd):
    assert politica.decidir("Bash", {"command": cmd}, P)["decisao"] == "liberar", cmd


def test_edicao_dentro_e_fora_da_pasta():
    assert politica.decidir("Write", {"file_path": "C:/projetos/site/index.html"}, P)["decisao"] == "liberar"
    assert politica.decidir("Edit", {"file_path": "C:/projetos/site-velho/x.js"}, P)["decisao"] == "perguntar"
    assert politica.decidir("Edit", {"file_path": "C:/Windows/x.ini"}, P)["motivo"] == "fora da pasta"


def test_nunca_mexe_no_proprio_jarvis():
    tok = str(politica.PASTA_DADOS / "nucleo.token")
    assert politica.decidir("Read", {"file_path": tok}, P)["decisao"] == "negar"
    assert politica.decidir("Bash", {"command": "curl -X POST http://127.0.0.1:8795/aprovacao/x"}, P)["decisao"] == "negar"
    assert politica.decidir("Bash", {"command": "type nucleo.token"}, P)["decisao"] == "negar"


def test_leitura_e_mcp():
    assert politica.decidir("Read", {"file_path": "C:/qualquer.txt"}, P)["decisao"] == "liberar"
    assert politica.decidir("WebSearch", {"query": "x"}, P)["decisao"] == "liberar"
    assert politica.decidir("mcp__gmail__search_threads", {}, P)["decisao"] == "liberar"
    assert politica.decidir("mcp__gmail__send_message", {}, P)["decisao"] == "perguntar"
    assert politica.decidir("FerramentaNova", {}, P)["decisao"] == "perguntar"


def test_pergunta_do_claude_e_repassada():
    d = politica.decidir("AskUserQuestion", {"questions": [{"question": "Qual cor?"}]}, P)
    assert d["decisao"] == "repassar" and "Qual cor?" in d["titulo"]

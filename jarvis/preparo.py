# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""O que cada função precisa ter no PC: o que já tem, o que falta e o botão que resolve.

    itens()            -> a lista da página Configurações, O que instalar
    fazer("ouvido")    -> baixa ou abre a página oficial; devolve o que dizer
    texto()            -> o mesmo em uma linha, para o cérebro responder "o que falta instalar?"

Ligação não precisa de cabo de áudio virtual (VB-CABLE) nem de driver: a voz entra direto na página do WhatsApp (ligacoes.py).
"""
from __future__ import annotations

import os
import shutil
import threading
from pathlib import Path

SITES = {"navegador": "https://www.google.com/chrome/", "claude": "https://claude.com/claude-code",
         "obsidian": "https://obsidian.md/download", "ollama": "https://ollama.com/download"}
_ouvido = {"estado": "", "erro": ""}


def _tem_ouvido() -> bool:
    raiz = os.environ.get("HF_HUB_CACHE") or Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub"
    return any(Path(raiz).glob("models--Systran--faster-whisper-small/snapshots/*/model.bin"))


def _chave() -> bool:
    import cerebro
    return cerebro.tem_chave()


def _navegador() -> bool:
    import navegador
    return bool(navegador._chrome())


def _ligacoes() -> bool:
    import servidor
    e = servidor._estado_ligacoes()
    return bool(e["cfg"].get("ligado")) and e["linha"] == "pronta"


def _celular() -> bool:
    import nucleo_cliente
    return bool((nucleo_cliente.get("/celular", 3) or {}).get("aparelhos"))


def _claude() -> bool:
    import ias
    return bool(ias._claude())


def _obsidian() -> bool:
    import notas
    return bool(notas.achar_pasta())


def _ollama() -> bool:
    return bool(shutil.which("ollama")) or (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe").exists()


# id, grupo, ícone, nome, para que serve, botão, página das Configurações (vazio = eu resolvo em fazer()), já tem?
ITENS = [
    ("gemini", "Para funcionar", "chip", "Chave do Gemini", "É o que me faz pensar. Grátis, sem cartão.", "Colocar a chave", "cerebro", _chave),
    ("navegador", "Para funcionar", "link", "Chrome ou Edge", "Uso para mexer em sites e para as ligações. O Edge já vem com o Windows.", "Baixar o Chrome", "", _navegador),
    ("ligacoes", "Para ligar e atender", "telefone", "Ligações do WhatsApp",
     "Não precisa instalar nada, nem o VB-CABLE. É só ligar a chave e ler o código com o WhatsApp do celular.", "Ligar", "ligacoes", _ligacoes),
    ("celular", "Para usar no celular", "celular", "App para Android", "O app já vem comigo. Aponte a câmera do celular para o código e instale.", "Mostrar o código", "celular", _celular),
    ("ouvido", "Só se você quiser", "som", "Ouvido no PC", "Para a opção Sempre ouvindo e para responder sim ou não falando. São 480 MB; baixo sozinho na primeira vez, ou agora.", "Baixar agora", "", _tem_ouvido),
    ("claude", "Só se você quiser", "foguete", "Claude Code", "Só para quem quer mandar trabalhos para o Claude. Usa a sua conta do Claude. Sem ele, eu faço com o Gemini.", "Ver como instalar", "", _claude),
    ("obsidian", "Só se você quiser", "livro", "Obsidian", "Para eu ler e escrever nas suas notas. Depois de instalar, crie um cofre e eu acho sozinho.", "Baixar", "", _obsidian),
    ("ollama", "Só se você quiser", "chip", "Ollama", "Para pensar com uma IA que roda no seu PC, sem internet. Pede um PC forte.", "Baixar", "", _ollama),
]


def itens() -> list[dict]:
    out = []
    for i, grupo, icone, nome, para, botao, pagina, tem in ITENS:
        try:
            ok = bool(tem())
        except Exception:  # noqa: BLE001 — na dúvida mostro como falta, com o botão
            ok = False
        x = {"id": i, "grupo": grupo, "icone": icone, "nome": nome, "para": para, "botao": botao, "pagina": pagina, "tem": ok}
        if i == "ouvido" and not ok:
            x.update(_ouvido)
        out.append(x)
    return out


def _baixar_ouvido() -> None:
    try:
        import pipeline
        pipeline.whisper()
        _ouvido.update(estado="", erro="")
    except Exception as e:  # noqa: BLE001
        _ouvido.update(estado="erro", erro=str(e)[:140])


def fazer(qual: str) -> str:
    if qual == "ouvido":
        if _ouvido["estado"] != "baixando":
            _ouvido.update(estado="baixando", erro="")
            threading.Thread(target=_baixar_ouvido, daemon=True).start()
        return "Baixando. Pode continuar usando o PC."
    if qual not in SITES:
        raise ValueError("não conheço esse item")
    import sistema
    sistema.abrir(SITES[qual])
    return "Abri a página oficial. Depois de instalar, clique em Conferir de novo."


def texto() -> str:
    falta = [f"{x['nome']} ({x['para']})" for x in itens() if not x["tem"]]
    return ("Nada a instalar. " if not falta else "Ainda não tem: " + "; ".join(falta) + " ") + "Os botões ficam em Configurações, O que instalar."

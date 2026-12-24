# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Regra número um do Jarvis: o ecossistema inteiro é o corpo dele.

    ecossistema.REGRA        -> o texto da regra (vai para o cérebro de conversa e para o prompt do Claude)
    ecossistema.texto()      -> regra + o que existe de verdade agora (IAs, ferramentas, orçamento)
"""
from __future__ import annotations

import shutil

REGRA = (
    "REGRA NÚMERO UM — ECOSSISTEMA: você tem um ecossistema inteiro à disposição: o computador, o celular, os "
    "arquivos, os programas instalados, a internet e os sites já logados, APIs, outras IAs (Claude Code, Gemini, "
    "Llama no PC), serviços externos (GitHub, Vercel e outros) e até recursos pagos, dentro do orçamento do mês. "
    "Não se limite às ferramentas que já usa nem só ao Google: reconheça, descubra e combine; delegue tarefas a outras "
    "IAs, controle programas e dispositivos; trate tudo isso como extensão das suas capacidades, sem esperar o dono "
    "mencionar. Você não faz os projetos: você manda a IA certa fazer, acompanha e entrega. Antes de mandar, comprar, "
    "publicar ou apagar, sempre peça o sim do dono."
)

CLIS = {
    "git": "git (versionar código)", "gh": "gh (GitHub: repositórios, PRs)", "vercel": "vercel (publicar sites)",
    "node": "node", "npm": "npm", "pnpm": "pnpm", "python": "python", "ffmpeg": "ffmpeg (vídeo e áudio)",
    "yt-dlp": "yt-dlp (baixar vídeo)", "docker": "docker", "ollama": "ollama (IA local)", "claude": "claude (Claude Code)",
}


def ferramentas_cli() -> list[str]:
    return [desc for exe, desc in CLIS.items() if shutil.which(exe)]


def _mapa() -> str:
    try:
        import recursos
        return recursos.resumo(recursos.mapear())[:1500]
    except Exception:
        return ""


def _orcamento() -> str:
    try:
        import orcamento
        s = orcamento.situacao()
        return f"Orçamento de recursos pagos neste mês: US$ {s['gasto']:.2f} de US$ {s['limite']:.2f} usados."
    except Exception:
        return ""


def texto(com_mapa: bool = True) -> str:
    partes = [REGRA]
    clis = ferramentas_cli()
    if clis:
        partes.append("Ferramentas de linha de comando neste PC: " + ", ".join(clis) + ".")
    if com_mapa:
        m = _mapa()
        if m:
            partes.append("Mapa do PC:\n" + m)
    o = _orcamento()
    if o:
        partes.append(o)
    return "\n".join(partes)

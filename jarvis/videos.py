# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Pôr um vídeo do YouTube para tocar, na hora e sem IA: acha pela pesquisa e abre já tocando.

    videos.tocar("lofi")              -> 'Coloquei "Lofi Girl…" para tocar.'      (no navegador dele, com a conta dele)
    videos.tocar("", celular=True)    -> uma música que está tocando muito, no app do YouTube do celular
"""
from __future__ import annotations

import json
import random
import re

_SO_VIDEO = "EgIQAQ%3D%3D"            # filtro do próprio YouTube: só vídeos
_ACHADO = re.compile(r'"videoRenderer":\{"videoId":"([\w-]{11})".*?"title":\{"runs":\[\{"text":("(?:[^"\\]|\\.)*")', re.S)
BAIXAR = None                         # os testes trocam: fn(termo) -> html


def _pagina(termo: str) -> str:
    if BAIXAR:
        return BAIXAR(termo)
    import httpx
    from urllib.parse import quote_plus
    r = httpx.get(f"https://www.youtube.com/results?search_query={quote_plus(termo)}&sp={_SO_VIDEO}&hl=pt-BR&gl=BR", timeout=12, follow_redirects=True,
                  headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Accept-Language": "pt-BR"})
    r.raise_for_status()
    return r.text


def achar(termo: str) -> list[tuple[str, str]]:
    return [(i, json.loads(t)) for i, t in _ACHADO.findall(_pagina(termo))][:8]


def tocar(termo: str = "", celular: bool = False) -> str:
    termo = " ".join((termo or "").split())[:150]
    vs = achar(termo or "clipe oficial música brasileira mais tocada")
    if not vs:
        raise RuntimeError("não achei esse vídeo no YouTube")
    vid, titulo = vs[0] if termo else random.choice(vs[:5])
    url = f"https://www.youtube.com/watch?v={vid}"
    if celular:
        import celular_mao
        celular_mao.fazer({"acao": "mandar_link", "alvo": url})
    else:
        import sistema
        if not sistema.abrir(url):
            raise RuntimeError("não consegui abrir o navegador")
    return f"Coloquei “{titulo[:80]}” para tocar" + (" no celular." if celular else ".")

# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Habilidades em arquivos: cada tipo de trabalho tem um .md com "quando usar" e os passos.

Pastas: habilidades/ (vem com o Jarvis) e dados/habilidades/ (as do dono, fora do git; a do dono ganha se o nome
for igual). Formato:

    ---
    nome: site
    quando: site, página, landing, loja
    ---
    Passos e cuidados…
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import onde

BASE = Path(__file__).resolve().parent.parent
PASTAS = [BASE / "habilidades", onde.DADOS / "habilidades"]


def _sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def _ler(arq: Path) -> dict | None:
    try:
        bruto = arq.read_text(encoding="utf-8-sig")
    except Exception:
        return None
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", bruto, re.S)
    cab, corpo = (m.group(1), m.group(2)) if m else ("", bruto)
    meta = {}
    for l in cab.splitlines():
        if ":" in l:
            k, v = l.split(":", 1)
            meta[k.strip().lower()] = v.strip()
    nome = meta.get("nome") or arq.stem
    quando = [_sem_acento(p.strip()) for p in meta.get("quando", "").split(",") if p.strip()]
    return {"nome": nome, "quando": quando, "texto": corpo.strip(), "arquivo": str(arq)}


def todas() -> list[dict]:
    por_nome: dict[str, dict] = {}
    for pasta in PASTAS:
        if pasta.is_dir():
            for arq in sorted(pasta.glob("*.md")):
                h = _ler(arq)
                if h:
                    por_nome[h["nome"]] = h
    return list(por_nome.values())


def escolher(pedido: str, maximo: int = 3) -> list[dict]:
    alvo = " " + re.sub(r"[^a-z0-9]+", " ", _sem_acento(pedido or "")) + " "
    pontos = []
    for h in todas():
        n = sum(1 for p in h["quando"] if p and (" " + p + " ") in alvo)
        if n:
            pontos.append((n, h))
    pontos.sort(key=lambda x: -x[0])
    return [h for _, h in pontos[:maximo]]

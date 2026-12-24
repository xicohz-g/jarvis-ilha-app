# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Iniciativa: quando um trabalho precisa do dono, o Jarvis fala primeiro e já ouve a resposta.

    entender_sim_nao("pode mandar")  -> True
    entender_sim_nao("não, espera")  -> False
    entender_sim_nao("o quê?")       -> None   (não deu para entender)
"""
from __future__ import annotations

import re
import unicodedata

_NAO = {"nao", "não", "nem", "negativo", "cancela", "cancelar", "para", "pare", "espera", "segura", "nega", "jamais",
        "nunca", "deixa", "agora nao"}
_SIM = {"sim", "pode", "manda", "mande", "libera", "liberado", "ok", "okay", "claro", "beleza", "blz", "vai", "faz",
        "faca", "autorizo", "autorizado", "aprovado", "aprovo", "isso", "positivo", "bora", "fechado", "certo",
        "confirmo", "confirma", "yes", "s", "segue", "siga", "continua", "uhum", "aham"}
_FRASES_NAO = ("nao pode", "nao deixa", "nao manda", "nao faz", "agora nao", "melhor nao", "deixa pra la")


def _limpo(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z ]+", " ", t).strip()


def entender_sim_nao(texto: str) -> bool | None:
    t = _limpo(texto)
    if not t:
        return None
    if any(f in t for f in _FRASES_NAO):
        return False
    palavras = t.split()
    nao = any(p in _NAO for p in palavras)
    sim = any(p in _SIM for p in palavras)
    if nao and not sim:
        return False
    if sim and not nao:
        return True
    if nao and sim:   # "não, pode sim" / "sim… não": vale a primeira palavra decisiva
        for p in palavras:
            if p in _NAO:
                return False
            if p in _SIM:
                return True
    return None

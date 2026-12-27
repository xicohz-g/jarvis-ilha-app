# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""O Jarvis mudando o próprio jeito quando o dono reclama ou pede: some com a ilha, fala menos, troca de voz, de cor, de nome.

    entender("respostas", "curtas")  -> ("conversar", "tamanho", "curto", "Vou responder mais curto.")

Só mexe no que está em LISTA. Nada aqui dá acesso, apaga coisa ou afrouxa segurança.
"""
from __future__ import annotations

import re

import notas

_CORES = {"azul": "#4DA3FF", "ciano": "#5CE1FF", "verde": "#4BE38B", "roxo": "#B48CFF", "rosa": "#FF7FC4", "vermelho": "#FF5D62",
          "laranja": "#FF9A4D", "amarelo": "#FFD15C", "branco": "#F2F4F7"}
_VOZES = {"charon": "Charon", "orus": "Orus", "puck": "Puck", "fenrir": "Fenrir", "kore": "Kore", "aoede": "Aoede"}

# nome | seção | campo | tipo ou opções | o que muda (vai para a IA)
LISTA = {
    "ilha": ("entalho", "ligada", bool, "a ilha no topo da tela"),
    "hora_na_ilha": ("entalho", "hora", bool, "o relógio dentro da ilha"),
    "ilha_em_tela_cheia": ("entalho", "esconder_tela_cheia", "nao", "a ilha por cima de jogo e vídeo em tela cheia"),
    "respostas": ("conversar", "tamanho", {"curto": "curt|pouc|menos|direto|resum", "medio": "medi|normal", "detalhado": "detalh|long|compl|mais"}, "curto|medio|detalhado"),
    "jeito": ("conversar", "tom", {"amigo": "amig|normal|leve", "mordomo": "mordom|formal|educad", "engracado": "engrac|piad|zoeir", "serio": "seri|profission"}, "amigo|mordomo|engracado|serio"),
    "apelido": ("conversar", "apelido", str, "como chamar ele; vazio tira"),
    "regra": ("conversar", "regras", "junta", "algo que ele sempre ou nunca quer (“não me chame de senhor”); vazio apaga todas"),
    "falar_primeiro": ("ajustes", "iniciativa", bool, "puxar assunto por voz quando um trabalho precisa dele"),
    "falar_em_voz_alta": ("ajustes", "falar", bool, "responder falando"),
    "como_me_ouvir": ("ajustes", "modo_voz", {"chamar": "sempre|chama|nome|direto", "apertar": "apert|atalho|botao|normal|nao", "segurar": "segur", "conversa": "conversa|ativa"},
                      "chamar (microfone sempre aberto, respondo quando disser o meu nome) | apertar | segurar | conversa"),
    "volume_da_voz": ("ajustes", "volume", int, "0 a 100"),
    "voz": ("cerebro", "voz_live", {k: k for k in _VOZES}, "charon (grave) · orus (firme) · puck (animada) · fenrir (enérgica) · kore (feminina firme) · aoede (feminina leve)"),
    "tema": ("ajustes", "tema", {"claro": "clar", "escuro": "escur|pret"}, "claro|escuro"),
    "cor": ("mascote", "olhos", "cor", "a cor dos meus olhos e dos destaques"),
    "nome_dele": ("perfil", "nome", str, "como ele se chama"),
    "meu_nome": ("perfil", "assistente", str, "como eu me chamo"),
    "cidade": ("ajustes", "cidade", str, "cidade do tempo"),
}


_QUEIXA = re.compile(r"\bnao (to|tou|estou|ando|tava) (gostando|curtindo)|\bnao (gostei|gosto|curti)|incomod|atrapalh|irrit|\bfala(ndo)? (demais|muito)|"
                     r"\b(muito|bem|meio) (grande|comprid|long|chat|fei|formal|seri)|\b(fei|chat)[oa]\b|cansei|odei|enche o saco")
_ORDEM = re.compile(r"\b(tir[ae]|remov[ae]|deslig[ae]|desativ[ae]|sum[ae]|fech[ae]|escond[ae]|mud[ae]|troc[ae]|coloc[ae]|coloque|bot[ae]|poe|deix[ae]|para (de|com)|pare|quero|pode|"
                    r"respond[ae]|seja|diminu[ai]|aument[ae]|volt[ae]|sim|claro|bora|faz|faca|me cham[ae]|nunca mais)\b")


def so_reclamou(frase: str, a: dict) -> str:
    """Reclamação não é ordem. A IA às vezes oferecia e já fazia na mesma frase: aqui ela é barrada até ele dizer que quer."""
    if not (a.get("tipo") == "ajuste" or (a.get("tipo") == "ilha" and a.get("cmd") == "desligar")):
        return ""
    t = notas.limpo(frase or "")
    if not _QUEIXA.search(t) or _ORDEM.search(t):
        return ""
    return "AINDA NÃO FIZ: ele reclamou, não pediu. Se você ainda não ofereceu, ofereça em uma frase; depois pare e espere o sim dele. Não diga que fez."


def para_ia() -> str:
    return " · ".join(f"{k} ({d})" if t is not bool else f"{k}=sim|nao ({d})" for k, (_, _, t, d) in LISTA.items())


def _sim(v: str) -> bool:
    return notas.limpo(v).strip() not in ("nao", "off", "desligar", "desligado", "tirar", "tira", "false", "0", "sem")


def entender(nome: str, valor, atual: dict | None = None) -> tuple[str, str, object, str]:
    n = notas.limpo(nome).strip().replace(" ", "_")
    if n not in LISTA:
        raise ValueError("isso eu não mudo sozinho; está em Configurações")
    sec, campo, tipo, _ = LISTA[n]
    v = str(valor if valor is not None else "").strip()
    q = notas.limpo(v)
    if tipo is bool or tipo == "nao":
        on = _sim(v or "sim")
        frase = {"hora_na_ilha": ("A hora voltou para a ilha.", "Tirei a hora da ilha."),
                 "ilha_em_tela_cheia": ("A ilha fica por cima até em tela cheia.", "A ilha some quando algo ocupar a tela toda."),
                 "falar_primeiro": ("Volto a falar primeiro quando precisar de você.", "Não puxo mais assunto. Só aviso na tela."),
                 "falar_em_voz_alta": ("Volto a responder falando.", "Respondo só por escrito.")}.get(n, ("Liguei.", "Desliguei."))[0 if on else 1]
        return sec, campo, (not on if tipo == "nao" else on), frase
    if isinstance(tipo, dict):
        k = next((k for k, r in tipo.items() if q == k or re.search(rf"\b(?:{r})", q)), None)
        if not k:
            raise ValueError("as opções são " + ", ".join(tipo))
        frase = {"respostas": {"curto": "Vou responder mais curto.", "medio": "Respostas de tamanho médio.", "detalhado": "Vou explicar com mais detalhes."}.get(k),
                 "voz": "Troquei de voz. A próxima resposta já vem com ela.", "tema": f"Tema {k}.", "jeito": "Mudei o meu jeito de falar.",
                 "como_me_ouvir": {"chamar": "Agora fico sempre ouvindo. É só começar pelo meu nome.", "apertar": "Parei de ficar ouvindo. Agora é só pelo atalho.",
                                   "segurar": "Agora é segurar o atalho para falar.", "conversa": "Voz ativa: aperta uma vez e a conversa segue."}.get(k)}[n]
        return sec, campo, _VOZES.get(k, k), frase
    if tipo is int:
        m = re.search(r"\d+", v)
        if not m:
            raise ValueError("faltou o número, de 0 a 100")
        x = min(100, int(m[0]))
        return sec, campo, x, f"Minha voz ficou em {x}%."
    if tipo == "cor":
        c = _CORES.get(q) or (v if re.fullmatch(r"#[0-9a-fA-F]{6}", v) else None)
        if not c:
            raise ValueError("cores que eu sei: " + ", ".join(_CORES))
        return sec, campo, c, "Mudei de cor."
    if tipo == "junta":
        velha = str((atual or {}).get(campo) or "").strip()
        if v and notas.limpo(v) in notas.limpo(velha):
            return sec, campo, velha, "Já é assim."
        return sec, campo, (velha + ("\n" if velha else "") + v)[-1200:] if v else "", "Combinado." if v else "Esqueci as regras que você tinha me dado."
    if not v and n != "apelido":
        raise ValueError("faltou dizer qual")
    return sec, campo, v[:60], "Combinado." if n in ("apelido", "nome_dele") else f"Agora eu sou {v[:60]}." if n == "meu_nome" else f"Tempo de {v[:60]}."

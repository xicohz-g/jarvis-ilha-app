# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Comandos simples que o Jarvis faz NA HORA, sem IA e sem virar trabalho: abrir, fechar, volume, música, bloquear…

    rapido.tentar("abre a steam e coloca o volume em 30")  -> "Abri Steam. Volume em 30%."
    rapido.tentar("faz um site")                           -> None   (não é comigo)

Só age quando entende a frase inteira; na dúvida devolve None e quem decide é a IA.
"""
from __future__ import annotations

import re
import unicodedata

SITES = {"youtube": "https://www.youtube.com", "gmail": "https://mail.google.com", "google": "https://www.google.com",
         "instagram": "https://www.instagram.com", "facebook": "https://www.facebook.com", "netflix": "https://www.netflix.com",
         "chatgpt": "https://chatgpt.com", "gemini": "https://gemini.google.com", "github": "https://github.com",
         "twitter": "https://x.com", "tiktok": "https://www.tiktok.com", "twitch": "https://www.twitch.tv",
         "whatsapp web": "https://web.whatsapp.com", "google drive": "https://drive.google.com",
         "mercado livre": "https://www.mercadolivre.com.br", "amazon": "https://www.amazon.com.br"}
APELIDOS = {"cs": "Counter-Strike 2", "cs2": "Counter-Strike 2", "chrome": "Google Chrome", "edge": "Microsoft Edge", "vs code": "Visual Studio Code",
            "vscode": "Visual Studio Code", "obs": "OBS Studio", "valorante": "VALORANT", "roblox": "Roblox Player",
            "calculadora do windows": "Calculadora", "explorador": "Explorador de Arquivos", "meus arquivos": "Explorador de Arquivos"}
_FORA = re.compile(r"\b(por favor|por gentileza|pra mim|para mim|pfv|ai|agora|rapidinho|no (meu )?(pc|computador)|na tela)\b")
_COMECO = re.compile(r"^((ei|oi|ok|hey|e|jarvis|voce|vc|tu|pode|poderia|consegue|quero|que|eu|queria|me|preciso)\s+)+")
_ARTIGO = re.compile(r"^((o|a|os|as|um|uma|meu|minha|app|aplicativo|programa|site|jogo|do|da|de)\s+)+")
_ABRIR = re.compile(r"^(?:abr(?:a|e|ir|indo)|inici(?:a|e|ar)|execut(?:a|e|ar)|rod(?:a|e|ar))\s+(.+)$")
_FECHAR = re.compile(r"^(?:fech(?:a|e|ar)|encerr(?:a|e|ar))\s+(.+)$")
_VOL = re.compile(r"^(?:(?:coloc|bot|poe|ponh|deix|mud|ajust)\w*\s+)?(?:o\s+)?(?:volume|som)\s+(?:do pc\s+)?(?:em|para|pra|no|a)?\s*(\d{1,3})\s*(?:%|por cento)?$")
_VOL_MAIS = re.compile(r"^(?:aument|sob|sub)\w*\s+(?:o\s+)?(?:volume|som)(?:\s+(em|para|pra)\s+(\d{1,3})\s*%?)?$")
_VOL_MENOS = re.compile(r"^(?:abaix|diminu|baix)\w*\s+(?:o\s+)?(?:volume|som)(?:\s+(em|para|pra)\s+(\d{1,3})\s*%?)?$")
_FIXAS = [
    (r"(tira|corta|desliga)r? o som|muta(r)?( o (pc|som))?|(deixa|coloca) no mudo", {"tipo": "pc", "acao": "mudo", "valor": "sim"}),
    (r"desmuta(r)?( o (pc|som))?|(liga|volta)r? o som|tira(r)? do mudo", {"tipo": "pc", "acao": "mudo", "valor": "nao"}),
    (r"(bloqueia|bloqueie|bloquear|tranca|tranque)( o| a)?( pc| computador| tela)?", {"tipo": "pc", "acao": "bloquear"}),
    (r"(tira|tire|tirar|faz) (um )?print( da tela)?", {"tipo": "pc", "acao": "print"}),
    (r"(mostra|mostre|mostrar) a area de trabalho|minimiza(r)? tudo", {"tipo": "pc", "acao": "mostrar_area"}),
    (r"(pausa|pause|pausar|para|pare|parar)( a)? musica", {"tipo": "musica", "cmd": "pausar"}),
    (r"(toca|toque|tocar|continua|solta|da play)( n?a| uma)? musica", {"tipo": "musica", "cmd": "tocar"}),
    (r"(desativ|deslig|tir|escond|remov|fech|ocult)(a|e|ar|er|ir)( a)? ilha( da| na)?( minha)?( tela)?|sem ilha", {"tipo": "ilha", "cmd": "desligar"}),
    (r"(ativ|lig|mostr|volt|reativ|abr|coloc)(a|e|ar|ir)( com)?( a)? ilha( na| da| pra| para)?( a)?( minha)?( tela)?", {"tipo": "ilha", "cmd": "ligar"}),
    (r"(proxima|passa( a)?|pula( a)?)( musica)", {"tipo": "musica", "cmd": "proxima"}),
    (r"(musica anterior|volta(r)? a musica)", {"tipo": "musica", "cmd": "anterior"}),
]
_CELULAR = [       # (frase inteira, ordem)
    (r"(liga|liga|acende|ligue|acenda)r? (a )?lanterna( do celular)?", {"acao": "lanterna", "valor": "sim"}),
    (r"(desliga|apaga|desligue|apague)r? (a )?lanterna( do celular)?", {"acao": "lanterna", "valor": "nao"}),
    (r"(cade|onde (esta|ta|deixei|foi parar)|ach(a|e|ar)|encontr(a|e|ar)|procur(a|e|ar)|toc(a|que|ar)|perdi)( o)?( meu)? (celular|telefone)", {"acao": "achar"}),
    (r"(quanto( de| ta de| tem de)?|como (esta|ta)|qual)?( a)? ?bateria (do|no)( meu)? (celular|telefone)", {"acao": "bateria"}),
    (r"(silencia|silencie|silenciar)( o)?( meu)? (celular|telefone)", {"acao": "nao_perturbe", "valor": "sim"}),
]
_VOL_CEL = re.compile(r"^(?:(?:coloc|bot|poe|ponh|deix|mud|ajust)\w*\s+)?(?:o\s+)?(?:volume|som)\s+do\s+(?:meu\s+)?celular\s+(?:em|para|pra|no|a)?\s*(\d{1,3})\s*(?:%|por cento)?$")
_JANELA = re.compile(r"^(minimiz|maximiz)(?:a|e|ar)\s+(.+)$")


def limpo(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[!?,;]|\.(?=\s|$)", " ", t).split())


def achar_programa(nome: str) -> dict | None:
    """Só com certeza: nome igual, ou todas as palavras pedidas dentro do nome."""
    import recursos
    alvo = limpo(APELIDOS.get(nome, nome))
    if not alvo:
        return None
    apps = [(limpo(a["nome"]), a) for a in recursos.mapear()["apps"]]
    igual = next((a for n, a in apps if n == alvo or n.replace(" ", "") == alvo.replace(" ", "")), None)
    if igual:
        return igual
    if len(alvo) < 4:
        return None
    dentro = sorted((len(n), i, a) for i, (n, a) in enumerate(apps)      # "mapa" não é "Mapa de Caracteres"
                    if set(alvo.split()) <= set(n.split()) and len(alvo) >= len(n) * 0.45)
    return dentro[0][2] if dentro else None


def _abrir(que: str) -> dict | None:
    que = _ARTIGO.sub("", que + " ").strip()
    a = achar_programa(que)
    if a:
        return {"tipo": "abrir", "alvo": a["nome"], "nome": a["nome"]}
    if que == "spotify":
        return {"tipo": "abrir", "alvo": "spotify", "nome": "o Spotify"}
    if que in SITES:
        return {"tipo": "abrir", "alvo": SITES[que], "nome": que.capitalize()}
    if que in ("navegador", "internet"):
        return {"tipo": "abrir", "alvo": "navegador", "nome": "o navegador"}
    if re.fullmatch(r"(https?://)?[\w-]+(\.[\w-]+)*\.(com|br|net|org|io|app|dev)(/\S*)?", que):
        return {"tipo": "abrir", "alvo": que if "://" in que else "https://" + que, "nome": que}
    return None


def _janela(acao: str, que: str) -> dict | None:
    """Só janela de programa conhecido: "fecha a aba" ou "fecha o pedido" não é comigo."""
    que = _ARTIGO.sub("", que + " ").strip()
    a = achar_programa(que)
    return {"tipo": "pc", "acao": acao, "alvo": a["nome"], "alvo2": que} if a else None


def _um(p: str, antes: str = "") -> dict | None:
    p = _COMECO.sub("", p + " ").strip()
    for rx, a in _FIXAS:
        if re.fullmatch(rx, p):
            return dict(a)
    for rx, a in _CELULAR:
        if re.fullmatch(rx, p):
            return {"tipo": "celular", **a}
    m = _VOL_CEL.match(p)
    if m:
        return {"tipo": "celular", "acao": "volume", "valor": m.group(1)}
    m = _VOL.match(p)
    if m:
        return {"tipo": "pc", "acao": "volume", "valor": m.group(1)}
    for rx, s in ((_VOL_MAIS, "+"), (_VOL_MENOS, "-")):
        m = rx.match(p)
        if m:
            v = m.group(2) or "15"
            return {"tipo": "pc", "acao": "volume", "valor": v if m.group(1) in ("para", "pra") else s + v}
    m = _ABRIR.match(p)
    if m:
        return _abrir(m.group(1))
    m = _FECHAR.match(p)
    if m:
        return _janela("fechar_janela", m.group(1))
    m = _JANELA.match(p)
    if m:
        return _janela("minimizar" if m.group(1) == "minimiz" else "maximizar", m.group(2))
    if antes == "abrir":                                # "abre a steam e o discord"
        return _abrir(p)
    return _janela(antes, p) if antes in ("fechar_janela", "minimizar", "maximizar") else None


def entender(texto: str) -> list[dict] | None:
    t = limpo(texto)
    if not t or len(t) > 160:
        return None
    t = " ".join(_FORA.sub(" ", t).split())
    inteiro = _um(t)          # "abre o Paint e Cia" pode ser um nome só
    if inteiro:
        return [inteiro]
    out, antes = [], ""
    for p in re.split(r"\s+(?:e depois|e tambem|depois|tambem|e)\s+", t):
        a = _um(p, antes)
        if not a:
            return None
        antes = a.get("acao") or a["tipo"]
        out.append(a)
    return out[:6] or None


def executar(acoes: list[dict]) -> str:
    """Faz tudo e devolve uma frase. Uma que falha não segura as outras; só levanta erro se nenhuma deu."""
    import maos
    import sistema
    feito, erros = [], []
    for a in acoes:
        try:
            if a["tipo"] == "abrir":
                if not sistema.abrir(str(a.get("alvo") or "")):
                    raise ValueError(f"não achei como abrir {a.get('nome') or a.get('alvo')}")
                feito.append(f"Abri {a.get('nome') or a['alvo']}.")
            elif a["tipo"] == "musica":
                sistema.tecla_midia(a.get("cmd") or "alternar")
                feito.append("Pronto.")
            elif a["tipo"] == "ilha":
                import servidor
                feito.append(servidor.ligar_ilha(a["cmd"] != "desligar"))
            elif a["tipo"] == "celular":
                import celular_mao
                if a.get("acao") not in celular_mao.SIMPLES:
                    raise ValueError("isso eu não faço direto")
                feito.append(celular_mao.fazer({k: v for k, v in a.items() if k != "tipo"}))
            elif a["tipo"] == "pc" and a.get("acao") in SEGURAS:
                try:
                    feito.append(maos.fazer({k: a[k] for k in ("acao", "alvo", "valor") if k in a}))
                except ValueError:
                    if not a.get("alvo2"):
                        raise
                    feito.append(maos.fazer({"acao": a["acao"], "alvo": a["alvo2"]}))   # o título usa só um pedaço do nome
            else:
                raise ValueError("isso eu não faço direto")
        except Exception as e:  # noqa: BLE001
            erros.append(str(e)[:160])
    if not feito:
        raise RuntimeError("; ".join(erros) or "nada para fazer")
    return " ".join(feito + ["Mas " + e + "." for e in erros])


# o que a IA pode pedir para fazer direto: nada que apague, mande ou digite
SEGURAS = {"volume", "mudo", "brilho", "bloquear", "print", "mostrar_area", "focar", "minimizar", "maximizar", "fechar_janela"}


def da_ia(acoes) -> list[dict]:
    """Confere o que a IA propôs: programa que existe, site https ou ação segura. Uma estranha derruba todas."""
    out = []
    for a in acoes if isinstance(acoes, list) else []:
        t = a.get("tipo") if isinstance(a, dict) else ""
        if t == "abrir":
            alvo = str(a.get("alvo") or "").strip()
            b = _abrir(limpo(alvo)) or ({"tipo": "abrir", "alvo": alvo, "nome": alvo[8:60]} if re.fullmatch(r"https://[^\s\"<>]+", alvo) else None)
        elif t == "pc" and a.get("acao") in SEGURAS:
            b = {k: str(a[k]) for k in ("tipo", "acao", "alvo", "valor") if a.get(k) is not None}
        elif t == "musica" and a.get("cmd") in ("tocar", "pausar", "proxima", "anterior"):
            b = {"tipo": "musica", "cmd": a["cmd"]}
        else:
            b = None
        if not b:
            return []
        out.append(b)
    return out[:6]


def tentar(texto: str) -> str | None:
    acoes = entender(texto)
    if not acoes:
        return None
    try:
        return executar(acoes)
    except Exception as e:  # noqa: BLE001 — a IA tenta de outro jeito
        if all(a["tipo"] == "celular" for a in acoes):      # nenhuma IA alcança um celular desligado
            return f"Não deu: {e}."
        return None

# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Cérebro do Jarvis Ilha: Gemini (grátis) por REST.

Uma chamada faz tudo: ouve o áudio (ou lê o texto), responde curto e diz quais
ações tomar, num JSON. Se precisar olhar algo (WhatsApp, e-mail, agenda…), pede
"consultas"; o servidor busca e chama de novo com os resultados.
Usa a MESMA chave do Jarvis X (jarvis-x/motor/config/api_keys.json), lida na hora.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path

import cota
import creditos
import dados

# Reserva quando o Gemini ao vivo (aovivo.py) não conecta. Os 2.5 saíram do ar em 12/2026 (404).
MODELOS_RAPIDO = ("gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.5-flash", "gemini-3.8-flash")
MODELOS_ESPERTO = ("gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-flash-lite-latest")
MODELOS = MODELOS_ESPERTO
ESCOLHIVEIS = [
    {"id": "auto", "nome": "Gemini ao vivo (grátis)", "desc": "Voz direta, começa a responder em menos de 2 s. Se cair, uso a reserva sozinho."},
    {"id": "gemini-3.5-flash", "nome": "Reserva: Gemini 3.5 Flash", "desc": "Usado só se o ao vivo não conectar."},
    {"id": "gemini-3.5-flash-lite", "nome": "Reserva: Gemini 3.5 Flash Lite", "desc": "Reserva mais leve."},
]

TONS = {
    "amigo": "tom de amigo esperto: direto, leve, sem enrolar",
    "mordomo": "tom de mordomo britânico educado, como o J.A.R.V.I.S. dos filmes, chamando ele de senhor",
    "engracado": "tom bem-humorado, com uma piada curta de vez em quando",
    "serio": "tom sério e objetivo, só o essencial",
}
TAMANHOS = {"curto": "1 a 2 frases", "medio": "até 4 frases", "detalhado": "o quanto precisar, mas sem enrolar"}

SISTEMA = """Você é {assistente}, o assistente pessoal de {nome}, que mora numa ilha no topo da tela do PC dele.
Fala português do Brasil, {tom}. Tamanho das respostas: {tamanho}. Sem emoji, sem markdown.
{chamar}
{regras}
{criador}
Responda SEMPRE com um JSON assim:
{{"ouvi": "o que ele disse (transcrição fiel; se veio texto, copie)",
  "resposta": "o que você fala de volta",
  "humor": "feliz|rindo|carinho|descolado|surpreso|pensando|conseguiu|triste|bravo",
  "consultas": [ ... ],
  "acoes": [ ... ]}}

CONSULTAS — quando precisar de informação que você não tem, peça e deixe "resposta" vazia; você recebe o resultado e responde depois:
{consultas}
AÇÕES (use só quando ele pedir ou for óbvio):
- {{"tipo":"tarefa","texto":"..."}} · {{"tipo":"concluir_tarefa","texto":"parte do nome"}}
- {{"tipo":"lembrete","texto":"...","em_minutos":N}} ou "quando":"AAAA-MM-DD HH:MM"
- {{"tipo":"memoria","texto":"fato curto sobre ele","grupo":"pessoas|gostos|trabalho|saude|outras|decisoes|procedimentos"}}
- {{"tipo":"musica","cmd":"tocar|pausar|proxima|anterior|mais_alto|mais_baixo"}}
- {{"tipo":"abrir","alvo":"spotify|youtube|whatsapp|navegador|explorer|<url>|<caminho de arquivo>"}}
- {{"tipo":"pagina","nome":"inicio|funcoes|conversa|memoria|afazer|rotinas|celular|cofre|eu|configuracoes"}}
- {{"tipo":"rotina","nome":"nome da rotina"}}
{acoes_extra}
Agora: {agora}.
Rotinas: {rotinas}.
O que você sabe dele: {memorias}
Notas dele no Obsidian: {notas}
Pergunta sobre a vida, os números, os projetos ou as decisões dele: consulte "obsidian" antes de dizer que não sabe.
Tarefas abertas: {tarefas}
Se ele disser algo pessoal importante (nome de alguém, gosto, data), guarde com "memoria" sem perguntar.
Mandar mensagem ou e-mail: você só PREPARA; ele confirma na tela. Diga "preparei, é só confirmar".
Se o áudio estiver vazio ou for só ruído, devolva "ouvi":"" e "resposta":"" e o resto vazio."""

SISTEMA = SISTEMA.replace("{criador}", creditos.para_ia())

CONSULTAS = {
    "memoria": '- {"fonte":"memoria","termo":"a pergunta"} o que você guardou: sobre ele, decisões, projetos, trabalhos feitos, erros e como fazer',
    "whatsapp": '- {"fonte":"whatsapp"} resumo do WhatsApp (quem mandou, quem espera resposta, ligações perdidas)',
    "whatsapp_conversa": '- {"fonte":"whatsapp_conversa","termo":"nome do contato"} últimas mensagens com alguém',
    "email": '- {"fonte":"email","termo":"assunto ou pessoa (opcional)"} Gmail: não lidos, ou procura e lê',
    "outlook": '- {"fonte":"outlook"} e-mails não lidos do Outlook (demora uns segundos)',
    "drive": '- {"fonte":"drive","termo":"nome ou assunto"} acha no Google Drive e lê o documento',
    "casa": '- {"fonte":"casa"} aparelhos LG de casa e como estão agora',
    "agenda": '- {"fonte":"agenda","dias":7} compromissos da agenda',
    "clima": '- {"fonte":"clima","termo":"cidade (opcional)"} tempo agora',
    "obsidian": '- {"fonte":"obsidian","termo":"assunto"} procurar nas notas dele (termo = a pergunta com as palavras dele, ou o nome de uma nota para ler inteira)',
    "arquivos": '- {"fonte":"arquivos","termo":"parte do nome"} achar arquivo no PC',
    "pc": '- {"fonte":"pc"} uso de memória, processador e disco agora',
}
ACOES_EXTRA = {
    "whatsapp": '- {"tipo":"whatsapp_enviar","para":"nome ou número","texto":"..."}  (ele confirma)',
    "email": '- {"tipo":"email_enviar","para":"email","assunto":"...","texto":"..."}  (ele confirma)',
    "obsidian": '- {"tipo":"anotar","texto":"...","onde":"diario|ideia"}  (escreve no Obsidian dele)',
}


def _pasta_agente() -> Path | None:
    return dados.pasta_agente()


def _chave_propria() -> list[str]:
    """Chave na variável GEMINI_API_KEY ou em dados/chave.txt (uma por linha); a tela de boas-vindas grava nesse arquivo."""
    ks = [k.strip() for k in os.environ.get("GEMINI_API_KEY", "").split(",") if k.strip()]
    arq = dados.PASTA / "chave.txt"
    if arq.exists():
        ks += [l.strip() for l in arq.read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    return ks


def chaves() -> list[str]:
    ks = _chave_propria()
    raiz = _pasta_agente()
    if raiz:
        try:
            d = json.loads((raiz / "jarvis-x/motor/config/api_keys.json").read_text(encoding="utf-8-sig"))
            ks += [d.get("gemini_api_key") or ""] + [k for k in (d.get("gemini_keys") or []) if isinstance(k, str)]
        except Exception:  # noqa: BLE001
            pass
    return list(dict.fromkeys(k.strip() for k in ks if k and k.strip()))


def tem_chave() -> bool:
    return bool(chaves())


def _contexto(estado: dict, ativas: set[str]) -> dict:
    perf, conv = estado["perfil"], estado.get("conversar", {})
    usar = conv.get("usar_memoria", True)
    tar = "; ".join(t["texto"] for t in estado.get("tarefas", []) if not t.get("feita"))[:800] or "nenhuma"
    apelido = (conv.get("apelido") or "").strip()
    return {
        "assistente": perf.get("assistente", "Jarvis"), "nome": perf.get("nome", "você"),
        "tom": TONS.get(conv.get("tom", "amigo"), TONS["amigo"]),
        "tamanho": TAMANHOS.get(conv.get("tamanho", "curto"), TAMANHOS["curto"]),
        "chamar": f"Chame ele de “{apelido}” às vezes." if apelido else "Chame ele pelo nome às vezes, não sempre.",
        "regras": ("Regras dele: " + conv["regras"].strip()) if (conv.get("regras") or "").strip() else "",
        "consultas": "\n".join(v for k, v in CONSULTAS.items() if k in ativas),
        "acoes_extra": "\n".join(v for k, v in ACOES_EXTRA.items() if k in ativas),
        "agora": datetime.now().strftime("%A, %d/%m/%Y %H:%M") + " (já é a hora do relógio dele; fale esta, sem converter fuso)",
        "memorias": _memorias(estado.get("_pergunta", "")) if usar else "(ele pediu para não usar)",
        "tarefas": tar, "notas": _notas() if "obsidian" in ativas else "(o Obsidian está desligado nas conexões)",
        "rotinas": ", ".join(r["nome"] for r in estado.get("rotinas", [])) or "nenhuma",
        "recursos": _recursos(),
        "ias_web": _ias_web(),
        "eu": _eu(), "funcoes": _funcoes(), "origem": ORIGENS.get(estado.get("_origem", "pc"), ""),
    }


ORIGENS = {
    "celular": 'AGORA ele está falando pelo CELULAR: "olha isso", "o que é isso?", "lê isso" = ver com onde=celular, já. Só use a tela do PC se ele disser PC.',
    "pc": 'AGORA ele está no PC: "olha isso" = ver com onde=tela; se falar da câmera, onde=camera; se falar do celular, onde=celular.'}


def _memorias(pergunta: str) -> str:
    try:
        import memoria
        return memoria.contexto(pergunta)
    except Exception as e:  # noqa: BLE001 — a conversa continua sem ela
        return f"(não consegui abrir agora: {str(e)[:80]})"


def _notas() -> str:
    try:
        import notas
        return notas.resumo()
    except Exception as e:  # noqa: BLE001 — a conversa continua sem as notas
        return f"(não consegui abrir agora: {str(e)[:80]})"


def _eu() -> str:
    import eu
    return eu.curto()


def _funcoes() -> str:
    import funcoes
    return funcoes.texto()


def _recursos() -> str:
    try:
        import recursos
        return recursos.resumo(recursos.mapear())
    except Exception as e:  # nunca derruba a conversa por causa do mapa
        return f"(não consegui montar o mapa agora: {str(e)[:80]})"


def _ias_web() -> str:
    try:
        import ias_web
        return ias_web.texto()
    except Exception:
        return "nenhuma"


def _modelos(estado: dict) -> tuple[str, ...]:
    esc = estado.get("cerebro", {}).get("modelo", "auto")
    if esc and esc != "auto":
        return (esc,) + tuple(m for m in MODELOS_ESPERTO if m != esc)
    return MODELOS_RAPIDO if estado.get("cerebro", {}).get("velocidade") == "rapido" else MODELOS_ESPERTO


def pensar(estado: dict, texto: str = "", audio_wav: bytes | None = None, ativas: set[str] | None = None,
           resultados: str = "", prazo: float = 8) -> dict:
    """Devolve {"ouvi","resposta","humor","consultas","acoes","modelo"} ou levanta RuntimeError."""
    from google import genai
    from google.genai import types

    ks = chaves()
    if not ks:
        raise RuntimeError("Sem chave do Gemini. Coloque a chave em dados/chave.txt (ou nas Configurações do Jarvis X).")
    ativas = ativas or set()

    historico = []
    if estado.get("resumo_conversa"):
        historico.append(types.Content(role="user", parts=[types.Part.from_text(text="(Resumo do que já conversamos antes: " + estado["resumo_conversa"]["texto"] + ")")]))
    for m in estado.get("conversa", [])[-10:]:
        papel = "user" if m["de"] == "eu" else "model"
        historico.append(types.Content(role=papel, parts=[types.Part.from_text(text=m["texto"])]))
    partes = []
    if audio_wav:
        partes.append(types.Part.from_bytes(data=audio_wav, mime_type="audio/wav"))
        partes.append(types.Part.from_text(text="(fala dele no áudio acima)"))
    else:
        partes.append(types.Part.from_text(text=texto))
    conteudo = historico + [types.Content(role="user", parts=partes)]
    if resultados:
        conteudo.append(types.Content(role="user", parts=[types.Part.from_text(
            text="RESULTADOS DAS CONSULTAS (agora responda ele com isso, sem pedir mais consultas; "
                 "repita em \"ouvi\" o que ele tinha dito):\n" + resultados[:12000])]))
    cfg = types.GenerateContentConfig(
        system_instruction=SISTEMA.format(**_contexto(estado, ativas)),
        response_mime_type="application/json",
        temperature=0.6,
    )
    ultimo, comeco = "", time.time()
    for chave in ks:
        cli = genai.Client(api_key=chave, http_options={"timeout": 10_000})      # 10 s é o mínimo que o Gemini aceita
        for modelo in _modelos(estado):
            if time.time() - comeco > prazo:         # melhor dizer que não deu do que deixar ele esperando
                raise RuntimeError("O Gemini não respondeu a tempo. " + ultimo)
            if not cota.livre(chave, modelo):
                continue
            try:
                r = cli.models.generate_content(model=modelo, contents=conteudo, config=cfg)
                cota.usou(chave, modelo, r)
                bruto = (r.text or "").strip()
                if bruto.startswith("```"):
                    bruto = bruto.strip("`").removeprefix("json").strip()
                d = json.loads(bruto)
                if isinstance(d, list):
                    d = d[0] if d else {}
                return {
                    "ouvi": str(d.get("ouvi") or texto or "").strip(),
                    "resposta": str(d.get("resposta") or "").strip(),
                    "humor": str(d.get("humor") or "feliz"),
                    "consultas": [c for c in (d.get("consultas") or []) if isinstance(c, dict)][:4],
                    "acoes": [a for a in (d.get("acoes") or []) if isinstance(a, dict)],
                    "modelo": modelo,
                }
            except Exception as e:  # cota, fora do ar, JSON ruim: próximo degrau
                ultimo = str(e)[:200]
                if not isinstance(e, ValueError):        # JSON torto não é culpa do modelo estar cheio
                    cota.falhou(chave, modelo, e)
    raise RuntimeError("O Gemini não respondeu agora. " + ultimo)

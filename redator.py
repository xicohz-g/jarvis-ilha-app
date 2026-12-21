"""Redator: transforma a ideia do dono num prompt profissional para o Claude Code.

    r = redator.escrever("quero um site pra academia do Marcos, escuro, com whatsapp", pasta_base="C:/Projetos")
    r -> {"titulo", "pasta", "perguntas" (0 a 2), "suposicoes", "prompt", "habilidades", "por"}

Pergunta só o que muda o resultado. Quando já há respostas, não pergunta de novo.
Usa uma IA (Gemini, pela chave que já existe); sem IA, monta o prompt por um modelo fixo.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import ecossistema
import habilidades

MAX_PERGUNTAS = 2

INSTRUCOES = """Você é o redator do Jarvis, um gerente de IA. O dono falou uma ideia do jeito que saiu; você a transforma
num prompt profissional que será enviado ao Claude Code (uma IA que programa e mexe em arquivos no PC do dono).
Responda SÓ com um JSON:
{"titulo": "nome curto do trabalho (até 50 letras)",
 "pasta": "caminho absoluto da pasta do trabalho (use a pasta base + um nome-curto, ou a pasta que ele citou)",
 "perguntas": ["no máximo 2, SÓ se a resposta mudar muito o resultado e não der para supor"],
 "suposicoes": ["o que você supôs no lugar de perguntar"],
 "prompt": "o prompt completo"}
Regras das perguntas: não pergunte gosto, cor, detalhe ou coisa que dá para decidir bem sozinho; prefira supor e
anotar em "suposicoes". Se já vierem RESPOSTAS, "perguntas" deve ser [].
O prompt tem estas partes, em português, direto: Objetivo · Contexto · Pasta · Base (habilidades abaixo) ·
O que fazer (passos) · Regras · Dados que faltam (marcados [PREENCHER]) · Entrega.
Regras que sempre entram: não publicar, mandar mensagem, comprar nem apagar sem o sim do dono (o pedido de permissão
chega até ele sozinho); trabalhar só dentro da pasta; testar/buildar no fim."""

RODAPE = """
---
Como responder no fim (o Jarvis lê isso):
- Termine com 3 linhas: o que foi feito, onde está, o que falta.
- Se publicou algo ou gerou um link, escreva uma linha "ENTREGA: <link>" para cada um.
- Se precisar de uma decisão do dono para continuar, pare e termine com uma linha "PERGUNTA: <a pergunta>".
- Use a lista de tarefas (TodoWrite) do começo ao fim: o dono acompanha a porcentagem por ela."""


def _slug(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    palavras = [p for p in re.findall(r"[a-z0-9]+", t) if p not in {"quero", "um", "uma", "o", "a", "de", "do", "da",
                                                                      "pra", "para", "que", "e", "faz", "faca", "me"}]
    return "-".join(palavras[:4]) or "trabalho"


def _pasta_citada(ideia: str) -> str:
    m = re.search(r"([A-Za-z]:[\\/][^\n\"']+)", ideia or "")
    return m.group(1).strip().rstrip(".,;") if m else ""


def _bloco_habilidades(hs: list[dict]) -> str:
    return "\n".join(f"[{h['nome']}]\n{h['texto']}" for h in hs) or "(nenhuma específica)"


def finalizar(prompt: str, pasta: str) -> str:
    """Garante a pasta e o jeito de responder, venha o prompt de onde vier."""
    p = (prompt or "").strip()
    if pasta and pasta.lower() not in p.lower():
        p += f"\n\nPasta do trabalho: {pasta} (crie se não existir; trabalhe só dentro dela)."
    if "PERGUNTA:" not in p:
        p += "\n" + RODAPE
    return p


def reserva(ideia: str, pasta: str, hs: list[dict], respostas: list[dict] | None = None) -> dict:
    """Prompt sem IA: um modelo fixo, que já é melhor do que mandar a frase solta."""
    resp = "\n".join(f"- {r.get('pergunta', '')} → {r.get('resposta', '')}" for r in (respostas or []))
    prompt = f"""Objetivo: {ideia.strip()}

Contexto: pedido do dono pelo Jarvis (gerente de IA do PC dele). {('Respostas que ele já deu:' + chr(10) + resp) if resp else ''}
{ecossistema.REGRA}

Pasta: {pasta} (crie se não existir; trabalhe só dentro dela).

Base (habilidades):
{_bloco_habilidades(hs)}

O que fazer:
1. Entenda o pedido e monte a lista de tarefas (TodoWrite).
2. Reaproveite o que já existir de parecido antes de escrever do zero.
3. Faça o trabalho, testando no caminho.
4. No fim, rode o build/testes e confira o resultado.

Regras:
- Não publique, não mande mensagem, não compre e não apague nada sem o sim do dono (o pedido de permissão chega até ele).
- Trabalhe só dentro da pasta acima.
- Dados que faltam: marque como [PREENCHER] em vez de inventar.

Entrega: o trabalho pronto na pasta, funcionando."""
    return {"titulo": ideia.strip()[:50], "pasta": pasta, "perguntas": [], "suposicoes": [],
            "prompt": finalizar(prompt, pasta), "por": "modelo fixo"}


def _gemini(sistema: str, pedido: str) -> str:
    """Chamada simples ao Gemini com resposta em JSON (mesma chave do cérebro)."""
    import cerebro
    from google import genai
    from google.genai import types
    ultimo = "sem chave do Gemini"
    for chave in cerebro.chaves():
        cli = genai.Client(api_key=chave, http_options={"timeout": 40_000})
        for modelo in cerebro.MODELOS_ESPERTO:
            try:
                r = cli.models.generate_content(model=modelo, contents=pedido, config=types.GenerateContentConfig(
                    system_instruction=sistema, response_mime_type="application/json", temperature=0.4))
                if r.text:
                    return r.text
            except Exception as e:  # noqa: BLE001 — próximo modelo/chave
                ultimo = str(e)[:200]
    raise RuntimeError(ultimo)


def _ler_json(bruto: str) -> dict:
    b = (bruto or "").strip()
    if b.startswith("```"):
        b = b.strip("`").removeprefix("json").strip()
    d = json.loads(b)
    if isinstance(d, list):
        d = d[0] if d else {}
    if not isinstance(d, dict) or not str(d.get("prompt") or "").strip():
        raise ValueError("JSON sem prompt")
    return d


def escrever(ideia: str, respostas: list[dict] | None = None, pasta: str = "", pasta_base: str = "",
             contexto: str = "", llm=None) -> dict:
    ideia = (ideia or "").strip()
    hs = habilidades.escolher(ideia + " " + " ".join(r.get("resposta", "") for r in (respostas or [])))
    pasta = pasta or _pasta_citada(ideia) or (str(Path(pasta_base) / _slug(ideia)) if pasta_base else "")
    llm = _gemini if llm is None else llm
    pedido = (f"IDEIA DO DONO:\n{ideia}\n\nPASTA BASE PARA TRABALHOS NOVOS: {pasta_base or '(não definida)'}\n"
              f"PASTA JÁ ESCOLHIDA: {pasta or '(nenhuma)'}\n\nHABILIDADES:\n{_bloco_habilidades(hs)}\n\n"
              f"O QUE O JARVIS TEM:\n{contexto or ecossistema.REGRA}\n")
    if respostas:
        pedido += "\nRESPOSTAS DO DONO (não pergunte mais nada):\n" + "\n".join(
            f"- {r.get('pergunta', '')} → {r.get('resposta', '')}" for r in respostas)
    try:
        d = _ler_json(llm(INSTRUCOES, pedido))
    except Exception:
        r = reserva(ideia, pasta, hs, respostas)
        r["habilidades"] = [h["nome"] for h in hs]
        return r
    pasta_final = pasta or str(d.get("pasta") or "").strip()
    perguntas = [] if respostas else [str(q).strip() for q in (d.get("perguntas") or []) if str(q).strip()]
    return {"titulo": str(d.get("titulo") or ideia)[:50].strip(), "pasta": pasta_final,
            "perguntas": perguntas[:MAX_PERGUNTAS],
            "suposicoes": [str(s) for s in (d.get("suposicoes") or [])][:8],
            "prompt": finalizar(str(d["prompt"]), pasta_final), "habilidades": [h["nome"] for h in hs], "por": "ia"}

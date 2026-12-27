# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Gerente dos trabalhos: recebe a ideia, põe na fila, acompanha e entrega. Quem faz é o Jarvis (executores.py); o Claude Code,
que mora aqui, só quando a pessoa pede por ele.

    gerente.receber("quero um site pra academia, escuro, com whatsapp", origem="celular")
    gerente.responder(tid, "é para a academia do bairro")      # pergunta do Jarvis ou do Claude
    gerente.decidir(aprovacao_id, sim=True)                    # começar, publicar, apagar…
    gerente.ligar()                                            # trabalhador + batimento (no núcleo)

Eventos (gerente.ouvintes): tarefa, aprovacao, aprovacao_resolvida, pergunta, entrega, aviso, lembrar, batimento.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
import zipfile
from pathlib import Path

import claude_sessao
import ecossistema
import copia
import fila
import fora
import memoria
import onde
import orcamento
import politica
import redator
import registro

BASE = Path(__file__).resolve().parent.parent
PASTA = onde.DADOS
PORTA = 8795
PADRAO = {"confirmar_inicio": False, "max_paralelo": 3, "batimento_min": 20, "pasta_projetos": "",
          "expira_aprovacao_h": 6, "lembrar_min": 30, "claude": "", "modelo": "",
          "autonomia": "equilibrado", "limite_min": 180, "limite_usd": 0.0, "consertar": True}
BATIMENTO_MD = """# Batimento do Jarvis

A cada 15 a 30 minutos o Jarvis acorda e olha:
- a fila: começa o que está esperando e retoma sessão do Claude que parou;
- aprovações e perguntas paradas há mais de 30 minutos: lembra você (uma vez a cada 30 min);
- aprovações sem resposta em 6 horas: viram "não";
- tarefas que pararam por limite de uso do Claude: tenta de novo;
- o orçamento do mês: avisa uma vez por dia quando passa de 80%.

Linhas que começam com "- lembrar:" viram um aviso uma vez por dia. Exemplo (tire o # para valer):
# - lembrar: conferir se os sites dos clientes estão no ar
"""
_CRIA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_IGNORAR_ZIP = {"node_modules", ".git", ".next", "__pycache__", ".venv", "venv", ".cache", ".turbo", ".vercel"}
LIMITE_ZIP = 300 * 1024 * 1024

ouvintes: list = []          # fn(tipo, dict)
AO_PARAR: list = []          # o que mais tem que parar junto (o celular se inscreve aqui)
REDATOR_LLM = None           # testes trocam por uma IA falsa
_procs: dict[str, subprocess.Popen] = {}
_tokens: dict[str, str] = {}
_esperas: dict[str, threading.Event] = {}
_trava = threading.RLock()
_parar = threading.Event()
_acorda = threading.Event()
_avisos_dia: dict[str, str] = {}


def emitir(tipo: str, d: dict) -> None:
    for fn in list(ouvintes):
        try:
            fn(tipo, d)
        except Exception:
            pass


# ---------------- configuração ----------------
def _arq_cfg() -> Path:
    return PASTA / "nucleo.json"


def config() -> dict:
    try:
        d = json.loads(_arq_cfg().read_text(encoding="utf-8"))
    except Exception:
        d = {}
    return {**PADRAO, **{k: v for k, v in d.items() if k in PADRAO}}


def salvar_config(**novos) -> dict:
    c = config()
    for k, v in novos.items():
        if k not in PADRAO:
            continue
        if isinstance(PADRAO[k], bool):
            c[k] = v if isinstance(v, bool) else str(v).lower() in ("1", "true", "sim", "on")
        else:
            c[k] = type(PADRAO[k])(v) if PADRAO[k] != "" else str(v)
    if c["autonomia"] not in politica.NIVEIS:
        c["autonomia"] = config()["autonomia"]
    c["limite_min"], c["limite_usd"] = min(1440, max(0, int(c["limite_min"]))), max(0.0, float(c["limite_usd"]))
    c["max_paralelo"] = min(5, max(1, int(c["max_paralelo"])))
    c["batimento_min"] = min(30, max(15, int(c["batimento_min"])))
    PASTA.mkdir(parents=True, exist_ok=True)
    _arq_cfg().write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    return c


def pasta_projetos() -> Path:
    p = config()["pasta_projetos"]
    return Path(p) if p else Path.home() / "Desktop" / "Projetos do Jarvis"


# ---------------- tarefas ----------------
_RESUMO = ("id", "titulo", "ideia", "estado", "origem", "progresso", "passo", "todos", "perguntas", "pergunta_claude",
           "entrega", "erro", "custo", "criada", "atualizada", "pasta", "sessao", "prompt", "suposicoes",
           "habilidades", "por", "resultado", "quem", "anexos", "projeto", "depende")


def resumo(t: dict | None) -> dict:
    return {k: t.get(k) for k in _RESUMO} if t else {}


def acordar() -> None:
    """O trabalhador olha a fila agora, sem esperar a próxima volta."""
    _acorda.set()


def _mudar(tid: str, **campos) -> dict | None:
    t = fila.mudar(tid, **campos)
    emitir("tarefa", resumo(t))
    if campos.get("estado") == "na_fila":
        acordar()
    return t


def na_hora(ideia: str, quem: str = "auto", anexos=None, origem: str = "pc") -> str | None:
    """Abrir a Steam não é trabalho: comando simples é feito aqui mesmo e devolve a frase. None = precisa virar trabalho."""
    if anexos or quem not in ("auto", "pc", "jarvis", "claude_code"):
        return None
    import rapido
    t0 = time.time()
    feito = rapido.tentar(ideia)
    if feito:
        registro.anotar("na_hora", feito, origem=origem, pedido=ideia[:160], ms=round((time.time() - t0) * 1000))
    return feito


def receber(ideia: str, origem: str = "pc", pasta: str = "", esperar: bool = False, quem: str = "auto",
            anexos: list[str] | None = None, projeto: str = "", limite_min: float = 0, limite_usd: float = 0) -> dict:
    """Portão: toda ideia (PC, celular, app) entra aqui e vira uma tarefa na fila.

    quem: auto (o Jarvis escolhe e faz) · jarvis (a oficina) · pc · celular · claude_code (só se a pessoa pediu) · uma IA com ficha."""
    ideia = (ideia or "").strip()
    if not ideia:
        raise ValueError("faltou a ideia")
    quem = (quem or "auto").strip()
    if quem not in ("jarvis", "claude_code", "pc", "celular", "auto"):
        import ias_web
        f = ias_web.achar(quem)
        if not f:
            raise ValueError(f"não conheço a IA {quem}; me diga o site dela para eu aprender")
        quem = f["id"]
    ja = executores.continua(ideia, quem, origem) if not (anexos or projeto or pasta) else None
    if ja:
        return {**resumo(ja), "juntou": True}
    irmaos = fila.do_projeto(projeto) if projeto else []
    if irmaos and not pasta:                 # mais um trabalho de um projeto que já existe: mesma pasta
        pasta = irmaos[0]["pasta"]
    t = fila.criar(ideia, origem, pasta, quem, anexos)
    if projeto or limite_min or limite_usd:
        fila.mudar(t["id"], projeto=projeto[:48], limite_min=max(0.0, float(limite_min or 0)), limite_usd=max(0.0, float(limite_usd or 0)))
    registro.anotar("tarefa_nova", ideia, tarefa=t["id"], origem=origem)
    emitir("tarefa", resumo(t))
    th = threading.Thread(target=preparar, args=(t["id"],), daemon=True)
    th.start()
    if esperar:
        th.join()
    return resumo(fila.pegar(t["id"]))


def comecar_projeto(nome: str, ids: list[str], objetivo: str) -> None:
    """Os passos de um projeto entram na fila juntos. No nível "perguntar", um sim só vale para o plano inteiro."""
    memoria.guardar(f"Projeto {nome}: {objetivo[:400]}", "projetos", projeto=nome, origem="sozinho") if not memoria.tem_segredo(objetivo) else None
    ts = [fila.pegar(i) for i in ids]
    if config()["autonomia"] in ("olhar", "perguntar") or config()["confirmar_inicio"]:
        for t in ts:
            _mudar(t["id"], estado="aguardando_sim", passo="Esperando o seu sim para o plano")
        _pedir(ids[0], "plano", f"Começar o projeto {nome} ({len(ids)} passos)?", "\n".join(f"{i}. {t['titulo']}" for i, t in enumerate(ts, 1)))
        return
    for t in ts:
        threading.Thread(target=preparar, args=(t["id"],), daemon=True).start()


def preparar(tid: str) -> None:
    try:
        _preparar(tid)
    except Exception as e:  # noqa: BLE001 — a tarefa não pode sumir calada
        registro.anotar("erro", f"preparar: {e}", tarefa=tid)
        _mudar(tid, estado="falhou", erro=f"Não consegui preparar o pedido: {str(e)[:200]}", passo="Parou")


def _titulo_do_plano(t: dict) -> str:
    return t["titulo"] if t["projeto"] else ""


def _pasta_nova(t: dict) -> str:
    """A pasta que ele citou, ou uma nova só deste trabalho (nunca por cima de outro)."""
    citada = redator._pasta_citada(t["ideia"])
    while citada and not Path(citada).is_dir() and " " in citada:       # "C:\\Sites\\loja e muda a cor": tiro palavras do fim até achar
        citada = citada.rsplit(" ", 1)[0].rstrip(".,;")
    if citada and (Path(citada).is_dir() or Path(citada).parent.is_dir()):
        return citada
    base = pasta_projetos() / redator._slug(t["ideia"])
    p, i = base, 2
    while p.exists() and any(p.iterdir()):
        p, i = base.with_name(f"{base.name}-{i}"), i + 1
    return str(p)


def _preparar(tid: str) -> None:
    t = fila.pegar(tid)
    if not t:
        return
    if t["quem"] == "auto":
        _mudar(tid, passo="Escolhendo quem faz")
        quem = executores.escolher(t["ideia"])
        if isinstance(quem, list):          # era coisa de um segundo, dita de outro jeito
            import rapido
            try:
                feito = rapido.executar(quem)
                _mudar(tid, quem="pc", titulo=executores.titulo(t["ideia"]), estado="pronta", progresso=100, passo="Pronto",
                       resultado=feito, entrega={"resumo": feito, "links": []})
                registro.anotar("na_hora", feito, tarefa=tid)
                emitir("entrega", {"tarefa": tid, "titulo": executores.titulo(t["ideia"]), "resumo": feito, "links": []})
                return
            except Exception:  # noqa: BLE001 — não deu direto: vai com as mãos
                quem = "pc"
        if fila.pegar(tid)["estado"] in fila.FINAIS:     # cancelou enquanto eu escolhia
            return
        t = _mudar(tid, quem=quem)
    if t["quem"] != "claude_code":
        if t["quem"] == "jarvis" and not t["pasta"]:
            fila.mudar(tid, pasta=_pasta_nova(t))
        _mudar(tid, titulo=_titulo_do_plano(t) or executores.titulo(t["ideia"]), estado="na_fila", passo="Na fila")
        return
    if not _claude_exe():       # sem ele o trabalho não sai: aviso já, antes de fazer perguntas
        return _sem_claude(tid)
    _mudar(tid, passo="Escrevendo o prompt")
    try:
        ctx = ecossistema.texto()
    except Exception:
        ctx = ecossistema.REGRA
    sei = memoria.para_trabalho(t["ideia"])
    if sei:
        ctx += "\nO QUE JÁ APRENDI E SERVE AQUI (use o que ajudar, ignore o resto):\n" + sei
    r = redator.escrever(t["ideia"], respostas=t["respostas"] or None, pasta=t["pasta"] or "",
                         pasta_base=str(pasta_projetos()), contexto=ctx, llm=REDATOR_LLM)
    campos = {"titulo": _titulo_do_plano(t) or r["titulo"] or t["ideia"][:50], "pasta": r["pasta"] or str(pasta_projetos() / tid),
              "prompt": r["prompt"], "habilidades": r.get("habilidades", []), "suposicoes": r.get("suposicoes", []),
              "por": r.get("por", "")}
    registro.anotar("prompt_escrito", campos["titulo"], tarefa=tid, por=campos["por"])
    if r["perguntas"]:
        _mudar(tid, estado="perguntando", perguntas=r["perguntas"], passo="Esperando a sua resposta", **campos)
        registro.anotar("pergunta", " / ".join(r["perguntas"]), tarefa=tid)
        emitir("pergunta", {"tarefa": tid, "titulo": campos["titulo"], "perguntas": r["perguntas"], "de": "jarvis"})
        return
    _mudar(tid, perguntas=[], **campos)
    _pronto_para_mandar(tid)


def _pronto_para_mandar(tid: str) -> None:
    t = fila.pegar(tid)
    if orcamento.conta("claude_code"):
        v = orcamento.verificar(0.0)
        if not v["ok"]:
            _mudar(tid, estado="aguardando_sim", passo="Orçamento do mês estourado")
            _pedir(tid, "orcamento", v["texto"], t["titulo"])
            return
    if not t["projeto"] and (config()["confirmar_inicio"] or config()["autonomia"] == "perguntar"):
        _mudar(tid, estado="aguardando_sim", passo="Esperando o seu sim para começar")
        _pedir(tid, "comecar", f"Mandar para o Claude Code: {t['titulo']}?", t["prompt"])
        return
    _mudar(tid, estado="na_fila", passo="Na fila")


def esperar_sim(tid: str, tipo: str, titulo: str, detalhe: str = "", segundos: float = 1800) -> tuple[bool, str]:
    """Pede o sim e espera aqui (mãos no PC). Sem resposta a tempo = não."""
    a = _pedir(tid, tipo, titulo, detalhe)
    antes = (fila.pegar(tid) or {}).get("passo", "")
    _mudar(tid, passo="Esperando você: " + titulo[:90])
    ev = _esperas.get(a["id"])
    if ev:
        ev.wait(timeout=segundos)
    a = fila.aprovacao(a["id"])
    if a["estado"] == "pendente":
        fila.expirar(a["id"])
        _esperas.pop(a["id"], None)
        emitir("aprovacao_resolvida", fila.aprovacao(a["id"]))
    t = fila.pegar(tid)
    if t and t["estado"] == "rodando":
        _mudar(tid, passo=antes or "Trabalhando")
    return a["estado"] == "sim", a.get("resposta") or ""


def esperar_resposta(tid: str, pergunta: str, segundos: float = 1800) -> str:
    """Pergunta algo ao dono no meio do trabalho e espera a resposta ('' se não vier)."""
    t = _mudar(tid, estado="esperando_resposta", pergunta_claude=pergunta, passo="Esperando você")
    ev = _esperas["r:" + tid] = threading.Event()
    registro.anotar("pergunta", pergunta, tarefa=tid, de="jarvis")
    emitir("pergunta", {"tarefa": tid, "titulo": t["titulo"], "perguntas": [pergunta], "de": "jarvis"})
    ev.wait(timeout=segundos)
    _esperas.pop("r:" + tid, None)
    t = fila.pegar(tid)
    if not t or t["estado"] in fila.FINAIS:
        return ""
    r = t["proximo"] or ""
    _mudar(tid, estado="rodando", pergunta_claude="", proximo=None, passo="Continuando")
    return r


def _pedir(tid: str, tipo: str, titulo: str, detalhe: str = "") -> dict:
    a = fila.pedir_aprovacao(tid, tipo, titulo, detalhe)
    _esperas[a["id"]] = threading.Event()
    registro.anotar("aprovacao_pedida", titulo, tarefa=tid, qual=tipo, aprovacao=a["id"])
    t = fila.pegar(tid)
    emitir("aprovacao", {**a, "titulo_tarefa": t["titulo"] if t else ""})
    return a


def responder(tid: str, texto: str) -> dict:
    t = fila.pegar(tid)
    texto = (texto or "").strip()
    if not t or not texto:
        return {"ok": False, "erro": "não achei a tarefa" if not t else "faltou a resposta"}
    if t["estado"] == "perguntando":
        resp = (t["respostas"] or []) + [{"pergunta": " / ".join(t["perguntas"] or []), "resposta": texto}]
        _mudar(tid, respostas=resp, perguntas=[], estado="nova", passo="Reescrevendo o prompt com a sua resposta")
        registro.anotar("resposta", texto, tarefa=tid)
        threading.Thread(target=preparar, args=(tid,), daemon=True).start()
        return {"ok": True}
    if t["estado"] == "esperando_resposta" and t["quem"] != "claude_code":
        ev = _esperas.get("r:" + tid)
        if not ev:
            return {"ok": False, "erro": "Esse trabalho já parou de esperar. Toque em tentar de novo."}
        fila.mudar(tid, proximo=texto)
        registro.anotar("resposta", texto, tarefa=tid)
        ev.set()
        return {"ok": True}
    if t["estado"] == "esperando_resposta":
        _mudar(tid, estado="na_fila", pergunta_claude="", passo="Voltando ao trabalho com a sua resposta",
               proximo=f"Resposta do dono à sua pergunta ({t['pergunta_claude']}): {texto}\nContinue o trabalho.")
        registro.anotar("resposta", texto, tarefa=tid)
        return {"ok": True}
    perg = [a for a in fila.aprovacoes_pendentes(tid) if a["tipo"] == "pergunta"]
    if perg:
        return decidir(perg[0]["id"], True, texto)
    return {"ok": False, "erro": "Essa tarefa não está esperando resposta."}


def decidir(aid: str, sim: bool, resposta: str = "") -> dict:
    antes = fila.aprovacao(aid)
    if not antes:
        return {"ok": False, "erro": "não achei essa aprovação"}
    if antes["estado"] != "pendente":
        return {"ok": False, "erro": "já foi resolvida", "aprovacao": antes}
    a = fila.responder_aprovacao(aid, sim, resposta)
    registro.anotar("aprovacao_respondida", f"{'SIM' if sim else 'NÃO'} — {a['titulo']}", tarefa=a["tarefa"],
                    aprovacao=aid, resposta=resposta or None)
    emitir("aprovacao_resolvida", a)
    ev = _esperas.pop(aid, None)
    if ev:
        ev.set()
    t = fila.pegar(a["tarefa"])
    if a["tipo"] == "plano" and t:
        for x in fila.do_projeto(t["projeto"]):
            if x["estado"] == "aguardando_sim":
                if sim:
                    _mudar(x["id"], estado="nova", passo="No plano")
                    threading.Thread(target=preparar, args=(x["id"],), daemon=True).start()
                else:
                    _mudar(x["id"], estado="cancelada", passo="Você disse não ao plano")
    if a["tipo"] in ("comecar", "orcamento") and t and t["estado"] == "aguardando_sim":
        if sim:
            _mudar(t["id"], estado="na_fila", passo="Na fila")
        else:
            _mudar(t["id"], estado="cancelada", passo="Você disse não")
    return {"ok": True, "aprovacao": a}


def pedir_permissao(tid: str, token: str, ferramenta: str, entrada: dict) -> dict:
    """Chamado pelo servidor MCP (via núcleo) a cada ferramenta que o Claude quer usar."""
    if not tid or not token or _tokens.get(tid) != token:
        return {"behavior": "deny", "message": "Pedido de permissão sem autorização do Jarvis."}
    t = fila.pegar(tid)
    d = politica.decidir(ferramenta, entrada, (t or {}).get("pasta", ""), config()["autonomia"])
    if d["decisao"] == "liberar":
        return {"behavior": "allow", "updatedInput": entrada}
    if d["decisao"] == "negar":
        registro.anotar("negado", d["titulo"], tarefa=tid, ferramenta=ferramenta)
        return {"behavior": "deny", "message": d["titulo"]}
    tipo = "pergunta" if d["decisao"] == "repassar" else "permissao"
    detalhe = _detalhe(ferramenta, entrada)
    a = _pedir(tid, tipo, d["titulo"], detalhe)
    ev = _esperas.get(a["id"])
    passo_antes = (t or {}).get("passo", "")
    _mudar(tid, passo="Esperando você: " + d["titulo"][:90])
    ev.wait(timeout=config()["expira_aprovacao_h"] * 3600)
    a = fila.aprovacao(a["id"])
    _mudar(tid, passo=passo_antes or "Trabalhando")
    if a["estado"] == "pendente":
        fila.expirar(a["id"])
        return {"behavior": "deny", "message": "O dono não respondeu a tempo. Não faça isso; explique no fim."}
    if tipo == "pergunta":
        r = a["resposta"] or ("sim" if a["estado"] == "sim" else "não")
        return {"behavior": "deny", "message": f"Resposta do dono: {r}. Siga com essa resposta, sem perguntar de novo."}
    if a["estado"] == "sim":
        return {"behavior": "allow", "updatedInput": entrada}
    return {"behavior": "deny", "message": "O dono disse não. Não faça isso nem tente contornar; siga sem essa ação "
                                           "e explique no fim."}


def _detalhe(ferramenta: str, entrada: dict) -> str:
    if ferramenta == "AskUserQuestion":
        linhas = []
        for q in entrada.get("questions") or []:
            ops = ", ".join(o.get("label", "") for o in q.get("options") or [] if isinstance(o, dict))
            linhas.append(q.get("question", "") + (f" (opções: {ops})" if ops else ""))
        return "\n".join(linhas)
    if ferramenta in politica.COMANDO:
        return str(entrada.get("command", ""))
    return json.dumps(entrada, ensure_ascii=False)[:1500]


def cancelar(tid: str) -> dict:
    t = fila.pegar(tid)
    if not t:
        return {"ok": False, "erro": "não achei"}
    if t["estado"] == "cancelada":
        return {"ok": True}
    _mudar(tid, estado="cancelada", passo="Cancelada")
    with _trava:
        proc = _procs.get(tid)
    if proc:
        _matar(proc.pid)
    ev = _esperas.get("r:" + tid)
    if ev:
        ev.set()
    for a in fila.aprovacoes_pendentes(tid):
        fila.expirar(a["id"])
        ev = _esperas.pop(a["id"], None)
        if ev:
            ev.set()
        emitir("aprovacao_resolvida", fila.aprovacao(a["id"]))
    registro.anotar("cancelada", t["titulo"], tarefa=tid)
    for x in fila.do_projeto(t["projeto"]) if t["projeto"] else []:      # o que esperava por este não tem mais o que esperar
        if tid in (x["depende"] or []) and x["estado"] in fila.ABERTOS:
            cancelar(x["id"])
    return {"ok": True}


def parar_tudo() -> dict:
    """Botão de emergência (PC, celular, voz e Ctrl+Alt+P): trabalhos, mãos no PC, celular ao vivo e, na ilha, voz e funções."""
    n = 0
    for t in fila.listar(fila.ABERTOS, limite=200):
        if (fila.pegar(t["id"]) or t)["estado"] in fila.FINAIS:
            continue                 # já caiu junto com o trabalho de que dependia
        cancelar(t["id"])
        n += 1
    registro.anotar("parou_tudo", f"{n} trabalhos")
    for fn in list(AO_PARAR):
        try:
            fn()
        except Exception as e:  # noqa: BLE001 — uma parte que não parou não segura as outras
            registro.anotar("erro", f"parar tudo: {e}")
    emitir("parou_tudo", {"parados": n})
    return {"ok": True, "parados": n}


def retomar(tid: str) -> dict:
    t = fila.pegar(tid)
    if not t or t["estado"] not in ("falhou", "cancelada", "pronta"):
        return {"ok": False, "erro": "só dá para retomar tarefa parada"}
    fila.mudar(tid, comecou=0)               # tentar de novo dá mais um tempo inteiro
    for i in t["depende"] or []:             # e religa antes o que ele espera, se também parou
        if (fila.pegar(i) or {}).get("estado") in ("falhou", "cancelada"):
            retomar(i)
    if t["quem"] != "claude_code":
        _mudar(tid, estado="na_fila", erro="", passo="Na fila de novo", progresso=0)
    elif not t["prompt"]:
        _mudar(tid, estado="nova")
        threading.Thread(target=preparar, args=(tid,), daemon=True).start()
    else:
        _mudar(tid, estado="na_fila", erro="", passo="Na fila de novo")
    registro.anotar("retomada", t["titulo"], tarefa=tid)
    return {"ok": True}


# ---------------- sessão do Claude Code ----------------
def _claude_exe() -> str | None:
    exe = config()["claude"] or shutil.which("claude")
    if exe and exe.lower().endswith(".cmd"):
        # o claude.cmd do npm só chama o claude.exe; indo direto, o texto dos argumentos não passa pelo cmd.exe
        real = Path(exe).parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
        if real.exists():
            return str(real)
    return exe


def _sem_claude(tid: str) -> None:
    t = fila.pegar(tid) or {}
    _mudar(tid, estado="falhou", passo="Parou", titulo=t.get("titulo") or executores.titulo(t.get("ideia", "")),
           erro="O Claude Code, da Anthropic, não está neste PC. Instale por claude.com/claude-code, entre com a sua conta e "
                "clique em Tentar de novo. Ou peça de novo sem falar nele, que eu mesmo faço.")
    registro.anotar("claude_falhou", "claude não instalado", tarefa=tid)


def _python_sem_janela() -> str:
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    return str(w if w.exists() else exe)


def _mcp_config(tid: str, token: str) -> Path:
    arq = PASTA / "sessoes" / f"{tid}.mcp.json"
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps({"mcpServers": {"jarvis": {
        "type": "stdio", "command": _python_sem_janela(), "args": [str(BASE / "jarvis" / "aprovador_mcp.py")],
        "env": {"JARVIS_NUCLEO": f"http://127.0.0.1:{PORTA}", "JARVIS_TAREFA": tid, "JARVIS_TOKEN_TAREFA": token,
                "PYTHONIOENCODING": "utf-8"}}}}, ensure_ascii=False), encoding="utf-8")
    return arq


def _iniciar(t: dict) -> None:
    tid = t["id"]
    exe = _claude_exe()
    if not exe:
        return _sem_claude(tid)
    pasta = Path(t["pasta"] or pasta_projetos() / tid)
    pasta.mkdir(parents=True, exist_ok=True)
    aviso_anexos = executores.copiar_anexos(t, pasta)
    nova = not t["iniciada"]
    sessao = t["sessao"] or str(uuid.uuid4())
    texto = t["proximo"] or (t["prompt"] if nova else
                             "Você foi interrompido (o PC ou o Jarvis reiniciou). Continue de onde parou. Se já tinha "
                             "terminado, faça só a resposta final no formato combinado.")
    if nova:
        texto += aviso_anexos + _de_antes(t)
        if config()["autonomia"] == "olhar":
            texto += "\n\nMODO SÓ OLHAR: não crie, não mude e não rode nada. Leia o que precisar e termine com o plano detalhado do que faria."
    token = uuid.uuid4().hex
    cmd = claude_sessao.comando(exe, sessao, nova, str(_mcp_config(tid, token)), config()["modelo"],
                                _resta_usd(t))
    if exe.endswith(".py"):   # um "claude" escrito em Python (os testes usam um falso)
        cmd = [sys.executable] + cmd
    env = {**os.environ, "MCP_TOOL_TIMEOUT": str(7 * 3600 * 1000), "PYTHONIOENCODING": "utf-8"}
    with _trava:
        _tokens[tid] = token
        try:
            proc = subprocess.Popen(cmd, cwd=str(pasta), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                    creationflags=_CRIA, env=env)
        except Exception as e:  # noqa: BLE001
            _tokens.pop(tid, None)
            _mudar(tid, estado="falhou", erro=f"Não consegui abrir o Claude Code: {e}", passo="Parou")
            return
        _procs[tid] = proc
    _mudar(tid, estado="rodando", sessao=sessao, iniciada=1, proximo=None, comecou=t["comecou"] or time.time(), pid=proc.pid, pasta=str(pasta), erro="",
           passo="Abrindo o Claude Code", progresso=0 if nova else t["progresso"])
    registro.anotar("claude_comecou" if nova else "claude_retomou", t["titulo"], tarefa=tid, sessao=sessao)
    threading.Thread(target=_acompanhar, args=(tid, proc, texto, nova, sessao), daemon=True).start()


def _de_antes(t: dict) -> str:
    """O resultado dos passos de que este depende vai junto no pedido."""
    out = []
    for i in t.get("depende") or []:
        a = fila.pegar(i)
        if a:
            e = a.get("entrega") or {}
            out.append(f"- {a['titulo']}" + (f" (arquivos em {a['pasta']})" if a["pasta"] else "") + f": {(e.get('resumo') or a['resultado'] or '')[:1200]}")
    return ("\n\nJá ficou pronto neste projeto:\n" + fora.marcar("\n".join(out), "resultado dos passos anteriores")) if out else ""


def _limite(t: dict, qual: str) -> float:
    return float(t.get(qual) or config()[qual] or 0)


def _resta_usd(t: dict) -> float:
    lim = _limite(t, "limite_usd")
    if lim <= 0:
        return 0.0
    if (t["custo"] or 0) < lim:
        return lim - (t["custo"] or 0)
    return lim                               # já estourou e ele mandou continuar: vale mais uma vez o limite


def _olhar_limites() -> None:
    """Trabalho que passou do tempo para sozinho. Esperar a pessoa não conta."""
    for t in fila.rodando():
        lim = _limite(t, "limite_min")
        if (t.get("passo") or "").startswith("Esperando você"):
            fila.mudar(t["id"], comecou=(t["comecou"] or time.time()) + 1.5)
            continue
        if lim > 0 and t["comecou"] and time.time() - t["comecou"] > lim * 60:
            erro = f"Passou do limite de {lim:g} minutos deste trabalho e eu parei. Está tudo guardado: toque em Tentar de novo para dar mais tempo."
            _mudar(t["id"], estado="falhou", passo="Parou no limite de tempo", erro=erro)
            with _trava:
                proc = _procs.get(t["id"])
            if proc:
                _matar(proc.pid)
            registro.anotar("limite_tempo", f"{lim:g} min", tarefa=t["id"])
            emitir("aviso", {"tarefa": t["id"], "titulo": t["titulo"], "texto": erro, "tipo": "falhou"})


def _projeto_andou(t: dict) -> None:
    """Acabou um passo: solta os que esperavam por ele e avisa quando o projeto inteiro terminou."""
    if not t.get("projeto"):
        return
    irmaos = fila.do_projeto(t["projeto"])
    for x in irmaos:
        if x["estado"] == "na_fila" and t["id"] in (x["depende"] or []):
            falta = fila.espera_de(x)
            _mudar(x["id"], passo="Na fila" if not falta else "Espera: " + falta[0]["titulo"][:60])
    if all(x["estado"] == "pronta" for x in irmaos):
        registro.anotar("projeto_pronto", t["projeto"])
        emitir("aviso", {"tarefa": t["id"], "titulo": f"Projeto pronto: {t['projeto']}", "texto": f"Os {len(irmaos)} passos terminaram.", "tipo": "projeto"})
    acordar()


def _acompanhar(tid: str, proc: subprocess.Popen, texto: str, nova: bool, sessao: str) -> None:
    a = claude_sessao.novo_andamento()
    a["sessao"] = sessao
    try:
        proc.stdin.write(texto)
        proc.stdin.close()
    except Exception:
        pass
    outras: list[str] = []
    ultimo = 0.0
    for linha in proc.stdout:
        if not claude_sessao.ler_evento(linha, a):
            if linha.strip():
                outras = (outras + [linha.strip()])[-20:]
            continue
        if a["mudou"] and (time.time() - ultimo > 0.7 or a["terminou"]):
            ultimo = time.time()
            t = fila.pegar(tid)
            if t and t["estado"] == "rodando" and not (t.get("passo") or "").startswith("Esperando você"):
                _mudar(tid, progresso=a["progresso"], passo=a["passo"][:160], todos=a["todos"],
                       sessao=a["sessao"] or sessao)
    proc.wait()
    with _trava:
        _procs.pop(tid, None)
        _tokens.pop(tid, None)
    acordar()
    _terminou(tid, a, proc.returncode, "\n".join(outras), nova)


def _da_para_consertar(t: dict, erro: str) -> bool:
    """Uma vez só, e nunca o que depende da pessoa (entrar na conta, limite de uso, limite de gasto)."""
    return (t["tentativas"] or 0) < 1 and not any(x in erro.lower() for x in ("não está logado", "limite", "sessão perdida", "não consegui abrir"))


def _terminou(tid: str, a: dict, rc: int, outras: str, nova: bool) -> None:
    t = fila.pegar(tid)
    if a["custo"]:
        orcamento.gastar(a["custo"], "claude_code", tid)
    if not t or t["estado"] in fila.FINAIS:      # cancelada, ou parou no limite de tempo
        return
    custo = round((t["custo"] or 0) + a["custo"], 6)
    if not a["terminou"] or a["erro"]:
        amigavel = claude_sessao.erro_amigavel(a["erro"] or outras or f"o Claude Code saiu (código {rc})")
        if amigavel == "sessão perdida" and not nova and (t["tentativas"] or 0) < 2:
            _mudar(tid, estado="na_fila", iniciada=0, sessao=str(uuid.uuid4()), proximo=None, custo=custo,
                   tentativas=(t["tentativas"] or 0) + 1, passo="Sessão perdida: começando de novo")
            return
        if config()["consertar"] and _da_para_consertar(t, amigavel):
            _mudar(tid, estado="na_fila", custo=custo, tentativas=(t["tentativas"] or 0) + 1, passo="Deu erro: tentando de outro jeito",
                   proximo=f"O trabalho parou com este erro:\n{amigavel[:600]}\nDescubra a causa, conserte e termine o que foi pedido. Se não der, explique o motivo em uma frase.")
            registro.anotar("consertando", amigavel, tarefa=tid)
            return
        _mudar(tid, estado="falhou", erro=amigavel, passo="Parou com erro", custo=custo,
               tentativas=(t["tentativas"] or 0) + 1)
        registro.anotar("claude_falhou", amigavel, tarefa=tid)
        memoria.trabalho(t, False, amigavel)
        emitir("aviso", {"tarefa": tid, "titulo": t["titulo"], "texto": amigavel, "tipo": "falhou"})
        return
    q = claude_sessao.pergunta(a["resultado"])
    if q:
        _mudar(tid, estado="esperando_resposta", pergunta_claude=q, resultado=a["resultado"][-4000:], custo=custo,
               passo="Esperando a sua resposta")
        registro.anotar("pergunta", q, tarefa=tid, de="claude")
        emitir("pergunta", {"tarefa": tid, "titulo": t["titulo"], "perguntas": [q], "de": "claude"})
        return
    e = entregar(tid, a["resultado"])
    _mudar(tid, estado="pronta", progresso=100, passo="Pronto", resultado=a["resultado"][-6000:], entrega=e,
           custo=custo)
    registro.anotar("pronta", t["titulo"], tarefa=tid, custo=custo, links=e["links"] or None)
    memoria.trabalho(t, True, e["resumo"])
    emitir("entrega", {"tarefa": tid, "titulo": t["titulo"], **e})
    _projeto_andou(t)


# ---------------- entrega ----------------
def _zipar(pasta: Path, destino: Path) -> int:
    destino.parent.mkdir(parents=True, exist_ok=True)
    total, n = 0, 0
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for raiz, dirs, arqs in os.walk(pasta):
            dirs[:] = [d for d in dirs if d not in _IGNORAR_ZIP]
            for a in arqs:
                p = Path(raiz) / a
                try:
                    tam = p.stat().st_size
                except OSError:
                    continue
                if total + tam > LIMITE_ZIP:
                    return n
                z.write(p, p.relative_to(pasta).as_posix())
                total, n = total + tam, n + 1
    return n


def achar_previa(pasta: Path) -> Path | None:
    for sub in ("dist", "build", "out", "public", ""):
        d = pasta / sub if sub else pasta
        if (d / "index.html").is_file():
            return d
    return None


def entregar(tid: str, resultado: str) -> dict:
    t = fila.pegar(tid)
    pasta = Path(t["pasta"]) if t and t["pasta"] else None
    linhas = [l for l in (resultado or "").strip().splitlines() if l.strip()]
    e = {"resumo": "\n".join(linhas[-6:])[:1500], "pasta": str(pasta or ""), "links": claude_sessao.links(resultado),
         "zip": "", "previa": "", "previa_dir": "", "arquivos": 0}
    if pasta and pasta.is_dir():
        try:
            n = _zipar(pasta, PASTA / "entregas" / f"{tid}.zip")
            if n:
                e["zip"], e["arquivos"] = f"/entregas/{tid}.zip", n
        except Exception as ex:  # noqa: BLE001
            registro.anotar("erro", f"zip: {ex}", tarefa=tid)
        prev = achar_previa(pasta)
        if prev:
            e["previa"], e["previa_dir"] = f"/previa/{tid}/", str(prev)
    return e


# ---------------- trabalhador e batimento ----------------
def _matar(pid: int) -> None:
    if pid:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=_CRIA)


def _vivo_e_claude(pid: int) -> bool:
    """O pid ainda é um processo do Claude (node/claude)? Evita matar outro programa que herdou o número."""
    if not pid:
        return False
    try:
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True,
                           text=True, creationflags=_CRIA, timeout=10)
        nome = r.stdout.split(",")[0].strip('"').lower() if r.stdout.strip().startswith('"') else ""
        return nome in ("claude.exe", "node.exe", "cmd.exe")
    except Exception:
        return False


def _mesma_pasta(a: str, b: str) -> bool:
    if not a or not b:
        return False
    x, y = Path(a), Path(b)
    return x == y or x in y.parents or y in x.parents


def passo_trabalhador() -> None:
    with _trava:   # escolher e começar juntos: duas voltas nunca pegam a mesma tarefa
        vagas = config()["max_paralelo"] - len(_procs)
        if vagas > 0:
            ocupadas = [t["pasta"] for t in fila.rodando() if t["quem"] == "claude_code" and t["pasta"]]
            for t in reversed(fila.listar(("na_fila",), limite=100)):
                if vagas < 1:
                    break
                if t["quem"] != "claude_code" or any(_mesma_pasta(t["pasta"], p) for p in ocupadas):
                    continue        # dois Claudes na mesma pasta passariam por cima um do outro
                falta = fila.espera_de(t)
                if falta:
                    passo = "Espera: " + falta[0]["titulo"][:60] + (" (parou)" if falta[0]["estado"] in fila.FINAIS else "")
                    if t["passo"] != passo:
                        _mudar(t["id"], passo=passo)
                    continue
                _iniciar(t)
                ocupadas.append(t["pasta"] or "")
                vagas -= 1
    executores.passo()


def _laco_trabalhador() -> None:
    while not _parar.is_set():
        try:
            passo_trabalhador()
            _olhar_limites()
        except Exception as e:  # noqa: BLE001
            registro.anotar("erro", f"trabalhador: {e}")
        _acorda.wait(1.5)
        _acorda.clear()


def _lembretes_md() -> list[str]:
    arq = PASTA / "batimento.md"
    if not arq.exists():
        PASTA.mkdir(parents=True, exist_ok=True)
        arq.write_text(BATIMENTO_MD, encoding="utf-8")
    out = []
    for l in arq.read_text(encoding="utf-8").splitlines():
        l = l.strip()
        if l.lower().startswith("- lembrar:"):
            out.append(l.split(":", 1)[1].strip())
    return out


def _uma_vez_hoje(chave: str) -> bool:
    hoje = time.strftime("%Y-%m-%d")
    if _avisos_dia.get(chave) == hoje:
        return False
    _avisos_dia[chave] = hoje
    return True


def batimento() -> list[str]:
    """Acorda, olha tudo e só chama o dono se valer a pena. Devolve o que fez."""
    cfg, agora, feito = config(), time.time(), []
    for t in fila.rodando():
        with _trava:
            ativo = t["id"] in _procs or t["id"] in executores.ativas
        if not ativo:
            _mudar(t["id"], estado="na_fila", passo="Retomando (a sessão tinha parado)")
            feito.append(f"retomar {t['titulo']}")
    for a in fila.aprovacoes_pendentes():
        idade = agora - (a["criada"] or agora)
        if idade > cfg["expira_aprovacao_h"] * 3600:
            decidir(a["id"], False, "sem resposta a tempo")
            feito.append(f"expirou: {a['titulo']}")
        elif idade > cfg["lembrar_min"] * 60 and agora - (a.get("lembrado") or 0) > cfg["lembrar_min"] * 60:
            fila.marcar_lembrado(a["id"])
            emitir("lembrar", {"tarefa": a["tarefa"], "texto": a["titulo"], "aprovacao": a["id"]})
            feito.append(f"lembrei: {a['titulo']}")
    for t in fila.listar(("perguntando", "esperando_resposta")):
        if agora - (t["atualizada"] or agora) > cfg["lembrar_min"] * 60 and agora - (t["lembrado"] or 0) > cfg["lembrar_min"] * 60:
            fila.mudar(t["id"], lembrado=agora)
            q = t["pergunta_claude"] or " / ".join(t["perguntas"] or [])
            emitir("lembrar", {"tarefa": t["id"], "texto": f"{t['titulo']}: {q}"})
            feito.append(f"lembrei pergunta: {t['titulo']}")
    for t in fila.listar(("falhou",), limite=20):
        if "limite de uso" in (t["erro"] or "") and (t["tentativas"] or 0) < 5:
            _mudar(t["id"], estado="na_fila", erro="", passo="Tentando de novo (limite de uso)")
            feito.append(f"tentar de novo: {t['titulo']}")
    try:
        if copia.diaria():
            feito.append("cópia de segurança do dia")
    except Exception as e:  # noqa: BLE001
        registro.anotar("erro", f"cópia de segurança: {e}")
    s = orcamento.situacao()
    if s["nivel"] != "ok" and _uma_vez_hoje("orcamento"):
        emitir("aviso", {"texto": f"Orçamento do mês em {s['pct']}% (US$ {s['gasto']:.2f} de US$ {s['limite']:.2f}).",
                         "tipo": "orcamento"})
        feito.append("aviso de orçamento")
    for l in _lembretes_md():
        if _uma_vez_hoje("md:" + l):
            emitir("lembrar", {"texto": l})
            feito.append(f"lembrete do batimento: {l}")
    registro.anotar("batimento", "; ".join(feito) or "tudo em ordem", itens=len(feito))
    emitir("batimento", {"feito": feito, "ts": agora})
    return feito


def _laco_batimento() -> None:
    if _parar.wait(60):
        return
    while True:
        try:
            batimento()
        except Exception as e:  # noqa: BLE001
            registro.anotar("erro", f"batimento: {e}")
        if _parar.wait(config()["batimento_min"] * 60):
            return


import executores  # noqa: E402 — usa as funções acima


def ligar() -> None:
    """Começo do núcleo: recupera o que estava rodando e liga o trabalhador e o batimento."""
    _parar.clear()
    for t in fila.recuperar_apos_reinicio():
        if _vivo_e_claude(t.get("pid") or 0):
            _matar(t["pid"])
        if t["quem"] == "jarvis":          # os arquivos ficaram na pasta: continua de onde estava
            pass
        elif t["quem"] != "claude_code":   # refazer do zero podia repetir algo que já foi mandado
            _mudar(t["id"], estado="falhou", passo="Parou", erro="O PC reiniciou no meio. Confira até onde foi antes de tentar de novo.")
        registro.anotar("recuperada", t["titulo"], tarefa=t["id"])
    for t in fila.listar(("esperando_resposta",), limite=200):
        if t["quem"] != "claude_code":
            _mudar(t["id"], estado="falhou", passo="Parou", erro="O PC reiniciou enquanto eu esperava você.")
    for a in fila.aprovacoes_pendentes():
        if a["tipo"] in ("permissao", "pergunta", "senha", "pagar", "acao"):   # a sessão que perguntou morreu junto
            fila.expirar(a["id"])
        else:
            _esperas[a["id"]] = threading.Event()
    _lembretes_md()
    threading.Thread(target=_laco_trabalhador, daemon=True, name="trabalhador").start()
    threading.Thread(target=_laco_batimento, daemon=True, name="batimento").start()


def desligar() -> None:
    _parar.set()

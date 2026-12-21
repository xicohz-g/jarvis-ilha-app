"""Servidor local do Jarvis Ilha (127.0.0.1): entrega as telas (web/) e a API.

A ilha e o app são duas páginas que conversam com este servidor e recebem
avisos ao vivo por /api/eventos (SSE). O host Qt (jarvis_ilha.py) se pluga em
HOST para tocar a fala e mexer nas janelas; sem ele (no navegador) tudo
continua funcionando, só sem som.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import queue
import re
import subprocess
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import aovivo
import cerebros
import cerebro
import dados
import meupc
import sistema
import voz

WEB = Path(__file__).resolve().parent / "web"
GAVETA = dados.PASTA / "gaveta"
VERSAO = "0.1"

HOST = None  # objeto com .falar(caminho_mp3, texto) e .comando(nome, dict)

# ---------------- eventos ao vivo ----------------
_clientes: list[queue.Queue] = []
_cli_trava = threading.Lock()


def publicar(tipo: str, dados_: dict | None = None) -> None:
    msg = json.dumps({"tipo": tipo, **(dados_ or {})}, ensure_ascii=False)
    with _cli_trava:
        for q in list(_clientes):
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass


# ---------------- estado da ilha ----------------
ILHA = {"modo": "repouso", "texto": "", "sub": ""}
_ilha_trava = threading.Lock()
CEL = None  # celular.Celular (ligado pelo iniciar)


def ilha(modo: str, texto: str = "", **extra) -> None:
    with _ilha_trava:
        ILHA.clear()
        ILHA.update({"modo": modo, "texto": texto, **extra})
        publicar("ilha", dict(ILHA))
    if CEL:
        CEL.estado(modo)


# ---------------- conversa ----------------
_parar_ouvir = threading.Event()
_ocupado = threading.Lock()
_ultimo_nivel = [0.0]


def _nivel(n: float) -> None:
    agora = time.time()
    if agora - _ultimo_nivel[0] > 0.045:
        _ultimo_nivel[0] = agora
        publicar("nivel", {"v": round(n, 3)})


FALA_ACABOU = threading.Event()     # o host Qt liga quando um áudio termina
_fim_conversa = threading.Event()   # ele parou a voz ativa na mão


def _modo_voz() -> str:
    return dados.ler()["ajustes"].get("modo_voz", "apertar")


def ouvir_e_responder(continuacao: bool = False) -> None:
    if not _ocupado.acquire(blocking=False):
        return
    modo = _modo_voz()
    if not continuacao:
        _fim_conversa.clear()
    seguir = False
    try:
        _parar_ouvir.clear()
        ilha("ouvindo", "Pode falar…" if continuacao else ("Segure e fale…" if modo == "segurar" else "Fale…"))
        erro_mic = []
        # segurar: só para quando ele solta a tecla; voz ativa na continuação: espera até 7 s ele começar
        extra = {"silencio_fim": 30.0, "max_seg": 60.0} if modo == "segurar" else {}

        def gravar(ao_bloco):
            try:
                wav = voz.ouvir(_nivel, _parar_ouvir, microfone=dados.ler()["ajustes"].get("microfone", ""),
                                ao_bloco=ao_bloco, **extra)
            except Exception as e:
                erro_mic.append(e)
                return None
            if wav:
                ilha("pensando", "…")
            return wav

        # o Gemini ao vivo já vai recebendo a fala enquanto ela acontece
        mic = aovivo.Gravacao(gravar)
        r = _responder(microfone=mic)
        if erro_mic:
            ilha("aviso", "Não consegui abrir o microfone", sub=str(erro_mic[0])[:80], icone="mic", cor="vermelho")
            time.sleep(3)
            ilha("repouso")
        seguir = modo == "conversa" and r != "sem_fala" and not erro_mic and not _fim_conversa.is_set()
    finally:
        _ocupado.release()
    if seguir:
        threading.Thread(target=_continuar_conversa, daemon=True).start()


def _continuar_conversa() -> None:
    """Voz ativa: depois que ele responde, ouve de novo sozinho (para quando ele fica quieto)."""
    if ILHA.get("modo") == "falando":
        FALA_ACABOU.wait(60)
    time.sleep(0.5)   # deixa o eco do alto-falante sumir
    if _fim_conversa.is_set() or ILHA.get("modo") not in ("repouso", "espiar"):
        return
    ouvir_e_responder(continuacao=True)


def conversar_texto(texto: str, origem: str = "pc") -> None:
    with _ocupado:
        ilha("pensando", texto)
        _responder(texto=texto, origem=origem)


def conversar_audio(wav: bytes, origem: str = "celular") -> None:
    with _ocupado:
        ilha("pensando", "…")
        _responder(audio=wav, origem=origem)


def _ativas() -> set[str]:
    d = dados.ler()
    on = {k for k, v in d.get("conexoes_on", {}).items() if v}
    try:
        import conexoes
        if not conexoes.email_estado().get("conectado"):
            on.discard("email")
        if not conexoes.agenda_estado().get("conectado"):
            on.discard("agenda")
        if not conexoes._wpp_reg():      # só o registro: perguntar ao WhatsApp desligado custava 2 s por conversa
            on.discard("whatsapp")
        else:
            on.add("whatsapp_conversa") if "whatsapp" in on else None
    except Exception:
        pass
    return on


def consultar(c: dict) -> str:
    """Busca o que o cérebro pediu. Sempre devolve texto (erro vira texto)."""
    import conexoes
    f, termo = c.get("fonte", ""), str(c.get("termo") or "")
    try:
        if f == "whatsapp":
            st = conexoes.whatsapp_estado()
            if not st.get("rodando"):
                conexoes.whatsapp_ligar()
                time.sleep(4)
            return conexoes.whatsapp_acao("resumo", horas=12)
        if f == "whatsapp_conversa":
            return conexoes.whatsapp_acao("ler_conversa", contato=termo, quantas=12)
        if f == "email":
            return conexoes.email_texto()
        if f == "agenda":
            return conexoes.agenda_texto(int(c.get("dias") or 7))
        if f == "clima":
            return conexoes.clima_texto(termo)
        if f == "obsidian":
            return conexoes.obsidian_buscar(termo)
        if f == "arquivos":
            return conexoes.arquivos_texto(termo)
        if f == "programas":
            import recursos
            apps = [a["nome"] for a in recursos.mapear()["apps"]]
            if termo:
                achados = [n for n in apps if termo.lower() in n.lower()]
                return ("Achei: " + ", ".join(achados[:30])) if achados else f"Nenhum programa com “{termo}”."
            return f"{len(apps)} programas: " + ", ".join(apps)
        if f == "pc":
            import psutil
            vm = psutil.virtual_memory()
            disco = psutil.disk_usage("C:\\")
            return (f"Memória {vm.percent}% ({vm.used / 2**30:.1f} de {vm.total / 2**30:.0f} GB), processador "
                    f"{psutil.cpu_percent(0.4)}%, disco C: {disco.percent}% cheio ({disco.free / 2**30:.0f} GB livres).")
    except Exception as e:
        return f"Não consegui ver {f}: {str(e)[:160]}"
    return f"Fonte desconhecida: {f}"


_NOMES_FONTE = {"whatsapp": "o WhatsApp", "whatsapp_conversa": "a conversa", "email": "os e-mails",
                "agenda": "a agenda", "clima": "o tempo", "obsidian": "suas notas", "arquivos": "seus arquivos",
                "pc": "o PC"}


_NOMES_IA = {"claude_code": "o Claude Code", "ollama": "o Llama do PC"}


def ao_ferramenta(nome: str, args: dict) -> str:
    """Ferramentas além de consultar/fazer: pedir_ia e as do gerente do Claude."""
    if nome == "pc":
        import maos
        if args.get("acao") == "lixeira":
            alvo = str(maos._um(args.get("alvo") or ""))     # erro sobe: o cérebro explica
            _pedir_maos({"acao": "lixeira", "alvo": alvo}, f"Mandar para a Lixeira: {Path(alvo).name}?", alvo)
            return "Preparei; ele precisa confirmar na tela."
        if args.get("acao") in ("digitar", "atalho"):
            import superficies
            if superficies.Tela().foco().get("terminal"):
                return "A janela da frente é um terminal; ali eu não digito."
            superficies.texto_ok(str(args.get("texto") or ""))
        return maos.fazer({k: v for k, v in args.items() if k != "confirmado"})
    if nome == "ver":
        import visao
        ilha("trabalhando", "Olhando " + ("a câmera" if args.get("onde") == "camera" else "a tela"), icone="olho")
        return visao.olhar(args.get("pergunta") or "", args.get("onde") or "tela")
    if nome == "aprender_ia":
        import ias_web
        f = ias_web.aprender(args.get("nome") or "", args.get("endereco") or "", args.get("bom_para") or "")
        return f"Aprendi: {f['nome']} ({f['endereco'] or 'programa do PC'}). Já dá para mandar tarefa para ela."
    if nome in ("mandar_tarefa", "ver_trabalhos", "responder_trabalho", "decidir"):
        return _ferramenta_trabalho(nome, args)
    if nome == "pedir_ia":
        import ias
        ia = args.get("ia") or "claude_code"
        ilha("trabalhando", "Pedindo a " + _NOMES_IA.get(ia, ia), icone="chip")

        def terminou(texto: str) -> None:
            publicar("ia_terminou", {"ia": ia, "texto": texto[:2000]})
            _guardar_conversa({"ouvi": "", "resposta": f"[{_NOMES_IA.get(ia, ia)}] {texto[:1500]}", "humor": "conseguiu"}, "pc")
            threading.Thread(target=_falar_aviso, args=(f"{_NOMES_IA.get(ia, ia).capitalize()} terminou. " + texto[:300],),
                             daemon=True).start()
        return ias.pedir(ia, args.get("pedido") or "", pasta=args.get("pasta") or "", ao_terminar=terminou)
    return f"ferramenta desconhecida: {nome}"


def _responder(texto: str = "", audio: bytes | None = None, origem: str = "pc", microfone=None) -> None:
    """Gemini ao vivo (voz direta); se ele não conectar, cai no cérebro antigo por pedido."""
    _ORIGEM[0] = origem
    estado = dados.ler()
    ativas = _ativas()
    aj = estado["ajustes"]
    tocar = origem == "pc" and aj.get("falar", True)

    def ao_consultar(c):
        ilha("trabalhando", "Olhando " + _NOMES_FONTE.get(c.get("fonte"), "isso"), icone="lupa")
        return consultar(c)

    def ao_agir(a):
        executar(a)   # erro sobe: ferramentas.despachar devolve "erro: …" para o cérebro explicar

    try:
        r = cerebros.conversar(estado, ativas, texto=texto, audio_wav=audio, microfone=microfone,
                             ao_consultar=ao_consultar, ao_agir=ao_agir, tocar=tocar, ao_ferramenta=ao_ferramenta,
                             ao_falar=lambda t: ilha("falando", t or "…", humor="feliz"))
    except aovivo.SemFala:
        ilha("repouso")
        return "sem_fala"
    except Exception as e:
        print(f"[ao vivo] {e}")
        if microfone is not None:
            microfone.acabou.wait()
            audio = microfone.wav
            if not audio:
                ilha("repouso")
                return
        if ILHA.get("modo") == "falando":   # caiu no meio da fala: não repete
            _voltar_repouso()
            return
        return _responder_antigo(texto=texto, audio=audio, origem=origem)
    if not r["ouvi"] and not r["resposta"]:
        ilha("repouso")
        return "sem_fala"
    _guardar_conversa(r, origem)
    if r.get("tocou"):
        _voltar_repouso()
    else:
        falar(r["resposta"], humor=r["humor"], origem=origem)


def conversar_celular(s) -> None:
    """Uma vez de conversa pelo celular (celular_voz.Sessao): a voz entra e sai por ela, o PC fica quieto."""
    if not _ocupado.acquire(timeout=10):
        return s.evento("erro", "Estou no meio de outra conversa no PC. Tenta de novo em instantes.")
    try:
        _ORIGEM[0] = "celular"
        estado = dados.ler()
        ativas = _ativas()

        def fase(modo, texto="", **extra):
            s.evento("fase", texto, modo=modo)
            ilha(modo, texto, **extra)

        def consultar_(c):
            fase("trabalhando", "Olhando " + _NOMES_FONTE.get(c.get("fonte"), "isso"), icone="lupa")
            return consultar(c)

        def ferramenta_(nome, args):
            s.evento("fase", _FASE_FERRAMENTA.get(nome, "Fazendo"), modo="trabalhando")
            return ao_ferramenta(nome, args)

        def gravar(ao_bloco):
            wav = s.gravar(ao_bloco)
            if wav:
                fase("pensando", "…")
            return wav
        mic = None if s.texto else aovivo.Gravacao(gravar)
        fase("pensando" if s.texto else "ouvindo", s.texto or "Falando pelo celular…")
        try:
            r = cerebros.conversar(estado, ativas, texto=s.texto, microfone=mic, tocar=False, ao_consultar=consultar_,
                                   ao_agir=lambda a: executar(a), ao_ferramenta=ferramenta_, ao_audio=s.audio, parar=s.parar,
                                   ao_texto=lambda q, t: s.evento("legenda", t, de=q),
                                   ao_falar=lambda t: fase("falando", t or "…", humor="feliz"))
        except aovivo.SemFala:
            return s.evento("vazio", "Não ouvi nada.")
        except aovivo._JaFalou:
            return
        except Exception as e:  # noqa: BLE001 — sem o ao vivo, tenta o cérebro por pedido
            print("[celular]", e)
            r = cerebro.pensar(estado, texto=s.texto, audio_wav=mic.wav if mic else None, ativas=ativas)
            for a in r.get("acoes") or []:
                executar(a)
        if not r["ouvi"] and not r["resposta"]:
            return s.evento("vazio", "Não ouvi nada.")
        _guardar_conversa(r, "celular")
        s.evento("resposta", r["resposta"], ouvi=r["ouvi"])
        if r["resposta"] and not r.get("tocou") and s.quer_voz and not s.parar.is_set():
            mp3 = voz.preparar_fala(r["resposta"], estado["ajustes"].get("voz", "pt-BR-AntonioNeural"))
            if mp3:
                s.mp3(Path(mp3).read_bytes())
                os.remove(mp3)
    except Exception as e:  # noqa: BLE001
        s.evento("erro", str(e)[:200])
    finally:
        _ocupado.release()
        s.acabar()
        if PENDENTES:
            _mostrar_pendente()
        else:
            ilha("repouso")


_FASE_FERRAMENTA = {"ver": "Olhando a tela", "pc": "Mexendo no PC", "mandar_tarefa": "Passando o trabalho",
                    "ver_trabalhos": "Vendo os trabalhos", "pedir_ia": "Falando com outra IA"}


def _guardar_conversa(r: dict, origem: str) -> None:
    def guardar(d):
        if r["ouvi"]:
            d["conversa"].append({"id": dados.novo_id(), "de": "eu", "texto": r["ouvi"], "t": dados.agora(), "origem": origem})
        if r["resposta"]:
            d["conversa"].append({"id": dados.novo_id(), "de": "jarvis", "texto": r["resposta"],
                                  "t": dados.agora(), "humor": r["humor"]})
        d["conversa"] = d["conversa"][-300:]
    dados.mudar(guardar)
    publicar("conversa", {})
    if CEL:
        if r["ouvi"]:
            CEL.log("eu", r["ouvi"])
        if r["resposta"]:
            CEL.log("jarvis", r["resposta"])


def _responder_antigo(texto: str = "", audio: bytes | None = None, origem: str = "pc") -> None:
    """Reserva: Gemini por pedido (JSON com resposta + ações) e voz do Edge."""
    estado = dados.ler()
    ativas = _ativas()
    try:
        r = cerebro.pensar(estado, texto=texto, audio_wav=audio, ativas=ativas)
        if r["consultas"]:
            if r["ouvi"]:
                ilha("pensando", r["ouvi"])
            nomes = {"whatsapp": "o WhatsApp", "whatsapp_conversa": "a conversa", "email": "os e-mails",
                     "agenda": "a agenda", "clima": "o tempo", "obsidian": "suas notas", "arquivos": "seus arquivos",
                     "pc": "o PC"}
            partes = []
            for c in r["consultas"]:
                ilha("trabalhando", "Olhando " + nomes.get(c.get("fonte"), "isso"), icone="lupa")
                partes.append(f"[{c.get('fonte')}{(' ' + str(c.get('termo'))) if c.get('termo') else ''}]\n{consultar(c)}")
            ouvi = r["ouvi"]
            r = cerebro.pensar(estado, texto=ouvi or texto, ativas=ativas, resultados="\n\n".join(partes))
            r["ouvi"] = ouvi or r["ouvi"]
    except Exception as e:
        ilha("aviso", "Fiquei sem cérebro agora", sub=str(e)[:90], icone="alerta", cor="vermelho")
        publicar("erro", {"texto": str(e)[:200]})
        time.sleep(4)
        ilha("repouso")
        return
    if not r["ouvi"] and not r["resposta"]:
        ilha("repouso")
        return
    if r["ouvi"]:
        ilha("pensando", r["ouvi"])
    _guardar_conversa(r, origem)
    for a in r["acoes"]:
        try:
            executar(a)
        except Exception:
            pass
    falar(r["resposta"], humor=r["humor"], origem=origem)


def falar(texto: str, humor: str = "feliz", origem: str = "pc") -> None:
    if not texto:
        if ILHA.get("modo") not in ("confirmar",):
            ilha("repouso")
        return
    ilha("falando", texto, humor=humor)
    aj = dados.ler()["ajustes"]
    quer_voz = aj.get("falar", True) or origem == "celular"
    mp3 = voz.preparar_fala(texto, aj.get("voz", "pt-BR-AntonioNeural")) if quer_voz else None
    if mp3 and CEL and origem == "celular" and CEL.falar(str(mp3)):
        # a voz foi para o celular: o PC fica quieto
        time.sleep(min(20, 1.0 + len(texto) * 0.065))
        try:
            os.remove(mp3)
        except OSError:
            pass
        _voltar_repouso()
    elif mp3 and HOST and aj.get("falar", True):
        FALA_ACABOU.clear()
        HOST.falar(str(mp3), texto)   # o host volta a ilha para repouso quando o som acabar
    else:
        time.sleep(min(9, 1.6 + len(texto) * 0.05))
        _voltar_repouso()


def _voltar_repouso() -> None:
    if ILHA.get("modo") == "falando":
        if PENDENTES:
            _mostrar_pendente()
        else:
            ilha("repouso", humor=ILHA.get("humor", ""))


def fala_acabou() -> None:
    _voltar_repouso()


# ---------------- confirmar antes de mandar (WhatsApp / e-mail) ----------------
PENDENTES: list[dict] = []


def _mostrar_pendente() -> None:
    if not PENDENTES:
        return
    p = PENDENTES[0]
    ilha("confirmar", p["titulo"], sub=p["resumo"], pid=p["id"],
         icone=p.get("icone") or ("whatsapp" if p["tipo"] == "whatsapp" else "email"),
         sim=p.get("sim", "Mandar"), nao=p.get("nao", "Cancelar"), sempre=bool(p.get("sempre")))
    publicar("pendentes", {"lista": PENDENTES})


def _pedir_maos(acao: dict, titulo: str, resumo: str) -> None:
    PENDENTES.append({"id": dados.novo_id(), "tipo": "maos", "titulo": titulo, "resumo": resumo[:300], "dados": acao,
                      "icone": "lixo", "sim": "Sim", "nao": "Não"})
    publicar("pendentes", {"lista": PENDENTES})
    if ILHA.get("modo") in ("repouso", "aviso", "trabalhando"):
        _mostrar_pendente()


def preparar_envio(tipo: str, dados_envio: dict) -> None:
    if tipo == "whatsapp":
        titulo = f"Mandar no WhatsApp para {dados_envio.get('para', '?')}?"
        resumo = dados_envio.get("texto", "")
    else:
        titulo = f"Mandar e-mail para {dados_envio.get('para', '?')}?"
        resumo = f"{dados_envio.get('assunto', '')} — {dados_envio.get('texto', '')}"
    PENDENTES.append({"id": dados.novo_id(), "tipo": tipo, "titulo": titulo, "resumo": resumo[:300], "dados": dados_envio})
    publicar("pendentes", {"lista": PENDENTES})
    if ILHA.get("modo") in ("repouso", "aviso"):
        _mostrar_pendente()


def resolver_pendente(pid: str, mandar: bool, sempre: bool = False) -> dict:
    import conexoes
    p = next((x for x in PENDENTES if x["id"] == pid), None)
    if not p:
        return {"ok": False, "erro": "já resolvido"}
    PENDENTES.remove(p)
    publicar("pendentes", {"lista": PENDENTES})
    if p["tipo"] == "nucleo":
        import nucleo_cliente
        try:
            r = nucleo_cliente.post(f"/aprovacao/{pid}", {"sim": bool(mandar), "resposta": "sempre" if sempre else ""})
        except Exception as e:
            r = {"ok": False, "erro": str(e)[:200]}
        ilha("aviso", "Pode seguir" if mandar else "Não deixei", sub=p["titulo"][:90], icone="ok" if mandar else "x",
             cor="verde" if mandar else "ambar", dur=2.5)
        return r
    if not mandar:
        ilha("aviso", "Cancelado", sub="não mandei nada", icone="x", cor="ambar", dur=2.5)
        return {"ok": True}
    d = p["dados"]
    if p["tipo"] == "maos":
        import maos
        try:
            r = maos.fazer({**d, "confirmado": True})
            ilha("aviso", "Pronto", sub=r[:90], icone="ok", cor="verde", dur=3)
            return {"ok": True, "resultado": r}
        except Exception as e:
            ilha("aviso", "Não consegui", sub=str(e)[:90], icone="alerta", cor="vermelho", dur=5)
            return {"ok": False, "erro": str(e)[:200]}
    try:
        if p["tipo"] == "whatsapp":
            res = conexoes.whatsapp_acao("mandar_mensagem", contato=d.get("para", ""), texto=d.get("texto", ""))
        else:
            res = conexoes.email_enviar(d.get("para", ""), d.get("assunto", "(sem assunto)"), d.get("texto", ""))
        ilha("aviso", "Mandado", sub=str(res)[:90], icone="ok", cor="verde", dur=3.5)
        return {"ok": True, "resultado": res}
    except Exception as e:
        ilha("aviso", "Não consegui mandar", sub=str(e)[:90], icone="alerta", cor="vermelho", dur=5)
        return {"ok": False, "erro": str(e)[:200]}


# ---------------- gerente do Claude (o núcleo sempre ligado) ----------------
_ORIGEM = ["pc"]
_ESTADOS_TXT = {"nova": "começando", "perguntando": "esperando sua resposta", "aguardando_sim": "esperando seu sim",
                "na_fila": "na fila", "rodando": "trabalhando", "esperando_resposta": "o Claude perguntou algo",
                "pronta": "pronto", "falhou": "parou com erro", "cancelada": "cancelado"}


def _nucleo_ligar() -> None:
    import nucleo_cliente
    if not nucleo_cliente.garantir_ligado():
        print("[núcleo] não ligou")
        return
    nucleo_cliente.ouvir(_evento_nucleo)
    try:
        for a in nucleo_cliente.get("/estado")["aprovacoes"]:
            _evento_nucleo({"tipo": "aprovacao", **a})
    except Exception as e:
        print("[núcleo] estado:", e)


def _avisar(titulo: str, sub: str = "", icone: str = "foguete", cor: str = "", falar_txt: str = "",
            celular_txt: str = "") -> None:
    if ILHA.get("modo") in ("repouso", "espiar", "aviso", "trabalhando"):
        ilha("aviso", titulo[:80], sub=sub[:120], icone=icone, cor=cor, dur=6, som=True)
    if falar_txt:
        threading.Thread(target=_falar_aviso, args=(falar_txt,), daemon=True).start()
    if CEL and (celular_txt or falar_txt):
        try:
            CEL.log("jarvis", celular_txt or falar_txt)
        except Exception:
            pass


def _evento_nucleo(ev: dict) -> None:
    tipo = ev.get("tipo")
    publicar("nucleo", {"evento": tipo, "dados": ev})
    if tipo == "tarefa":
        tid = ev.get("id")
        if ev.get("estado") == "rodando" and ILHA.get("modo") in ("repouso", "espiar", "trabalhando"):
            ilha("trabalhando", (ev.get("titulo") or "Trabalhando")[:42], pct=ev.get("progresso") or 0, tarefa=tid)
        elif ILHA.get("modo") == "trabalhando" and ILHA.get("tarefa") == tid and ev.get("estado") != "rodando":
            ilha("repouso")
    elif tipo == "aprovacao":
        if ev.get("tipo") == "pergunta":
            _avisar("O Claude perguntou", ev.get("titulo", ""), icone="conversar")
            _perguntar_por_voz("resposta", ev.get("tarefa", ""), ev.get("titulo", ""))
            return
        if any(p["id"] == ev["id"] for p in PENDENTES):
            return
        sim = "Mandar" if ev.get("tipo") == "comecar" else "Sim"
        PENDENTES.append({"id": ev["id"], "tipo": "nucleo", "titulo": ev.get("titulo", "")[:200],
                          "resumo": (ev.get("detalhe") or ev.get("titulo_tarefa") or "")[:300], "dados": {},
                          "sim": sim, "nao": "Não", "icone": "cadeado" if ev.get("tipo") in ("senha", "pagar") else "foguete",
                          "sempre": ev.get("tipo") == "senha", "qual": ev.get("tipo")})
        publicar("pendentes", {"lista": PENDENTES})
        if ILHA.get("modo") in ("repouso", "espiar", "aviso", "trabalhando"):
            _mostrar_pendente()
        if ev.get("tipo") in ("senha", "pagar"):     # senha e dinheiro: só apertando, nunca por voz
            threading.Thread(target=_falar_aviso, args=(ev.get("titulo", "") + " Confirme na tela ou no celular.",), daemon=True).start()
        else:
            _perguntar_por_voz("aprovacao", ev["id"], ev.get("titulo", "").rstrip("?") + ". Posso?")
        if CEL:
            try:
                CEL.log("jarvis", ev.get("titulo", "") + " Responda sim ou não.")
            except Exception:
                pass
    elif tipo == "aprovacao_resolvida":
        antes = len(PENDENTES)
        PENDENTES[:] = [p for p in PENDENTES if p["id"] != ev.get("id")]
        if len(PENDENTES) != antes:
            publicar("pendentes", {"lista": PENDENTES})
            if ILHA.get("modo") == "confirmar" and ILHA.get("pid") == ev.get("id"):
                _mostrar_pendente() if PENDENTES else ilha("repouso")
    elif tipo == "pergunta":
        qs = " ".join(ev.get("perguntas") or [])
        quem = "O Claude Code perguntou" if ev.get("de") == "claude" else "Antes de mandar, preciso saber"
        _avisar(quem, qs, icone="conversar", celular_txt=f"{quem}: {qs}")
        _perguntar_por_voz("resposta", ev.get("tarefa", ""), f"{quem} sobre {ev.get('titulo', 'o trabalho')}: {qs}")
    elif tipo == "entrega":
        links = ev.get("links") or []
        sub = links[0] if links else ("prévia pronta" if ev.get("previa") else ev.get("pasta", ""))
        _avisar("Pronto: " + ev.get("titulo", ""), sub, icone="ok", cor="verde",
                falar_txt=f"Terminei: {ev.get('titulo', 'o trabalho')}.",
                celular_txt=f"Pronto: {ev.get('titulo', '')}\n{ev.get('resumo', '')}" + ("\n" + "\n".join(links) if links else ""))
    elif tipo == "aviso":
        _avisar(ev.get("titulo") or "Aviso", ev.get("texto", ""), icone="alerta", cor="ambar",
                falar_txt=ev.get("texto", "") if ev.get("tipo") == "falhou" else "", celular_txt=ev.get("texto", ""))
    elif tipo == "lembrar":
        _avisar("Lembrete", ev.get("texto", ""), icone="alerta", cor="ambar", falar_txt="Lembrete: " + ev.get("texto", ""))
        if ev.get("aprovacao") and not any(p["id"] == ev["aprovacao"] and p.get("qual") in ("senha", "pagar") for p in PENDENTES):
            _perguntar_por_voz("aprovacao", ev["aprovacao"], "Ainda preciso do seu sim: " + ev.get("texto", "").rstrip("?") + ". Posso?")


# ---------------- iniciativa: falar primeiro e ouvir a resposta ----------------
_fila_voz: "queue.Queue[tuple[str, str, str]]" = queue.Queue()
_voz_ligada = [False]


def _perguntar_por_voz(tipo: str, alvo: str, texto: str) -> None:
    """tipo aprovacao (alvo = id da aprovação) ou resposta (alvo = id do trabalho)."""
    if not alvo or not texto:
        return
    if not dados.ler()["ajustes"].get("iniciativa", True):
        threading.Thread(target=_falar_aviso, args=(texto,), daemon=True).start()
        return
    _fila_voz.put((tipo, alvo, texto))
    if not _voz_ligada[0]:
        _voz_ligada[0] = True
        threading.Thread(target=_laco_iniciativa, daemon=True, name="iniciativa").start()


def _falar_e_esperar(texto: str) -> None:
    aj = dados.ler()["ajustes"]
    if not (aj.get("falar", True) and HOST):
        return
    mp3 = voz.preparar_fala(texto, aj.get("voz", "pt-BR-AntonioNeural"))
    if not mp3:
        return
    FALA_ACABOU.clear()
    HOST.falar(str(mp3), texto, mudar_ilha=False)
    FALA_ACABOU.wait(min(40, 4 + len(texto) * 0.09))
    time.sleep(0.35)


def _ainda_espera(tipo: str, alvo: str) -> bool:
    import nucleo_cliente
    try:
        if tipo == "aprovacao":
            return any(a["id"] == alvo for a in nucleo_cliente.get("/estado").get("aprovacoes", []))
        t = nucleo_cliente.get("/tarefa/" + alvo)
        return t.get("estado") in ("perguntando", "esperando_resposta") or any(
            a["tipo"] == "pergunta" for a in t.get("aprovacoes", []))
    except Exception:
        return False


def _laco_iniciativa() -> None:
    while True:
        tipo, alvo, texto = _fila_voz.get()
        try:
            _iniciativa(tipo, alvo, texto)
        except Exception as e:
            print("[iniciativa]", e)


def _ouvir_resposta() -> str:
    _parar_ouvir.clear()
    wav = voz.ouvir(_nivel, _parar_ouvir, max_seg=20, silencio_fim=1.3,
                    microfone=dados.ler()["ajustes"].get("microfone", ""))
    if not wav:
        return ""
    ilha("pensando", "…")
    import pipeline
    return (pipeline.transcrever(wav) or "").strip()


def _iniciativa(tipo: str, alvo: str, texto: str, ouvir=None) -> str:
    """Fala o que precisa, ouve e resolve. Devolve 'sim', 'nao', 'respondido' ou '' (ficou na ilha)."""
    import iniciativa
    import nucleo_cliente
    ouvir = ouvir or _ouvir_resposta
    for _ in range(90):   # espera ele acabar de conversar com o Jarvis (até 3 min)
        if ILHA.get("modo") not in ("ouvindo", "pensando", "falando") and _ocupado.acquire(blocking=False):
            break
        time.sleep(2)
    else:
        return ""
    try:
        for tentativa in range(2):
            if not _ainda_espera(tipo, alvo):
                return ""
            if tentativa == 0:
                fala = texto + (" Diga sim ou não." if tipo == "aprovacao" else "")
            else:
                fala = "Não entendi. É sim ou não?" if tipo == "aprovacao" else "Não ouvi. Pode repetir a resposta?"
            ilha("falando", fala[:120], humor="pensando")
            _falar_e_esperar(fala)
            ilha("ouvindo", "Sim ou não?" if tipo == "aprovacao" else "Sua resposta…")
            ouvido = ouvir()
            if not ouvido:
                continue
            if tipo == "aprovacao":
                sim = iniciativa.entender_sim_nao(ouvido)
                if sim is None:
                    continue
                PENDENTES[:] = [p for p in PENDENTES if p["id"] != alvo]
                publicar("pendentes", {"lista": PENDENTES})
                nucleo_cliente.post(f"/aprovacao/{alvo}", {"sim": sim, "resposta": ouvido})
                ilha("aviso", "Pode seguir" if sim else "Não deixei", sub=f"você disse: {ouvido[:70]}",
                     icone="ok" if sim else "x", cor="verde" if sim else "ambar", dur=3)
                _falar_e_esperar("Beleza, liberei." if sim else "Certo, não deixei.")
                return "sim" if sim else "nao"
            nucleo_cliente.post(f"/tarefa/{alvo}/responder", {"texto": ouvido})
            ilha("aviso", "Repassei a resposta", sub=ouvido[:90], icone="ok", cor="verde", dur=3)
            _falar_e_esperar("Anotado, repassei.")
            return "respondido"
        if PENDENTES:   # não entendeu: fica na ilha para ele apertar
            _mostrar_pendente()
        else:
            ilha("repouso")
        return ""
    finally:
        _ocupado.release()


def _ferramenta_trabalho(nome: str, args: dict) -> str:
    import nucleo_cliente
    if not nucleo_cliente.garantir_ligado():
        return "O núcleo do Jarvis não ligou; não consegui mexer nos trabalhos agora."
    if nome == "mandar_tarefa":
        ideia = (args.get("ideia") or "").strip()
        if not ideia:
            return "Faltou a ideia."
        quem = args.get("quem") or "claude_code"
        r = nucleo_cliente.post("/portao", {"texto": ideia, "origem": _ORIGEM[0], "pasta": args.get("pasta") or "", "quem": quem})
        if quem != "claude_code":
            return f"Comecei: {'eu mesmo faço no PC' if quem == 'pc' else 'vou pedir para a ' + quem}. (trabalho {r.get('tarefa', {}).get('id', '?')})"
        return ("Mandei para a fila. Vou escrever o prompt profissional e, se faltar algo importante, pergunto; "
                f"depois peço o sim para abrir o Claude Code. (trabalho {r.get('tarefa', {}).get('id', '?')})")
    est = nucleo_cliente.get("/estado")
    tarefas, aprov = est.get("tarefas", []), est.get("aprovacoes", [])
    if nome == "ver_trabalhos":
        abertas = [t for t in tarefas if t["estado"] not in ("pronta", "falhou", "cancelada")][:6]
        linhas = [f"{t['titulo']}: {_ESTADOS_TXT.get(t['estado'], t['estado'])}"
                  + (f" ({t['progresso']}%, {t['passo']})" if t["estado"] == "rodando" else "") for t in abertas]
        prontas = [t for t in tarefas if t["estado"] in ("pronta", "falhou")][:3]
        linhas += [f"{t['titulo']}: {_ESTADOS_TXT[t['estado']]}" for t in prontas]
        if aprov:
            linhas.append("Esperando seu sim: " + "; ".join(a["titulo"] for a in aprov[:3]))
        return "\n".join(linhas) or "Nenhum trabalho na fila."
    if nome == "responder_trabalho":
        tid = args.get("id") or next((t["id"] for t in tarefas if t["estado"] in ("perguntando", "esperando_resposta")),
                                     "") or next((a["tarefa"] for a in aprov if a["tipo"] == "pergunta"), "")
        if not tid:
            return "Nenhum trabalho está esperando resposta."
        r = nucleo_cliente.post(f"/tarefa/{tid}/responder", {"texto": args.get("resposta", "")})
        return "Repassei a resposta." if r.get("ok") else r.get("erro", "não deu")
    if nome == "decidir":
        sim = str(args.get("sim", "")).lower() in ("sim", "s", "true", "yes", "1")
        alvo = args.get("id") or next((a["id"] for a in aprov if a["tipo"] != "pergunta"), "")
        if not alvo:
            return "Não tem nada esperando o seu sim."
        a_ = next((a for a in aprov if a["id"] == alvo), {})
        if a_.get("tipo") in ("senha", "pagar"):
            return "Senha e pagamento ele precisa confirmar apertando, na tela ou no celular."
        p = next((x for x in PENDENTES if x["id"] == alvo), None)
        if p:
            PENDENTES.remove(p)
            publicar("pendentes", {"lista": PENDENTES})
        r = nucleo_cliente.post(f"/aprovacao/{alvo}", {"sim": sim})
        return ("Liberado." if sim else "Não deixei.") if r.get("ok") else r.get("erro", "não deu")
    return f"ferramenta desconhecida: {nome}"


def _abrir_do_nucleo(alvo: str) -> dict:
    alvo = (alvo or "").strip()
    if alvo.startswith("/"):
        alvo = "http://127.0.0.1:8795" + alvo
    if not alvo:
        return {"ok": False}
    if not alvo.startswith("http") and not Path(alvo).exists():
        return {"ok": False, "erro": "não achei"}
    os.startfile(alvo)  # noqa: S606 — abre no navegador/Explorer do dono
    return {"ok": True}


# ---------------- rotinas ----------------
def rodar_rotina(nome_ou_id: str) -> bool:
    import conexoes
    alvo = (nome_ou_id or "").lower().strip()
    r = next((x for x in dados.ler()["rotinas"] if x["id"] == nome_ou_id or x["nome"].lower() == alvo), None)
    if not r:
        r = next((x for x in dados.ler()["rotinas"] if alvo and alvo in x["nome"].lower()), None)
    if not r:
        return False
    ilha("trabalhando", "Rotina: " + r["nome"], icone="raio")
    falas = []
    for p in r.get("passos", []):
        t = p.get("tipo")
        try:
            if t == "falar" and p.get("texto"):
                falas.append(p["texto"])
            elif t == "resumo_dia":
                d = dados.ler()
                nome = d["perfil"].get("nome", "")
                partes = [f"Bom dia, {nome}." if datetime.now().hour < 12 else f"Oi, {nome}."]
                c = conexoes.clima()
                if not c.get("erro"):
                    partes.append(f"Agora faz {c['temp']} graus, {c['ceu']}, máxima de {c['max']}.")
                if conexoes.agenda_estado().get("conectado"):
                    hoje = [e for e in conexoes.agenda_itens(1)]
                    partes.append(f"Você tem {len(hoje)} compromissos hoje." if hoje else "Agenda livre hoje.")
                ab = [t_["texto"] for t_ in d["tarefas"] if not t_.get("feita")]
                if ab:
                    partes.append(f"{len(ab)} tarefas abertas, a primeira é {ab[0]}.")
                if conexoes.email_estado().get("conectado"):
                    try:
                        n = conexoes.email_novos().get("nao_lidos", 0)
                        partes.append(f"{n} e-mails não lidos." if n else "")
                    except Exception:
                        pass
                falas.append(" ".join(x for x in partes if x))
            elif t == "abrir":
                sistema.abrir(p.get("alvo", ""))
            elif t == "musica":
                sistema.tecla_midia(p.get("cmd", "tocar"))
            elif t == "timer":
                novo_timer(int(float(p.get("minutos") or 25) * 60), r["nome"])
            elif t == "clima":
                falas.append(conexoes.clima_texto())
            elif t == "lembrete" and p.get("texto"):
                novo_lembrete(p["texto"], time.time() + float(p.get("minutos") or 30) * 60)
        except Exception:
            pass
    dados.mudar(lambda d: [x.__setitem__("ultima", datetime.now().strftime("%Y-%m-%d %H:%M")) for x in d["rotinas"] if x["id"] == r["id"]])
    publicar("dados", {"parte": "rotinas"})
    texto = " ".join(falas).strip()
    if texto:
        threading.Thread(target=falar, args=(texto, "feliz"), daemon=True).start()
    else:
        ilha("aviso", "Rotina feita", sub=r["nome"], icone="ok", cor="verde", dur=3)
    return True


# ---------------- ações (cérebro e telas usam as mesmas) ----------------
_ultimo_aberto: dict[str, float] = {}


def executar(a: dict) -> None:
    t = a.get("tipo")
    if t == "whatsapp_enviar" and a.get("texto"):
        preparar_envio("whatsapp", {"para": a.get("para", ""), "texto": a["texto"]})
        return
    if t == "email_enviar" and a.get("para"):
        preparar_envio("email", {"para": a["para"], "assunto": a.get("assunto", ""), "texto": a.get("texto", "")})
        return
    if t == "anotar" and a.get("texto"):
        import conexoes
        conexoes.obsidian_anotar(a["texto"], "ideia" if a.get("onde") == "ideia" else "diario")
        return
    if t == "rotina":
        threading.Thread(target=rodar_rotina, args=(a.get("nome", ""),), daemon=True).start()
        return
    if t == "tarefa" and a.get("texto"):
        nova_tarefa(a["texto"])
    elif t == "concluir_tarefa":
        alvo = (a.get("texto") or "").lower()

        def f(d):
            for x in d["tarefas"]:
                if not x.get("feita") and alvo and alvo in x["texto"].lower():
                    x["feita"] = True
                    x["feita_em"] = dados.agora()
                    dados.ganhar_xp(d, 10)
                    return
        dados.mudar(f)
        publicar("dados", {"parte": "tarefas"})
    elif t == "lembrete" and a.get("texto"):
        quando = None
        if a.get("em_minutos") is not None:
            quando = time.time() + float(a["em_minutos"]) * 60
        elif a.get("quando"):
            try:
                quando = datetime.strptime(a["quando"], "%Y-%m-%d %H:%M").timestamp()
            except ValueError:
                quando = None
        novo_lembrete(a["texto"], quando or time.time() + 3600)
    elif t == "timer":
        novo_timer(int(a.get("segundos") or 60), a.get("nome") or "Timer")
    elif t == "memoria" and a.get("texto"):
        nova_memoria(a["texto"], a.get("grupo") or "outras")
    elif t == "musica":
        sistema.tecla_midia(a.get("cmd") or "alternar")
        publicar("musica", {})
    elif t == "abrir":
        alvo_ = (a.get("alvo") or "").strip().lower()
        if _ultimo_aberto.get(alvo_, 0) > time.time() - 4:   # o cérebro às vezes pede o mesmo 2x seguidas
            return
        _ultimo_aberto[alvo_] = time.time()
        if not sistema.abrir(a.get("alvo") or ""):
            raise RuntimeError(f"não achei como abrir “{a.get('alvo')}”")
    elif t == "conta_nova" and (a.get("nome") or a.get("texto")):
        site, para = (a.get("nome") or a.get("texto") or "").strip(), (a.get("texto") if a.get("nome") else "") or ""

        def f(d):
            d.setdefault("contas", [])
            d["contas"] = [c for c in d["contas"] if c.get("site", "").lower() != site.lower()]
            d["contas"].append({"site": site, "para": para.strip()})
        dados.mudar(f)
    elif t == "habito":
        marcar_habito(a.get("id") or "", +1)
    elif t == "pagina":
        if a.get("nome") in ("configuracoes", "ajustes"):
            if HOST:
                HOST.comando("abrir_config", {})
            return
        if HOST:
            HOST.comando("abrir_app", {"pagina": a.get("nome") or "inicio"})
        publicar("ir", {"pagina": a.get("nome") or "inicio"})
    elif t == "meupc":
        if HOST:
            HOST.comando("abrir_app", {"pagina": "meupc"})
        publicar("ir", {"pagina": "meupc", "verificar": True})
    elif t == "humor_mascote":
        publicar("humor", {"expressao": a.get("expressao") or "feliz"})


def nova_tarefa(texto: str, quando: str = "") -> None:
    dados.mudar(lambda d: d["tarefas"].insert(0, {"id": dados.novo_id(), "texto": texto.strip(), "feita": False,
                                                   "criada": dados.agora(), "quando": quando}))
    publicar("dados", {"parte": "tarefas"})


def novo_lembrete(texto: str, quando: float) -> None:
    dados.mudar(lambda d: d["lembretes"].append({"id": dados.novo_id(), "texto": texto.strip(), "quando": quando,
                                                  "avisado": False}))
    publicar("dados", {"parte": "lembretes"})
    hora = datetime.fromtimestamp(quando).strftime("%H:%M")
    ilha("aviso", "Lembrete marcado", sub=f"{texto} · {hora}", icone="sino", cor="ambar", dur=3.5)


def novo_timer(segundos: int, nome: str) -> None:
    dados.mudar(lambda d: d["timers"].append({"id": dados.novo_id(), "nome": nome, "total": segundos,
                                              "fim": time.time() + segundos, "pausado": None}))
    publicar("dados", {"parte": "timers"})


def nova_memoria(texto: str, grupo: str) -> None:
    def f(d):
        if any(m["texto"].lower() == texto.lower() for m in d["memorias"]):
            return
        d["memorias"].append({"id": dados.novo_id(), "texto": texto.strip(), "grupo": grupo, "t": dados.agora()})
        dados.ganhar_xp(d, 3)
    dados.mudar(f)
    publicar("dados", {"parte": "memorias"})


def marcar_habito(hid: str, delta: int) -> None:
    hoje = datetime.now().strftime("%Y-%m-%d")

    def f(d):
        for h in d["habitos"]:
            if h["id"] == hid:
                antes = h["feitos"].get(hoje, 0)
                h["feitos"][hoje] = max(0, min(h["meta"] * 2, antes + delta))
                if delta > 0 and antes < h["meta"] <= h["feitos"][hoje]:
                    dados.ganhar_xp(d, 8)
    dados.mudar(f)
    publicar("dados", {"parte": "habitos"})


# ---------------- relógio: lembretes e timers ----------------
def _relogio() -> None:
    while True:
        time.sleep(1)
        agora = time.time()
        avisos = []

        def f(d):
            for l in d["lembretes"]:
                if not l.get("avisado") and l["quando"] <= agora:
                    l["avisado"] = True
                    avisos.append(("Lembrete", l["texto"], "sino"))
            vivos = []
            for t in d["timers"]:
                if t.get("pausado") is None and t["fim"] <= agora:
                    avisos.append(("Timer acabou", t["nome"], "relogio"))
                else:
                    vivos.append(t)
            d["timers"] = vivos
        try:
            antes = dados.ler()
            if any((not l.get("avisado") and l["quando"] <= agora) for l in antes["lembretes"]) or \
               any((t.get("pausado") is None and t["fim"] <= agora) for t in antes["timers"]):
                dados.mudar(f)
                publicar("dados", {"parte": "lembretes"})
                publicar("dados", {"parte": "timers"})
        except Exception:
            continue
        try:
            agora_dt = datetime.now()
            hhmm, hoje_ = agora_dt.strftime("%H:%M"), agora_dt.strftime("%Y-%m-%d")
            for r in dados.ler()["rotinas"]:
                g = r.get("gatilho", {})
                if (r.get("ligada") and g.get("tipo") == "hora" and g.get("hora") == hhmm
                        and agora_dt.weekday() in (g.get("dias") or list(range(7)))
                        and not str(r.get("ultima", "")).startswith(hoje_)):
                    threading.Thread(target=rodar_rotina, args=(r["id"],), daemon=True).start()
        except Exception:
            pass
        for titulo, texto, icone in avisos:
            ilha("aviso", titulo, sub=texto, icone=icone, cor="ambar", dur=7, som=True)
            threading.Thread(target=_falar_aviso, args=(f"{titulo}: {texto}",), daemon=True).start()
            time.sleep(0.2)


def _falar_aviso(texto: str) -> None:
    time.sleep(1.2)
    aj = dados.ler()["ajustes"]
    if aj.get("falar", True) and HOST:
        mp3 = voz.preparar_fala(texto, aj.get("voz", "pt-BR-AntonioNeural"))
        if mp3:
            HOST.falar(str(mp3), texto, mudar_ilha=False)


def _demo_ilha(modo: str) -> None:
    """Mostra um estado da ilha por alguns segundos (Configurações → Entalho)."""
    if ILHA.get("modo") not in ("repouso", "aviso"):
        return
    if modo == "ouvindo":
        ilha("ouvindo", "Fale…")
        for i in range(40):
            _nivel(abs(__import__("math").sin(i / 3)) * 0.8)
            time.sleep(0.07)
    elif modo == "pensando":
        ilha("pensando", "que horas é o meu treino amanhã?")
        time.sleep(3)
    elif modo == "falando":
        ilha("falando", "Seu treino é amanhã às 18h. Quer que eu te lembre uma hora antes?", humor="feliz")
        time.sleep(5)
    elif modo == "aviso":
        ilha("aviso", "Lembrete", sub="Beber água", icone="sino", cor="ambar", dur=4, som=True)
        return
    elif modo == "trabalhando":
        for pct in range(0, 101, 5):
            ilha("trabalhando", "Verificando seu PC", icone="lupa", pct=pct)
            time.sleep(0.12)
    ilha("repouso")


def _exemplo_voz(v: str) -> None:
    nome = dados.ler()["perfil"].get("assistente", "Jarvis")
    texto = f"Oi! Eu sou o {nome}. É assim que eu vou falar com você."
    mp3 = voz.preparar_fala(texto, v or "pt-BR-AntonioNeural")
    if mp3 and HOST:
        HOST.falar(str(mp3), texto, mudar_ilha=False)


# ---------------- copiados ----------------
_PARECE_SEGREDO = re.compile(r"^(?=.*\d)(?=.*[A-Za-z])[A-Za-z0-9_\-\.=+/]{24,}$")


def novo_copiado(texto: str) -> None:
    texto = (texto or "").strip()
    if not texto or len(texto) > 20000:
        return
    if not dados.ler()["ajustes"].get("copiados", True):
        return
    if _PARECE_SEGREDO.match(texto):  # chave/token: não guarda
        return

    def f(d):
        d["copiados"] = [c for c in d["copiados"] if c["texto"] != texto]
        d["copiados"].insert(0, {"id": dados.novo_id(), "texto": texto, "t": dados.agora(), "fixo": False})
        fixos = [c for c in d["copiados"] if c.get("fixo")]
        soltos = [c for c in d["copiados"] if not c.get("fixo")][:60]
        d["copiados"] = sorted(fixos + soltos, key=lambda c: -c["t"])
    dados.mudar(f)
    publicar("dados", {"parte": "copiados"})


# ---------------- Meu PC ----------------
_pc = {"rodando": False, "relatorio": None}


def _verificar_pc() -> None:
    if _pc["rodando"]:
        return
    _pc["rodando"] = True
    ilha("trabalhando", "Verificando seu PC", icone="lupa")
    try:
        def prog(i, pct, txt):
            publicar("pc", {"etapa": i, "pct": pct, "arquivo": txt})
            with _ilha_trava:
                ILHA["pct"] = pct
            publicar("ilha", {**ILHA, "pct": pct})
        rel = meupc.verificar(prog)
        _pc["relatorio"] = rel
        publicar("pc", {"fim": True, "relatorio": rel})
        ilha("aviso", "Pronto, olhei tudo", sub=f"Saúde do PC: {rel['nota']}/100", icone="ok", cor="verde", dur=4)
    except Exception as e:
        publicar("pc", {"erro": str(e)[:200]})
        ilha("repouso")
    finally:
        _pc["rodando"] = False


# ---------------- celular e resumo ----------------
def _celular_info(qr: bool = False) -> dict:
    import celular
    if not CEL:
        return {"disponivel": False}
    info = {"disponivel": True, "estado": CEL.estado_ponte, "url": CEL.url, "conectados": CEL.conectados,
            "acesso": dados.ler()["celular"].get("acesso", False), "jarvis_x_aberto": celular.jarvis_x_aberto()}
    if qr:
        try:
            info["chave"] = CEL.chave()
            info["link"] = CEL.link()
            info["qr"] = CEL.qr_svg(info["link"])
        except Exception as e:
            info["erro"] = str(e)[:160]
    return info


_resumo_cache = {"t": 0.0, "v": {}}


def _resumo() -> dict:
    """Cartões do Início: clima, e-mail, WhatsApp e agenda (cada um só se estiver ligado)."""
    import conexoes
    if time.time() - _resumo_cache["t"] < 60:
        return _resumo_cache["v"]
    on = dados.ler().get("conexoes_on", {})
    v: dict = {}
    if on.get("clima", True):
        v["clima"] = conexoes.clima()
    if on.get("email", True) and conexoes.email_estado().get("conectado"):
        try:
            e = conexoes.email_novos(5)
            v["email"] = {"n": e.get("nao_lidos", 0), "itens": e.get("emails", [])[:3]}
        except Exception as ex:
            v["email"] = {"erro": str(ex)[:100]}
    if on.get("agenda", True) and conexoes.agenda_estado().get("conectado"):
        try:
            v["agenda"] = conexoes.agenda_itens(3)[:4]
        except Exception as ex:
            v["agenda_erro"] = str(ex)[:100]
    if on.get("whatsapp", True):
        st = conexoes.whatsapp_estado()
        v["whatsapp"] = {"rodando": st.get("rodando", False), "instalado": st.get("instalado", False)}
        if st.get("rodando"):
            try:
                v["whatsapp"]["esperando"] = conexoes.whatsapp_acao("esperando")[:600]
            except Exception:
                pass
    _resumo_cache.update(t=time.time(), v=v)
    return v


# ---------------- HTTP ----------------
def _hoje() -> str:
    return datetime.now().strftime("%Y-%m-%d")


class Tratador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):  # silêncio
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _corpo(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    # ---- GET ----
    def do_GET(self):
        if self._de_fora():
            return self._json({"erro": "de fora"}, 403)
        u = urlparse(self.path)
        p = u.path
        if p == "/api/cel_voz/sair":
            import celular_voz
            return celular_voz.sair(self, parse_qs(u.query))
        if p == "/api/eventos":
            return self._sse()
        if p.startswith("/api/nucleo/"):
            import nucleo_cliente
            try:
                return self._json(nucleo_cliente.get(p[len("/api/nucleo"):] + (("?" + u.query) if u.query else "")))
            except Exception as e:
                return self._json({"erro": str(e)[:200], "desligado": not nucleo_cliente.vivo()}, 502)
        if p == "/api/estado":
            d = dados.ler()
            d["_"] = {"ilha": ILHA, "tem_chave": cerebro.tem_chave(), "versao": VERSAO, "hoje": _hoje(),
                      "modelos": cerebro.ESCOLHIVEIS, "pendentes": PENDENTES,
                      "vozes": voz.VOZES, "pc": _pc["relatorio"], "pc_rodando": _pc["rodando"],
                      "gravando": GRAVADOR.gravando(), "host": HOST is not None,
                      "cerebros": cerebros.estado_lista(d.get("cerebro", {}).get("principal", "")),
                      "recursos": _recursos_resumo()}
            return self._json(d)
        if p == "/api/musica":
            return self._json(sistema.tocando())
        if p == "/api/conexoes":
            import conexoes
            return self._json({**conexoes.estado_todas(), "ligadas": dados.ler().get("conexoes_on", {})})
        if p == "/api/celular":
            return self._json(_celular_info(qr=True))
        if p == "/api/rosto":
            import rosto
            return self._json({**rosto.estado(), **dados.ler()["rosto"]})
        if p == "/api/resumo":
            return self._json(_resumo())
        if p == "/api/microfones_pc":
            try:
                import sounddevice as sd
                lista = [d["name"] for d in sd.query_devices() if d["max_input_channels"] > 0 and d["hostapi"] == 0]
            except Exception:
                lista = []
            return self._json({"lista": lista})
        if p == "/api/whatsapp_qr":
            import conexoes
            q = conexoes.whatsapp_qr()
            if q:
                return self._arquivo(q)
            return self._json({"erro": "sem QR"}, 404)
        if p == "/api/gravar":
            return self._json({"gravando": GRAVADOR.gravando(), "inicio": GRAVADOR.inicio,
                               "ultimas": GRAVADOR.ultimas(), "tem_ffmpeg": bool(GRAVADOR.ffmpeg())})
        if p == "/api/microfones":
            return self._json({"lista": GRAVADOR.microfones()})
        if p.startswith("/gaveta/"):
            alvo = (GAVETA / p[len("/gaveta/"):]).resolve()
            if GAVETA.resolve() in alvo.parents and alvo.is_file():
                return self._arquivo(alvo)
            return self._json({"erro": "não achei"}, 404)
        # arquivos da interface
        rel = p.lstrip("/") or "app.html"
        alvo = (WEB / rel).resolve()
        if WEB.resolve() not in alvo.parents and alvo != WEB.resolve() or not alvo.is_file():
            return self._json({"erro": "não achei"}, 404)
        return self._arquivo(alvo)

    def _arquivo(self, alvo: Path):
        b = alvo.read_bytes()
        tipo = mimetypes.guess_type(str(alvo))[0] or "application/octet-stream"
        if tipo.startswith("text/") or tipo in ("application/javascript",):
            tipo += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _sse(self):
        q: queue.Queue = queue.Queue(maxsize=500)
        with _cli_trava:
            _clientes.append(q)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            self.wfile.write(f"data: {json.dumps({'tipo': 'ilha', **ILHA}, ensure_ascii=False)}\n\n".encode())
            self.wfile.flush()
            while True:
                try:
                    msg = q.get(timeout=15)
                    self.wfile.write(f"data: {msg}\n\n".encode("utf-8"))
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except Exception:
            pass
        finally:
            with _cli_trava:
                if q in _clientes:
                    _clientes.remove(q)

    # ---- POST ----
    def _de_fora(self) -> bool:
        """Pedido feito por um site aberto no navegador (ou por outro nome apontando para cá). A ilha tem mãos: recusa."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        origem = self.headers.get("Origin")
        return host not in ("127.0.0.1", "localhost") or (
            bool(origem) and urlparse(origem).hostname not in ("127.0.0.1", "localhost"))

    def do_POST(self):
        if self._de_fora():
            return self._json({"ok": False, "erro": "de fora"}, 403)
        p = urlparse(self.path).path
        if p.startswith("/api/cel_voz/"):
            import celular_voz
            n = int(self.headers.get("Content-Length") or 0)
            if n > 2_000_000:
                self.close_connection = True
                return self._json({"ok": False}, 413)
            return self._json(celular_voz.post(p.rsplit("/", 1)[1], parse_qs(urlparse(self.path).query),
                                               self.rfile.read(n), conversar_celular))
        c = self._corpo()
        acao = c.get("acao", "")
        try:
            r = self._rota(p, acao, c)
        except Exception as e:
            return self._json({"ok": False, "erro": str(e)[:300]}, 500)
        return self._json(r if isinstance(r, dict) else {"ok": True})

    def _rota(self, p: str, acao: str, c: dict):
        if p.startswith("/api/nucleo/"):
            import nucleo_cliente
            if p == "/api/nucleo/abrir":
                return _abrir_do_nucleo(c.get("alvo", ""))
            return nucleo_cliente.post(p[len("/api/nucleo"):], c)
        if p == "/api/ouvir":
            if acao == "comecar":
                if ILHA.get("modo") == "ouvindo":
                    _parar_ouvir.set()
                else:
                    threading.Thread(target=ouvir_e_responder, daemon=True).start()
            elif acao in ("parar", "cancelar"):
                _parar_ouvir.set()
                if acao == "cancelar":
                    ilha("repouso")
            return {"ok": True}
        if p == "/api/falar":
            t = (c.get("texto") or "").strip()
            if t:
                threading.Thread(target=conversar_texto, args=(t,), daemon=True).start()
            return {"ok": True}
        if p == "/api/pendente":
            return resolver_pendente(c.get("id", ""), bool(c.get("mandar")), bool(c.get("sempre")))
        if p == "/api/config":
            secao, val = c.get("secao", ""), c.get("valores") or {}
            if secao == "chaves":
                cerebros.salvar_chaves(val)
                publicar("config", {"secao": "cerebro", "valores": dados.ler().get("cerebro", {})})
                return {"ok": True, "cerebros": cerebros.estado_lista(dados.ler().get("cerebro", {}).get("principal", ""))}
            if secao == "recursos":
                import recursos
                recursos.mapear(forcar=True)
                return {"ok": True, "recursos": _recursos_resumo()}
            if secao in ("conversar", "cerebro", "funcoes", "entalho", "conexoes_on", "celular", "rosto"):
                dados.mudar(lambda d: d.setdefault(secao, {}).update(val))
                publicar("config", {"secao": secao, "valores": dados.ler()[secao]})
            return {"ok": True}
        if p == "/api/contas":
            lista = [{"site": str(x.get("site", ""))[:60], "para": str(x.get("para", ""))[:80]}
                     for x in (c.get("contas") or []) if str(x.get("site", "")).strip()]
            dados.mudar(lambda d: d.__setitem__("contas", lista))
            return {"ok": True}
        if p == "/api/rotinas":
            if acao == "rodar":
                threading.Thread(target=rodar_rotina, args=(c.get("id", ""),), daemon=True).start()
            elif acao == "salvar":
                rot = c.get("rotina") or {}
                rot.setdefault("id", dados.novo_id())

                def f(d):
                    d["rotinas"] = [x for x in d["rotinas"] if x["id"] != rot["id"]]
                    d["rotinas"].append({"nome": "Rotina", "ligada": True, "gatilho": {"tipo": "manual"},
                                         "passos": [], "ultima": "", **rot})
                dados.mudar(f)
            elif acao == "apagar":
                dados.mudar(lambda d: d.__setitem__("rotinas", [x for x in d["rotinas"] if x["id"] != c.get("id")]))
            publicar("dados", {"parte": "rotinas"})
            return {"ok": True}
        if p == "/api/conexoes":
            import conexoes
            if acao == "whatsapp_ligar":
                return {"ok": conexoes.whatsapp_ligar()}
            if acao == "email_conectar":
                return conexoes.email_conectar(c.get("email", ""), c.get("senha", ""))
            if acao == "email_desconectar":
                conexoes.email_desconectar()
                return {"ok": True}
            if acao == "agenda_conectar":
                return conexoes.agenda_conectar(c.get("url", ""))
            if acao == "agenda_desconectar":
                conexoes.agenda_desconectar()
                return {"ok": True}
            if acao == "cidade":
                dados.mudar(lambda d: d["ajustes"].__setitem__("cidade", (c.get("cidade") or "São Paulo").strip()))
                return {"ok": True, "clima": conexoes.clima()}
        if p == "/api/celular":
            if not CEL:
                return {"ok": False, "erro": "celular indisponível"}
            if acao == "ligar":
                dados.mudar(lambda d: d["celular"].__setitem__("acesso", True))
                CEL.ligar_acesso(log=lambda m: publicar("celular_log", {"texto": m}))
            elif acao == "desligar":
                dados.mudar(lambda d: d["celular"].__setitem__("acesso", False))
                CEL.desligar_acesso()
            publicar("celular", _celular_info())
            return {"ok": True}
        if p == "/api/rosto":
            import rosto
            if acao == "testar":
                ilha("trabalhando", "Olhando para você", icone="olho")
                r = rosto.conferir(8)
                ilha("aviso", "Reconheci você" if r["ok"] else "Não reconheci", sub=r.get("motivo", ""),
                     icone="ok" if r["ok"] else "alerta", cor="verde" if r["ok"] else "vermelho", dur=3)
                return r
            if acao == "desbloquear":
                r = rosto.conferir(10)
                if r["ok"]:
                    publicar("desbloqueado", {})
                return r
        if p == "/api/voz" and acao == "exemplo":
            threading.Thread(target=_exemplo_voz, args=(c.get("voz") or "",), daemon=True).start()
            return {"ok": True}
        if p == "/api/conversa" and acao == "limpar":
            dados.mudar(lambda d: d.__setitem__("conversa", []))
            publicar("conversa", {})
            return {"ok": True}
        if p == "/api/host":
            if HOST:
                HOST.comando(c.get("cmd", ""), c)
            return {"ok": True}
        if p == "/api/ilha":  # a ilha avisa que acabou um aviso
            if acao == "repouso" and ILHA.get("modo") in ("aviso", "confirmar"):
                if ILHA.get("modo") == "confirmar":
                    return {"ok": True}
                if PENDENTES:
                    _mostrar_pendente()
                else:
                    ilha("repouso")
            if acao == "demo":
                threading.Thread(target=_demo_ilha, args=(c.get("modo", "ouvindo"),), daemon=True).start()
            return {"ok": True}
        if p == "/api/tarefas":
            if acao == "nova":
                nova_tarefa(c.get("texto", ""), c.get("quando", ""))
            else:
                def f(d):
                    for t in d["tarefas"]:
                        if t["id"] == c.get("id"):
                            if acao == "alternar":
                                t["feita"] = not t.get("feita")
                                t["feita_em"] = dados.agora()
                                dados.ganhar_xp(d, 10 if t["feita"] else -10)
                            elif acao == "editar":
                                t["texto"] = c.get("texto", t["texto"])
                    if acao == "apagar":
                        d["tarefas"] = [t for t in d["tarefas"] if t["id"] != c.get("id")]
                    if acao == "limpar_feitas":
                        d["tarefas"] = [t for t in d["tarefas"] if not t.get("feita")]
                dados.mudar(f)
                publicar("dados", {"parte": "tarefas"})
            return {"ok": True}
        if p == "/api/lembretes":
            if acao == "novo":
                novo_lembrete(c.get("texto", ""), float(c.get("quando") or time.time() + 600))
            elif acao == "apagar":
                dados.mudar(lambda d: d.__setitem__("lembretes", [l for l in d["lembretes"] if l["id"] != c.get("id")]))
                publicar("dados", {"parte": "lembretes"})
            return {"ok": True}
        if p == "/api/habitos":
            if acao in ("mais", "menos"):
                marcar_habito(c.get("id", ""), 1 if acao == "mais" else -1)
            elif acao == "novo":
                dados.mudar(lambda d: d["habitos"].append({"id": dados.novo_id(), "nome": c.get("nome", "Hábito"),
                                                           "icone": c.get("icone", "estrela"),
                                                           "meta": max(1, int(c.get("meta") or 1)),
                                                           "unidade": c.get("unidade", "vez"), "feitos": {}}))
            elif acao == "apagar":
                dados.mudar(lambda d: d.__setitem__("habitos", [h for h in d["habitos"] if h["id"] != c.get("id")]))
            publicar("dados", {"parte": "habitos"})
            return {"ok": True}
        if p == "/api/timers":
            if acao == "novo":
                novo_timer(int(c.get("segundos") or 60), c.get("nome") or "Timer")
            else:
                def f(d):
                    for t in d["timers"]:
                        if t["id"] != c.get("id"):
                            continue
                        if acao == "pausar" and t.get("pausado") is None:
                            t["pausado"] = max(0, t["fim"] - time.time())
                        elif acao == "retomar" and t.get("pausado") is not None:
                            t["fim"] = time.time() + t["pausado"]
                            t["pausado"] = None
                    if acao == "apagar":
                        d["timers"] = [t for t in d["timers"] if t["id"] != c.get("id")]
                dados.mudar(f)
                publicar("dados", {"parte": "timers"})
            return {"ok": True}
        if p == "/api/memorias":
            if acao == "nova":
                nova_memoria(c.get("texto", ""), c.get("grupo") or "outras")
            elif acao == "apagar":
                dados.mudar(lambda d: d.__setitem__("memorias", [m for m in d["memorias"] if m["id"] != c.get("id")]))
                publicar("dados", {"parte": "memorias"})
            return {"ok": True}
        if p == "/api/copiados":
            if acao == "copiar" and HOST:
                HOST.comando("copiar", {"texto": c.get("texto", "")})
            elif acao == "apagar":
                dados.mudar(lambda d: d.__setitem__("copiados", [x for x in d["copiados"] if x["id"] != c.get("id")]))
            elif acao == "fixar":
                def f(d):
                    for x in d["copiados"]:
                        if x["id"] == c.get("id"):
                            x["fixo"] = not x.get("fixo")
                dados.mudar(f)
            elif acao == "limpar":
                dados.mudar(lambda d: d.__setitem__("copiados", [x for x in d["copiados"] if x.get("fixo")]))
            publicar("dados", {"parte": "copiados"})
            return {"ok": True}
        if p == "/api/gaveta":
            return self._gaveta(acao, c)
        if p == "/api/mascote":
            dados.mudar(lambda d: d["mascote"].update({k: v for k, v in c.items() if k in PADRAO_MASCOTE}))
            publicar("mascote", dados.ler()["mascote"])
            return {"ok": True}
        if p == "/api/ajustes":
            dados.mudar(lambda d: d["ajustes"].update({k: v for k, v in c.items() if k in dados.PADRAO["ajustes"]}))
            publicar("ajustes", dados.ler()["ajustes"])
            return {"ok": True}
        if p == "/api/perfil":
            dados.mudar(lambda d: d["perfil"].update({k: v for k, v in c.items() if k in ("nome", "assistente")}))
            publicar("perfil", dados.ler()["perfil"])
            return {"ok": True}
        if p == "/api/musica":
            sistema.tecla_midia(acao or "alternar")
            return {"ok": True}
        if p == "/api/abrir":
            return {"ok": sistema.abrir(c.get("alvo", ""))}
        if p == "/api/meupc":
            if acao == "verificar":
                threading.Thread(target=_verificar_pc, daemon=True).start()
                return {"ok": True}
            if acao == "limpar_temp":
                r = meupc.limpar_temp()
                dados.mudar(lambda d: dados.ganhar_xp(d, 15))
                ilha("aviso", "Temporários limpos", sub=f"{r['apagados']} arquivos fora", icone="ok", cor="verde", dur=4)
                return {"ok": True, **r}
            if acao == "esvaziar_lixeira":
                r = meupc.esvaziar_lixeira()
                ilha("aviso", "Lixeira vazia", icone="ok", cor="verde", dur=3)
                return {"ok": True, **r}
            if acao == "abrir_inicializacao":
                subprocess.Popen(["cmd", "/c", "start", "ms-settings:startupapps"], creationflags=sistema.SEM_JANELA)
                return {"ok": True}
        if p == "/api/gravar":
            if acao == "comecar":
                r = GRAVADOR.comecar(int(c.get("fps") or 30), c.get("formato") or "mp4", c.get("microfone") or None,
                                    c.get("area") or "tudo")
                if r.get("ok"):
                    ilha("gravando", "Gravando a tela", inicio=time.time())
                    if HOST and c.get("esconder"):
                        HOST.comando("fechar_app", {})
                return r
            if acao == "parar":
                r = GRAVADOR.parar()
                ilha("aviso", "Gravação salva", sub=f"{r.get('segundos', 0)} s em Vídeos\\Jarvis", icone="ok", cor="verde", dur=4)
                publicar("gravar", {})
                return r
            if acao == "abrir_pasta":
                sistema.PASTA_VIDEOS.mkdir(parents=True, exist_ok=True)
                os.startfile(str(sistema.PASTA_VIDEOS))
                return {"ok": True}
            if acao == "abrir" and c.get("caminho"):
                alvo = Path(c["caminho"]).resolve()
                if sistema.PASTA_VIDEOS.resolve() in alvo.parents:
                    os.startfile(str(alvo))
                return {"ok": True}
        return {"ok": False, "erro": "rota desconhecida"}

    def _gaveta(self, acao: str, c: dict):
        GAVETA.mkdir(parents=True, exist_ok=True)
        if acao == "arquivo":
            nome = re.sub(r'[\\/:*?"<>|]+', "_", c.get("nome") or "arquivo")[:120]
            destino = GAVETA / nome
            i = 1
            while destino.exists():
                destino = GAVETA / f"{Path(nome).stem} ({i}){Path(nome).suffix}"
                i += 1
            destino.write_bytes(base64.b64decode(c.get("b64", "")))
            item = {"id": dados.novo_id(), "tipo": "arquivo", "nome": destino.name, "bytes": destino.stat().st_size,
                    "t": dados.agora()}
            dados.mudar(lambda d: d["gaveta"].insert(0, item))
        elif acao == "link":
            url = (c.get("url") or "").strip()
            tipo = "youtube" if re.search(r"youtu\.?be", url) else "instagram" if "instagram.com" in url else "link"
            dados.mudar(lambda d: d["gaveta"].insert(0, {"id": dados.novo_id(), "tipo": tipo, "url": url,
                                                         "nome": url, "t": dados.agora()}))
        elif acao == "baixar":
            threading.Thread(target=_baixar, args=(c.get("id"), c.get("como", "video")), daemon=True).start()
        elif acao == "abrir":
            item = next((g for g in dados.ler()["gaveta"] if g["id"] == c.get("id")), None)
            if item:
                if item.get("url") and item["tipo"] != "arquivo":
                    sistema.abrir(item["url"])
                else:
                    alvo = (GAVETA / item["nome"]).resolve()
                    if alvo.is_file() and GAVETA.resolve() in alvo.parents:
                        subprocess.Popen(["explorer", "/select,", str(alvo)])
        elif acao == "apagar":
            def f(d):
                for g in d["gaveta"]:
                    if g["id"] == c.get("id") and g["tipo"] == "arquivo":
                        alvo = (GAVETA / g["nome"]).resolve()
                        if alvo.is_file() and GAVETA.resolve() in alvo.parents:
                            try:
                                alvo.unlink()
                            except OSError:
                                pass
                d["gaveta"] = [g for g in d["gaveta"] if g["id"] != c.get("id")]
            dados.mudar(f)
        publicar("dados", {"parte": "gaveta"})
        return {"ok": True}


PADRAO_MASCOTE = set(dados.PADRAO["mascote"].keys())


def _baixar(gid: str, como: str) -> None:
    import shutil
    item = next((g for g in dados.ler()["gaveta"] if g["id"] == gid), None)
    exe = shutil.which("yt-dlp")
    if not item or not item.get("url") or not exe:
        ilha("aviso", "Não deu para baixar", sub="falta o yt-dlp" if not exe else "", icone="alerta", cor="vermelho", dur=4)
        return
    ilha("trabalhando", "Baixando " + ("a música" if como == "musica" else "o vídeo"), icone="baixar")
    modelo = str(GAVETA / "%(title).80s.%(ext)s")
    cmd = [exe, "--no-playlist", "-o", modelo, "--print", "after_move:filepath"]
    cmd += ["-x", "--audio-format", "mp3"] if como == "musica" else ["-f", "mp4/best"]
    cmd.append(item["url"])
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore",
                             timeout=900, creationflags=sistema.SEM_JANELA)
        caminho = (out.stdout.strip().splitlines() or [""])[-1]
        if caminho and os.path.isfile(caminho):
            nome = os.path.basename(caminho)
            dados.mudar(lambda d: d["gaveta"].insert(0, {"id": dados.novo_id(), "tipo": "arquivo", "nome": nome,
                                                         "bytes": os.path.getsize(caminho), "t": dados.agora()}))
            publicar("dados", {"parte": "gaveta"})
            ilha("aviso", "Baixado na gaveta", sub=nome[:60], icone="ok", cor="verde", dur=4)
        else:
            ilha("aviso", "Não deu para baixar", sub=(out.stderr or "")[-80:], icone="alerta", cor="vermelho", dur=5)
    except Exception as e:
        ilha("aviso", "Não deu para baixar", sub=str(e)[:80], icone="alerta", cor="vermelho", dur=5)


GRAVADOR = sistema.Gravador()


def _recursos_resumo() -> dict:
    try:
        import recursos
        m = recursos.mapear()
        return {"texto": recursos.resumo(m), "apps": len(m.get("apps", [])), "ias": m.get("ias", {}),
                "contas": m.get("contas", []), "atualizado": m.get("atualizado", 0)}
    except Exception as e:
        return {"texto": f"(erro: {e})", "apps": 0, "ias": {}, "contas": [], "atualizado": 0}


def _aquecer_mapa() -> None:
    """Monta o mapa do que ele tem ao abrir, para a 1ª conversa não esperar ~3 s."""
    try:
        import recursos
        recursos.mapear()
    except Exception:
        pass


def iniciar(porta: int = 8790) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer(("127.0.0.1", porta), Tratador)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=_relogio, daemon=True).start()
    threading.Thread(target=_aquecer_mapa, daemon=True).start()
    threading.Thread(target=_nucleo_ligar, daemon=True).start()
    _ligar_celular()
    return srv


def _ligar_celular() -> None:
    global CEL
    try:
        import celular

        def historico():
            return [{"speaker": "user" if m["de"] == "eu" else "jarvis", "text": m["texto"]}
                    for m in dados.ler()["conversa"][-40:]]

        def cor():
            h = dados.ler()["mascote"].get("olhos", "#5CE1FF").lstrip("#")
            return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
        CEL = celular.Celular(ao_texto=lambda t: conversar_texto(t, "celular"),
                              ao_audio=lambda w: conversar_audio(w, "celular"),
                              historico=historico, nome=lambda: dados.ler()["perfil"].get("assistente", "Jarvis"), cor=cor)
        CEL.ao_mudar = lambda e: publicar("celular", _celular_info())
        if dados.ler()["celular"].get("acesso"):
            CEL.ligar_acesso(log=lambda m: publicar("celular_log", {"texto": m}))
    except Exception as e:
        print("celular:", e)


if __name__ == "__main__":  # só o servidor, para abrir no navegador
    iniciar()
    print("Jarvis Ilha em http://127.0.0.1:8790/app.html  e  /ilha.html")
    while True:
        time.sleep(3600)

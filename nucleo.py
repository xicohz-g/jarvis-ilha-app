# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Núcleo do Jarvis: o processo sem tela que fica sempre ligado (o supervisor servico.py religa se cair).

Escuta só em 127.0.0.1:8795. Tudo pede o token de dados/nucleo.token (header X-Jarvis-Token), menos /saude,
/previa e /entregas (arquivos de trabalhos prontos) e /aprovar (usa o token próprio de cada tarefa).

    GET  /saude · /estado · /tarefa/<id> · /registro?n= · /orcamento · /eventos (SSE) · /previa/<id>/… · /entregas/<id>.zip
    POST /portao {texto, origem, pasta} · /tarefa/<id>/{responder,cancelar,retomar} · /aprovacao/<id> {sim, resposta}
         /orcamento {limite, aviso_pct, contar_claude_code} · /config {…} · /aprovar (MCP) · /desligar
         /cofre {acao: guardar|nivel|apagar|revogar} · /ias {acao: aprender|entrar} · /parar (tudo) · /celular {acao}
         /celular/comando {d, espera}   (manda no celular)
    GET  /cofre · /ias · /celular
"""
from __future__ import annotations

import json
import mimetypes
import os
import queue
import secrets
import sys
import threading
import time
import traceback
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE), str(BASE / "jarvis")]        # as peças do Jarvis ficam na pasta jarvis/

import onde  # noqa: E402
import fila  # noqa: E402
import gerente  # noqa: E402
import orcamento  # noqa: E402
import politica  # noqa: E402
import projetos  # noqa: E402
import registro  # noqa: E402
import cofre  # noqa: E402

PORTA = 8795
VERSAO = "6.0"
PORTA_RESERVA = 8798     # a conversa do celular quando a ilha está fechada
PASTA = onde.DADOS
_clientes: list[queue.Queue] = []
_cli_trava = threading.Lock()
_servidor: ThreadingHTTPServer | None = None
CELULAR = None      # celular_portao.Portao, ligado no main


def token() -> str:
    arq = PASTA / "nucleo.token"
    try:
        t = arq.read_text(encoding="utf-8").strip()
        if t:
            return t
    except FileNotFoundError:
        pass
    PASTA.mkdir(parents=True, exist_ok=True)
    t = secrets.token_urlsafe(24)
    arq.write_text(t, encoding="utf-8")
    return t


def publicar(tipo: str, d: dict) -> None:
    msg = json.dumps({"tipo": tipo, **(d or {})}, ensure_ascii=False, default=str)
    with _cli_trava:
        for q in list(_clientes):
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass


def estado() -> dict:
    ts = fila.listar(limite=60)
    return {"tarefas": [gerente.resumo(t) for t in ts], "projetos": projetos.situacao(ts),
            "aprovacoes": fila.aprovacoes_pendentes(), "orcamento": orcamento.situacao(),
            "config": gerente.config(), "niveis": politica.NIVEIS, "pasta_projetos": str(gerente.pasta_projetos()), "versao": VERSAO}


class Tratador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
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

    def _autorizado(self, q: dict) -> bool:
        if self.headers.get("Origin"):      # nenhum site tem o que fazer aqui
            return False
        t = self.headers.get("X-Jarvis-Token") or (q.get("t") or [""])[0]
        return bool(t) and secrets.compare_digest(t, token())

    def _arquivo(self, alvo: Path, raiz: Path):
        try:
            alvo = alvo.resolve()
            if raiz.resolve() not in alvo.parents and alvo != raiz.resolve():
                return self._json({"erro": "fora da pasta"}, 403)
            if alvo.is_dir():
                alvo = alvo / "index.html"
            b = alvo.read_bytes()
        except Exception:
            return self._json({"erro": "não achei"}, 404)
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(alvo.name)[0] or "application/octet-stream")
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
        self.end_headers()
        try:
            self.wfile.write(b": ola\n\n")
            self.wfile.flush()
            while True:
                try:
                    self.wfile.write(f"data: {q.get(timeout=15)}\n\n".encode("utf-8"))
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except Exception:
            pass
        finally:
            with _cli_trava:
                if q in _clientes:
                    _clientes.remove(q)

    def do_GET(self):
        u = urlparse(self.path)
        p, q = u.path, parse_qs(u.query)
        if p == "/saude":
            return self._json({"ok": True, "versao": VERSAO, "pid": os.getpid()})
        if p.startswith("/previa/"):
            partes = p.split("/", 3)
            t = fila.pegar(partes[2]) if len(partes) > 2 else None
            d = ((t or {}).get("entrega") or {}).get("previa_dir")
            if not d:
                return self._json({"erro": "sem prévia"}, 404)
            return self._arquivo(Path(d) / unquote(partes[3] if len(partes) > 3 else ""), Path(d))
        if p.startswith("/entregas/") and p.endswith(".zip"):
            return self._arquivo(PASTA / "entregas" / Path(p).name, PASTA / "entregas")
        if not self._autorizado(q):
            return self._json({"erro": "sem token"}, 401)
        if p == "/eventos":
            return self._sse()
        if p == "/estado":
            return self._json(estado())
        if p.startswith("/tarefa/"):
            t = fila.pegar(p.split("/")[2])
            if not t:
                return self._json({"erro": "não achei"}, 404)
            return self._json({**gerente.resumo(t), "registro": registro.ultimos(60, tarefa=t["id"]),
                               "aprovacoes": fila.aprovacoes_pendentes(t["id"])})
        if p == "/registro":
            return self._json({"linhas": registro.ultimos(int((q.get("n") or ["100"])[0]))})
        if p == "/orcamento":
            return self._json(orcamento.situacao())
        if p == "/cofre":
            return self._json({"logins": cofre.listar(), "usos": cofre.usos()})
        if p == "/celular":
            return self._json(CELULAR.situacao() if CELULAR else {"erro": "o portão do celular não ligou"})
        if p == "/celular/espelho":
            return self._json(CELULAR.espelho.situacao() if CELULAR else {"erro": "o portão do celular não ligou"})
        if p == "/celular/camera":
            return self._json(CELULAR.camera.situacao() if CELULAR else {"erro": "o portão do celular não ligou"})
        if p in ("/celular/espelho.mjpg", "/celular/camera.mjpg") and CELULAR:
            return self._ao_vivo(CELULAR.camera if "camera" in p else CELULAR.espelho)
        if p == "/ias":
            import ias_web
            return self._json({"ias": ias_web.fichas()})
        return self._json({"erro": "rota"}, 404)

    def _ao_vivo(self, fonte):
        """A tela ou a câmera do celular, quadro a quadro. Fechou a janela, o celular para de mandar."""
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=quadro")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        quadros, ultimo, parado = fonte.quadros(), b"", 0
        abre, comecou = b"Content-Type: image/jpeg\r\n\r\n", False
        try:
            self.wfile.write(b"--quadro\r\n")
            for j in quadros:
                parado = 0 if j else parado + 1
                if not j and parado % 3:
                    continue
                ultimo = j or ultimo          # parado há 3 s: repete o último, só para saber se a janela ainda está aberta
                # a abertura do quadro seguinte vai logo atrás deste: o navegador só mostra a imagem quando ela chega
                self.wfile.write((b"" if comecou else abre) + ultimo + b"\r\n--quadro\r\n" + abre if ultimo else b"X-Espera: 1\r\n")
                comecou = comecou or bool(ultimo)
                self.wfile.flush()
        except OSError:
            pass
        finally:
            quadros.close()

    def do_POST(self):
        u = urlparse(self.path)
        p, q = u.path, parse_qs(u.query)
        c = self._corpo()
        if p == "/aprovar":   # do servidor MCP, com o token da tarefa (não o do dono)
            r = gerente.pedir_permissao(str(c.get("tarefa", "")), self.headers.get("X-Jarvis-Tarefa-Token", ""),
                                        str(c.get("tool_name", "")), c.get("input") or {})
            return self._json(r)
        if not self._autorizado(q):
            return self._json({"erro": "sem token"}, 401)
        try:
            return self._json(self._rota(p, c))
        except Exception as e:  # noqa: BLE001
            registro.anotar("erro", f"{p}: {e}")
            return self._json({"ok": False, "erro": str(e)[:300]}, 500)

    def _rota(self, p: str, c: dict) -> dict:
        if p == "/portao":
            feito = gerente.na_hora(str(c.get("texto") or c.get("ideia") or ""), str(c.get("quem") or "auto"),
                                    origem=str(c.get("origem") or "pc"))
            if feito:
                return {"ok": True, "feito": feito, "tarefa": {}}
            t = gerente.receber(str(c.get("texto") or c.get("ideia") or ""), origem=str(c.get("origem") or "pc"),
                                pasta=str(c.get("pasta") or ""), quem=str(c.get("quem") or "auto"),
                                projeto=str(c.get("projeto") or ""), limite_min=float(c.get("limite_min") or 0), limite_usd=float(c.get("limite_usd") or 0))
            return {"ok": True, "tarefa": t}
        if p == "/projeto":
            return {"ok": True, **projetos.criar(str(c.get("texto") or ""), str(c.get("origem") or "pc"), float(c.get("limite_min") or 0), c.get("claude"))}
        if p.startswith("/tarefa/"):
            _, _, tid, acao = (p.split("/") + [""])[:4]
            if acao == "responder":
                return gerente.responder(tid, str(c.get("texto") or ""))
            if acao == "cancelar":
                return gerente.cancelar(tid)
            if acao == "retomar":
                return gerente.retomar(tid)
        if p.startswith("/aprovacao/"):
            return gerente.decidir(p.split("/")[2], bool(c.get("sim")), str(c.get("resposta") or ""))
        if p == "/orcamento":
            return {"ok": True, "orcamento": orcamento.configurar(**{k: v for k, v in c.items()
                                                                     if k in ("limite", "aviso_pct", "contar_claude_code")})}
        if p == "/config":
            return {"ok": True, "config": gerente.salvar_config(**c)}
        if p == "/parar":
            return gerente.parar_tudo()
        if p == "/cofre":
            return self._cofre(c)
        if p == "/ias":
            import ias_web
            import navegador
            if c.get("acao") == "aprender":
                return {"ok": True, "ia": ias_web.aprender(str(c.get("nome") or ""), str(c.get("endereco") or ""),
                                                           str(c.get("bom_para") or ""))}
            if c.get("acao") == "entrar":
                f = ias_web.achar(str(c.get("id") or "")) if c.get("id") else None
                return {"ok": True, "texto": navegador.nav.entrar((f or {}).get("endereco") or str(c.get("url") or ""))}
        if p == "/celular/comando":
            if not CELULAR:
                return {"ok": False, "erro": "o portão do celular não ligou"}
            return {"ok": True, **CELULAR.comandar(c.get("d") or {}, min(60, float(c.get("espera") or 25)))}
        if p == "/celular":
            return CELULAR.acao(c) if CELULAR else {"ok": False, "erro": "o portão do celular não ligou"}
        if p == "/batimento":
            return {"ok": True, "feito": gerente.batimento()}
        if p == "/desligar":
            threading.Thread(target=desligar, daemon=True).start()
            return {"ok": True}
        return {"ok": False, "erro": "rota"}


    @staticmethod
    def _cofre(c: dict) -> dict:
        a, lid = c.get("acao"), str(c.get("id") or "")
        if a == "guardar":
            return {"ok": True, "login": cofre.guardar(str(c.get("site") or ""), str(c.get("usuario") or ""),
                                                       str(c.get("senha") or ""), str(c.get("nome") or ""),
                                                       str(c.get("categoria") or "comum"), str(c.get("nivel") or "perguntar"))}
        if a == "nivel":
            return {"ok": True, "login": cofre.mudar_nivel(lid, str(c.get("nivel") or ""))}
        if a == "apagar":
            cofre.apagar(lid)
            return {"ok": True}
        if a == "revogar":
            return {"ok": True, "n": cofre.revogar(lid)}
        return {"ok": False, "erro": "ação"}


def ja_ligado(porta: int = PORTA) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/saude", timeout=2) as r:
            return json.loads(r.read()).get("ok", False)
    except Exception:
        return False


def iniciar(porta: int = PORTA, com_gerente: bool = True) -> ThreadingHTTPServer:
    global _servidor
    gerente.PORTA = porta
    token()
    gerente.ouvintes.append(publicar)
    registro._ouvintes.append(lambda l: publicar("registro", l))
    _servidor = ThreadingHTTPServer(("127.0.0.1", porta), Tratador)
    _servidor.daemon_threads = True
    threading.Thread(target=_servidor.serve_forever, daemon=True, name="portao").start()
    if com_gerente:
        gerente.ligar()
    registro.anotar("nucleo_ligado", f"núcleo {VERSAO} na porta {porta}", pid=os.getpid())
    return _servidor


def ligar_celular() -> None:
    global CELULAR
    try:
        import celular_portao
        CELULAR = celular_portao.Portao().iniciar()
        gerente.AO_PARAR.append(CELULAR.parar_tudo)
        if celular_portao.ler()["ligado"]:
            CELULAR.tunel.ligar()
    except Exception as e:  # noqa: BLE001 — sem celular o resto continua
        registro.anotar("erro", f"portão do celular: {e}")


def ligar_reserva() -> None:
    try:
        import celular_portao
        import servidor
        servidor.iniciar_reserva(PORTA_RESERVA, lambda: not celular_portao.ilha_viva())
    except Exception as e:  # noqa: BLE001
        registro.anotar("erro", f"conversa de reserva: {e}")


def desligar() -> None:
    registro.anotar("nucleo_desligado", "pedido de desligar")
    gerente.desligar()
    if CELULAR:
        CELULAR.desligar()
    time.sleep(0.3)
    if _servidor:
        _servidor.shutdown()
    os._exit(0)


def main() -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    log = open(PASTA / "nucleo.log", "a", encoding="utf-8", buffering=1)
    if sys.stdout is None or not sys.stdout.isatty():
        sys.stdout = sys.stderr = log

    def ao_erro(tipo, valor, tb):
        log.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "".join(traceback.format_exception(tipo, valor, tb)))
    sys.excepthook = ao_erro
    threading.excepthook = lambda a: ao_erro(a.exc_type, a.exc_value, a.exc_traceback)
    if ja_ligado():
        print("núcleo já está ligado")
        return
    iniciar()
    ligar_celular()
    ligar_reserva()
    print(time.strftime("%H:%M:%S"), f"núcleo ligado em 127.0.0.1:{PORTA}")
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()

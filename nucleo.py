"""Núcleo do Jarvis: o processo sem tela que fica sempre ligado (o supervisor servico.py religa se cair).

Escuta só em 127.0.0.1:8795. Tudo pede o token de dados/nucleo.token (header X-Jarvis-Token), menos /saude,
/previa e /entregas (arquivos de trabalhos prontos) e /aprovar (usa o token próprio de cada tarefa).

    GET  /saude · /estado · /tarefa/<id> · /registro?n= · /orcamento · /eventos (SSE) · /previa/<id>/… · /entregas/<id>.zip
    POST /portao {texto, origem, pasta} · /tarefa/<id>/{responder,cancelar,retomar} · /aprovacao/<id> {sim, resposta}
         /orcamento {limite, aviso_pct, contar_claude_code} · /config {…} · /aprovar (MCP) · /desligar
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
sys.path.insert(0, str(BASE))

import fila  # noqa: E402
import gerente  # noqa: E402
import orcamento  # noqa: E402
import registro  # noqa: E402

PORTA = 8795
VERSAO = "2.0"
PASTA = BASE / "dados"
_clientes: list[queue.Queue] = []
_cli_trava = threading.Lock()
_servidor: ThreadingHTTPServer | None = None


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
    return {"tarefas": [gerente.resumo(t) for t in fila.listar(limite=40)],
            "aprovacoes": fila.aprovacoes_pendentes(), "orcamento": orcamento.situacao(),
            "config": gerente.config(), "pasta_projetos": str(gerente.pasta_projetos()), "versao": VERSAO}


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
        return self._json({"erro": "rota"}, 404)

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
            t = gerente.receber(str(c.get("texto") or c.get("ideia") or ""), origem=str(c.get("origem") or "pc"),
                                pasta=str(c.get("pasta") or ""))
            return {"ok": True, "tarefa": t}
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
        if p == "/batimento":
            return {"ok": True, "feito": gerente.batimento()}
        if p == "/desligar":
            threading.Thread(target=desligar, daemon=True).start()
            return {"ok": True}
        return {"ok": False, "erro": "rota"}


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


def desligar() -> None:
    registro.anotar("nucleo_desligado", "pedido de desligar")
    gerente.desligar()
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
    print(time.strftime("%H:%M:%S"), f"núcleo ligado em 127.0.0.1:{PORTA}")
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()

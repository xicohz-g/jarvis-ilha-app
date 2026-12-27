# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Cópia de segurança do que o Jarvis sabe: um .zip por dia em dados/copias, e volta de qualquer uma delas.

    copia.fazer("antes de atualizar")   -> {"nome": "2026-12-26_1930_antes-de-atualizar.zip", ...}
    copia.lista()                       -> da mais nova para a mais velha
    copia.voltar(nome)                  -> guarda o de agora e põe o da cópia no lugar
    copia.ultimo_bom("estado.json")     -> o conteúdo bom mais novo (dados.py usa quando o arquivo estraga)

Senhas, chaves, celulares pareados e contas NÃO entram na cópia: continuam só onde estão, e voltar uma cópia não mexe neles.
"""
from __future__ import annotations

import json
import re
import sqlite3
import tempfile
import threading
import time
import zipfile
from pathlib import Path

import dados

# só o que está aqui entra. Arquivo novo com segredo nunca vai parar na cópia por esquecimento
ARQUIVOS = ("estado.json", "funcoes.json", "orcamento.json", "nucleo.json", "minhas_funcoes.json", "ligacoes.json", "batimento.md")
BANCOS = ("fila.db", "memoria.db")
DIARIAS, PEDIDAS = 7, 10            # quantas ficam de cada tipo
MAX_ARQ = 20 * 2**20
_trava = threading.Lock()


def _pasta() -> Path:
    return dados.PASTA / "copias"


def _codigo() -> Path:
    import extensoes
    return extensoes.CODIGO


def _banco_para(origem: Path, destino: Path) -> None:
    """Cópia certa de um banco em uso (o núcleo pode estar gravando nele neste instante)."""
    a, b = sqlite3.connect(origem, timeout=10), sqlite3.connect(destino, timeout=10)
    try:
        a.backup(b)
    finally:
        a.close()
        b.close()


def fazer(motivo: str = "diaria") -> dict:
    with _trava:
        _pasta().mkdir(parents=True, exist_ok=True)
        rot = re.sub(r"[^a-z0-9]+", "-", dados.sem_acento(motivo)).strip("-")[:40] or "copia"
        alvo = _pasta() / f"{time.strftime('%Y-%m-%d_%H%M%S')}_{rot}.zip"
        for i in range(2, 100):          # duas no mesmo segundo não passam uma por cima da outra
            if not alvo.exists():
                break
            alvo = alvo.with_name(f"{alvo.stem.rstrip('0123456789').rstrip('-')}-{i}.zip")
        tmp = alvo.with_suffix(".tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z, tempfile.TemporaryDirectory() as td:
            for n in ARQUIVOS:
                a = dados.PASTA / n
                if a.is_file():
                    if n == "estado.json":
                        json.loads(a.read_text(encoding="utf-8-sig"))      # estragado não vira cópia boa
                    z.write(a, n)
            if not (dados.PASTA / "estado.json").is_file():               # Jarvis novo, em que nada mudou ainda
                z.writestr("estado.json", json.dumps(dados.ler(), ensure_ascii=False, default=str))
            for n in BANCOS:
                if (dados.PASTA / n).is_file():
                    _banco_para(dados.PASTA / n, Path(td) / n)
                    z.write(Path(td) / n, n)
            for raiz, dentro in ((dados.PASTA / "minhas_funcoes", "minhas_funcoes"), (_codigo(), "codigo")):
                for a in raiz.rglob("*") if raiz.is_dir() else []:
                    if a.is_file() and not {"__pycache__", "tmp", ".caixa"} & set(a.relative_to(raiz).parts) and a.stat().st_size <= MAX_ARQ:
                        z.write(a, f"{dentro}/{a.relative_to(raiz).as_posix()}")
        tmp.replace(alvo)
        _limpar()
    return _ficha(alvo)


def _ficha(a: Path) -> dict:
    dia, hora, rot = (a.stem.split("_", 2) + ["", ""])[:3]
    return {"nome": a.name, "quando": f"{dia[8:10]}/{dia[5:7]} {hora[:2]}:{hora[2:4]}", "motivo": {"diaria": "do dia", "pedida-por-voce": "pedida por você"}.get(rot, rot.replace("-", " ")),
            "t": a.stat().st_mtime, "mb": round(a.stat().st_size / 2**20, 2)}


def _todas() -> list[Path]:
    return sorted(_pasta().glob("*.zip"), key=lambda a: a.name, reverse=True) if _pasta().is_dir() else []


def _limpar() -> None:
    diarias = [a for a in _todas() if a.stem.endswith("_diaria")]
    pedidas = [a for a in _todas() if not a.stem.endswith("_diaria")]
    for a in diarias[DIARIAS:] + pedidas[PEDIDAS:]:
        a.unlink(missing_ok=True)


def lista() -> list[dict]:
    return [_ficha(a) for a in _todas()]


def _achar(nome: str) -> Path:
    a = next((a for a in _todas() if a.name == nome), None)      # só nome que existe na pasta: nada de caminho vindo de fora
    if not a:
        raise ValueError("não achei essa cópia")
    return a


def voltar(nome: str) -> dict:
    alvo = _achar(nome)
    with zipfile.ZipFile(alvo) as z:
        ruim = z.testzip()
        nomes = set(z.namelist())
        if ruim or "estado.json" not in nomes:
            raise ValueError("essa cópia está estragada")
        json.loads(z.read("estado.json").decode("utf-8-sig"))
        antes = fazer("antes de voltar")
        with tempfile.TemporaryDirectory() as td:
            for n in BANCOS:
                if n in nomes:
                    z.extract(n, td)
                    _banco_para(Path(td) / n, dados.PASTA / n)      # entra no banco vivo, sem precisar fechar o Jarvis
        for n in ARQUIVOS:
            if n in nomes:
                _trocar(dados.PASTA / n, z.read(n))
        for n in nomes:
            for dentro, raiz in (("minhas_funcoes/", dados.PASTA / "minhas_funcoes"), ("codigo/", _codigo())):
                if n.startswith(dentro) and ".." not in n:
                    _trocar(raiz / n[len(dentro):], z.read(n))
    dados.esquecer_cache()
    return {"ok": True, "voltou": _ficha(alvo), "antes": antes["nome"]}


def _trocar(alvo: Path, conteudo: bytes) -> None:
    alvo.parent.mkdir(parents=True, exist_ok=True)
    tmp = alvo.with_name(alvo.name + ".volta")
    tmp.write_bytes(conteudo)
    for i in range(6):
        try:
            tmp.replace(alvo)
            return
        except PermissionError:          # o outro processo está lendo neste instante
            if i == 5:
                raise
            time.sleep(0.05)


def ultimo_bom(nome: str = "estado.json") -> dict | None:
    for a in _todas():
        try:
            with zipfile.ZipFile(a) as z:
                d = json.loads(z.read(nome).decode("utf-8-sig"))
            if isinstance(d, dict):
                return d
        except Exception:  # noqa: BLE001 — essa também está ruim: olha a anterior
            continue
    return None


def diaria() -> bool:
    """Uma por dia. O batimento do núcleo chama; se já tem a de hoje, não faz nada."""
    hoje = time.strftime("%Y-%m-%d")
    if any(a.name.startswith(hoje) and a.stem.endswith("_diaria") for a in _todas()) or not (dados.PASTA / "estado.json").is_file():
        return False
    fazer("diaria")
    return True

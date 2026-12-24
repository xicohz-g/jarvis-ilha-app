# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""O que o instalador chama: para o Jarvis que está aberto, traz os dados da instalação antiga e liga a nova com o Windows.

    python instalacao.py parar     antes de copiar os arquivos (atualização)
    python instalacao.py depois    no fim: traz os dados, cria a tarefa do Windows e abre
    python instalacao.py tirar     ao desinstalar (a pasta dos dados fica como está)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE), str(BASE / "jarvis")]        # as peças do Jarvis ficam na pasta jarvis/

import dados  # noqa: E402
import onde  # noqa: E402
import servico  # noqa: E402

_SEM = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def base_antiga() -> Path | None:
    """De onde o Windows abre o Jarvis hoje, lido da tarefa agendada."""
    r = subprocess.run(["schtasks", "/Query", "/TN", servico.NOME_TAREFA, "/XML"], capture_output=True, text=True, errors="ignore", **_SEM)
    m = re.search(r"<WorkingDirectory>([^<]+)</WorkingDirectory>", r.stdout or "")
    if r.returncode or not m:
        return None
    p = Path(m[1].replace("&amp;", "&"))
    return p if (p / "servico.py").is_file() else None


def _post(url: str, corpo: dict, token: str = "") -> None:
    try:
        urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(corpo).encode(), method="POST",
                               headers={"Content-Type": "application/json", "X-Jarvis-Token": token}), timeout=4).read()
    except OSError:
        pass


def _do_jarvis(linha: list[str], bases: list[Path]) -> bool:
    """Só o que é do Jarvis Ilha de uma dessas pastas: os três programas dele e o túnel do celular."""
    if linha and Path(linha[0].strip('"')) in [p / "bin" / "cloudflared.exe" for b in bases for p in (b, b / "dados", onde.achar(b))]:
        return True
    if not linha or not Path(linha[0].strip('"')).name.lower().startswith("python"):
        return False
    for x in linha[1:]:
        p = Path(x.strip('"'))
        if p.name in ("servico.py", "nucleo.py", "jarvis_ilha.py") and p.parent in bases:
            return True
    return False


def parar(espera: float = 6) -> None:
    import psutil
    bases = [b for b in (BASE, base_antiga()) if b]
    subprocess.run(["schtasks", "/End", "/TN", servico.NOME_TAREFA], capture_output=True, **_SEM)
    _post("http://127.0.0.1:8790/api/host", {"cmd": "sair"})
    for b in bases:
        try:
            _post(f"http://127.0.0.1:{servico.PORTA_NUCLEO}/desligar", {}, (onde.achar(b) / "nucleo.token").read_text(encoding="utf-8").strip())
        except OSError:
            pass
    fim = time.time() + espera
    while True:
        vivos = []
        for p in psutil.process_iter(["cmdline"]):
            if p.pid != psutil.Process().pid and _do_jarvis(p.info["cmdline"] or [], bases):
                vivos.append(p)
        if not vivos:
            return
        if time.time() > fim:
            for p in vivos:
                try:
                    p.kill()
                except psutil.Error:
                    pass
            return
        time.sleep(.4)


def trazer(velha: Path | None, nova: Path = BASE) -> bool:
    """Copia as funções, a conversa, os celulares pareados e a chave para a pasta escolhida. A pasta antiga fica como estava."""
    destino = onde.achar(nova)
    if (destino / "estado.json").exists():          # a pasta escolhida já tem dados: são eles que valem
        return False
    antes = [_antes(nova), nova / "dados"] + ([onde.achar(velha)] if velha else [])
    origem = next((p for p in antes if p and p != destino and (p / "estado.json").is_file()), None)
    if not origem:
        return False
    try:
        shutil.copytree(origem, destino, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("*.log", "bin", "tarefa-jarvis.xml", "raiz.txt", "*Cache*", "nucleo.token"))
    except shutil.Error:          # um arquivo preso por outro programa não pode parar a instalação; o resto já veio
        if not (destino / "estado.json").is_file():
            raise
    raiz = _raiz_antiga(origem, velha)
    if raiz:
        (destino / "raiz.txt").write_text(raiz, encoding="utf-8")
    return True


def trazer_funcoes(velha: Path | None, nova: Path = BASE) -> int:
    """As funções que a pessoa criou moram ao lado do programa: se ele mudou de pasta, elas vêm junto."""
    if not velha or velha == nova:
        return 0
    n = 0
    for arq in (velha / "minhas_funcoes").glob("*.py"):
        if not arq.name.startswith("_") and not (nova / "minhas_funcoes" / arq.name).exists():
            (nova / "minhas_funcoes").mkdir(exist_ok=True)
            shutil.copy2(arq, nova / "minhas_funcoes" / arq.name)
            n += 1
    return n


def _antes(base: Path) -> Path | None:
    """A pasta de dados que esta cópia usava antes de a pessoa escolher outra no instalador."""
    try:
        return Path((base / "onde-antes.txt").read_text(encoding="utf-8-sig").strip())
    except OSError:
        return None


def _raiz_antiga(origem: Path, velha: Path | None) -> str:
    """Onde está o Jarvis X, para quem já tinha um. Sem ele, fica vazio e o Jarvis Ilha segue sozinho."""
    try:
        return (origem / "raiz.txt").read_text(encoding="utf-8-sig").strip()
    except OSError:
        return str(next((c for c in (velha.parents if velha else [])
                         if (c / "jarvis-x/motor/config/api_keys.json").exists() and (c / "jarvis-x/nucleo/.venv").is_dir()), ""))


def depois() -> str:
    velha = base_antiga()
    parar()
    dados.PASTA.mkdir(parents=True, exist_ok=True)
    trouxe = trazer(velha)
    trazer_funcoes(velha)
    return ("Trouxe os seus dados. " if trouxe else "") + servico.instalar()


if __name__ == "__main__":
    qual = sys.argv[1] if len(sys.argv) > 1 else ""
    if qual == "parar":
        parar()
    elif qual == "depois":
        print(depois())
    elif qual == "tirar":
        velha = base_antiga()
        if velha in (None, BASE):          # se o Windows abre outra cópia, ela não é minha para tirar
            parar()
            print(servico.remover())

# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Onde ficam os dados da pessoa: uma pasta no PC dela, e só lá. Não existe servidor nem banco de dados do Jarvis.

Quem escolhe a pasta é o instalador, que grava o caminho em onde.txt, ao lado do programa.
Sem onde.txt (rodando pelo código, por exemplo) os dados ficam em dados/, dentro da pasta do Jarvis.
"""
from __future__ import annotations

import os
import platform
from pathlib import Path



def _sem_wmi(*_):
    raise OSError("não pergunto ao WMI")


# Com o PC pesado (logo que o Windows liga), a pergunta do Python ao WMI estoura o tempo e derruba o programa inteiro, sem erro no log.
# Sem ela, o platform responde a mesma coisa por outro caminho. Mora aqui porque todo programa do Jarvis passa por este arquivo primeiro.
platform._wmi_query = _sem_wmi

BASE = Path(__file__).resolve().parent.parent


def achar(base: Path = BASE) -> Path:
    """A pasta dos dados da cópia do Jarvis que está em `base`."""
    try:
        escolhida = (base / "onde.txt").read_text(encoding="utf-8-sig").strip()
    except OSError:
        escolhida = ""
    return Path(escolhida) if escolhida else base / "dados"


def sumiu(p: Path) -> bool:
    """A pasta está num disco que não está ligado agora (HD externo, pendrive)?"""
    return bool(p.drive) and not Path(p.anchor).exists()


DADOS = Path(os.environ["JARVIS_ILHA_DADOS"]) if os.environ.get("JARVIS_ILHA_DADOS") else achar()

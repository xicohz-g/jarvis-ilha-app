# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Supervisor do Jarvis: abre com o Windows e mantém o núcleo sempre ligado.

    pythonw servico.py              roda o supervisor (é o que o Windows abre no logon)
    python  servico.py instalar     cria a tarefa "Jarvis Ilha" no Agendador (logon + reinício automático) e liga
    python  servico.py remover      tira a tarefa e desliga o núcleo
    python  servico.py estado       mostra se está instalado e ligado
    pythonw servico.py --sem-ilha   supervisor sem abrir a ilha (quando a própria ilha pede para ligar o núcleo)

Por que Agendador e não "serviço do Windows": serviço roda na sessão 0, sem tela, microfone nem o login do
Claude Code do dono. A tarefa no logon roda como ele e o Windows religa se o supervisor cair.
"""
from __future__ import annotations

import getpass
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE), str(BASE / "jarvis")]        # as peças do Jarvis ficam na pasta jarvis/

import onde  # noqa: E402

NOME_TAREFA = "Jarvis Ilha"
PORTA_NUCLEO = 8795
PORTA_TRAVA = 8796          # só para garantir um supervisor por vez
ESPERAS = (2, 5, 15, 60)    # segundos antes de religar, crescendo a cada queda seguida
_CRIA = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)


def python_sem_janela() -> str:
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    return str(w if w.exists() else exe)


def nucleo_vivo(porta: int = PORTA_NUCLEO) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/saude", timeout=3) as r:
            return bool(json.loads(r.read()).get("ok"))
    except Exception:
        return False


def _anotar(tipo: str, texto: str) -> None:
    try:
        import registro
        registro.anotar(tipo, texto)
    except Exception:
        pass


def espera(quedas: int) -> int:
    return ESPERAS[min(max(quedas, 1), len(ESPERAS)) - 1]


class Supervisor:
    """Liga o núcleo e religa quando ele cai. `iniciar_filho` é trocável nos testes."""

    def __init__(self, iniciar_filho=None, vivo=None, dormir=time.sleep):
        self.iniciar_filho = iniciar_filho or self._iniciar_nucleo
        self.vivo = vivo or nucleo_vivo
        self.dormir = dormir
        self.quedas = 0
        self.religadas = 0
        self.filho = None

    @staticmethod
    def _iniciar_nucleo():
        return subprocess.Popen([python_sem_janela(), str(BASE / "nucleo.py")], cwd=str(BASE), creationflags=_CRIA,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def passo(self) -> None:
        """Uma volta do laço: se o núcleo morreu (ou travou), religa."""
        travado = False
        if self.filho is not None and self.filho.poll() is None:
            if self.vivo():
                self.quedas, self._sem_resposta = 0, 0
                return
            self._sem_resposta = getattr(self, "_sem_resposta", 0) + 1
            if self._sem_resposta < 3:
                return
            _anotar("nucleo_travado", "não responde há 3 voltas: religando")
            travado = True
            try:
                self.filho.kill()
            except Exception:
                pass
        if not travado and self.vivo():
            self.filho = None               # outro núcleo já está de pé (ex.: ligado à mão)
            return
        if self.filho is not None:
            self.quedas += 1
            _anotar("nucleo_caiu", f"código {self.filho.poll()}; religando em {espera(self.quedas)} s")
            self.dormir(espera(self.quedas))
        self.filho = self.iniciar_filho()
        self._sem_resposta = 0
        self.religadas += 1

    def rodar(self, voltas: int | None = None, intervalo: float = 5.0) -> None:
        n = 0
        while voltas is None or n < voltas:
            self.passo()
            n += 1
            self.dormir(intervalo)


def _abrir_ilha() -> None:
    subprocess.Popen([python_sem_janela(), str(BASE / "jarvis_ilha.py")], cwd=str(BASE), creationflags=_CRIA)


def rodar(com_ilha: bool = True) -> None:
    trava = socket.socket()
    try:
        trava.bind(("127.0.0.1", PORTA_TRAVA))
    except OSError:
        return  # já tem um supervisor
    _anotar("supervisor_ligado", f"pid {os.getpid()}")
    if com_ilha:
        _abrir_ilha()
    Supervisor().rodar()


# ---------------- Agendador de Tarefas ----------------
def xml_tarefa(usuario: str, python: str, script: str, pasta: str) -> str:
    def esc(s: str) -> str:
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Jarvis Ilha: mantém o núcleo do assistente sempre ligado.</Description></RegistrationInfo>
  <Triggers><LogonTrigger><Enabled>true</Enabled><UserId>{esc(usuario)}</UserId><Delay>PT20S</Delay></LogonTrigger></Triggers>
  <Principals><Principal id="Author"><UserId>{esc(usuario)}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd><RestartOnIdle>false</RestartOnIdle></IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
    <RestartOnFailure><Interval>PT1M</Interval><Count>999</Count></RestartOnFailure>
  </Settings>
  <Actions Context="Author"><Exec><Command>{esc(python)}</Command><Arguments>"{esc(script)}"</Arguments><WorkingDirectory>{esc(pasta)}</WorkingDirectory></Exec></Actions>
</Task>
"""


def _usuario() -> str:
    dom = os.environ.get("USERDOMAIN", "")
    return f"{dom}\\{getpass.getuser()}" if dom else getpass.getuser()


def instalar() -> str:
    xml = xml_tarefa(_usuario(), python_sem_janela(), str(BASE / "servico.py"), str(BASE))
    arq = onde.DADOS / "tarefa-jarvis.xml"
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(xml, encoding="utf-16")
    r = subprocess.run(["schtasks", "/Create", "/TN", NOME_TAREFA, "/XML", str(arq), "/F"], capture_output=True,
                       text=True)
    if r.returncode != 0:
        return "Não consegui criar a tarefa: " + (r.stderr or r.stdout).strip()
    subprocess.run(["schtasks", "/Run", "/TN", NOME_TAREFA], capture_output=True, text=True)
    return "Instalado: o Jarvis abre com o Windows e volta sozinho se cair."


def remover() -> str:
    r = subprocess.run(["schtasks", "/Delete", "/TN", NOME_TAREFA, "/F"], capture_output=True, text=True)
    try:
        import nucleo
        req = urllib.request.Request(f"http://127.0.0.1:{PORTA_NUCLEO}/desligar", data=b"{}", method="POST",
                                     headers={"X-Jarvis-Token": nucleo.token(), "Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3)
    except Exception:
        pass
    return "Removido." if r.returncode == 0 else (r.stderr or r.stdout).strip()


def estado() -> str:
    r = subprocess.run(["schtasks", "/Query", "/TN", NOME_TAREFA, "/FO", "LIST"], capture_output=True, text=True)
    inst = "instalado" if r.returncode == 0 else "não instalado"
    return f"Tarefa no Windows: {inst}. Núcleo: {'ligado' if nucleo_vivo() else 'desligado'}."


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "instalar":
        print(instalar())
    elif arg == "remover":
        print(remover())
    elif arg == "estado":
        print(estado())
    else:
        rodar(com_ilha=arg != "--sem-ilha")

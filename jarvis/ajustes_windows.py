# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""As configurações do Windows: abre a página certa, troca claro e escuro, e suspende, reinicia ou desliga (só com o sim).

    abrir("bluetooth")         -> a página do Bluetooth
    tema("escuro")             -> na hora
    energia("desligar")        -> daqui a 60 segundos, para dar tempo de cancelar
"""
from __future__ import annotations

import ctypes
import os
import subprocess

PAGINAS = {"wifi": ("network-wifi", "wi fi|wifi|rede sem fio"), "internet": ("network-status", "internet|rede|ethernet"),
           "bluetooth": ("bluetooth", "bluetooth|fone sem fio"), "som": ("sound", "som|audio|caixa de som|microfone"),
           "tela": ("display", "tela|monitor|resolucao|escala|hdr"), "luz_noturna": ("nightlight", "luz noturna|noturn"),
           "energia": ("powersleep", "energia|bateria|suspens"), "notificacoes": ("notifications", "notifica|nao perturbe|foco"),
           "aplicativos": ("appsfeatures", "aplicativo|programas instalados|desinstalar"), "inicializacao": ("startupapps", "inicializa|iniciar com o windows"),
           "atualizacao": ("windowsupdate", "atualiza|windows update"), "armazenamento": ("storagesense", "armazenamento|disco|espaco"),
           "mouse": ("mousetouchpad", "mouse|touchpad"), "teclado": ("typing", "teclado|digita"), "idioma": ("regionlanguage", "idioma|regiao|lingua"),
           "data": ("dateandtime", "data|hora|relogio"), "fundo": ("personalization-background", "fundo|papel de parede|wallpaper"),
           "cores": ("colors", "cores|tema"), "impressora": ("printers", "impressora|scanner"), "privacidade": ("privacy", "privacidade|permiss"),
           "vpn": ("network-vpn", "vpn"), "contas": ("yourinfo", "conta|usuario"), "sobre": ("about", "sobre|especifica|versao do windows")}
ABRIR = lambda alvo: os.startfile(alvo)          # noqa: E731 — os testes trocam
RODAR = lambda args: subprocess.run(args, capture_output=True, text=True, creationflags=0x08000000).returncode       # noqa: E731
_FEITO = {"desligar": "O PC desliga em 60 segundos. Para cancelar, é só dizer “cancela o desligamento”.",
          "reiniciar": "O PC reinicia em 60 segundos. Para cancelar, é só dizer “cancela o desligamento”."}


def abrir(qual: str) -> str:
    from rapido import limpo
    q = limpo(qual)
    for nome, (pagina, palavras) in PAGINAS.items():
        if q == nome or any(p in q for p in palavras.split("|")):
            ABRIR("ms-settings:" + pagina)
            return f"Abri as configurações de {nome.replace('_', ' ')}."
    ABRIR("ms-settings:")
    return "Abri as Configurações do Windows."


def tema(qual: str) -> str:
    import winreg
    claro = "claro" in (qual or "").lower()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", 0, winreg.KEY_SET_VALUE) as k:
        for n in ("AppsUseLightTheme", "SystemUsesLightTheme"):
            winreg.SetValueEx(k, n, 0, winreg.REG_DWORD, int(claro))
    ctypes.windll.user32.SendNotifyMessageW(0xFFFF, 0x001A, 0, "ImmersiveColorSet")
    return "Windows no tema claro." if claro else "Windows no tema escuro."


def energia(qual: str, confirmado: bool = False) -> str:
    q = (qual or "").lower().strip()
    if q in ("cancelar", "cancela"):
        return "Cancelei: o PC continua ligado." if RODAR(["shutdown", "/a"]) == 0 else "Não tinha nada marcado para desligar."
    if q not in ("desligar", "reiniciar", "suspender"):
        raise ValueError("só sei desligar, reiniciar, suspender ou cancelar")
    if not confirmado:
        raise PermissionError(f"{q} o PC precisa do sim do dono")
    if q == "suspender":
        RODAR(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        return "Suspendendo o PC."
    if RODAR(["shutdown", "/s" if q == "desligar" else "/r", "/t", "60"]) != 0:
        raise RuntimeError("o Windows não aceitou; talvez já tenha um desligamento marcado")
    return _FEITO[q]

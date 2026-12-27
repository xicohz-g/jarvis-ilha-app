"""Junta a tela animada com o instalador do Inno num .exe só.

    python montar.py ilha --icone icone.ico --saida Instalar.exe [--carga carga.exe] [--versao 3.2] [--tamanho "1,1 GB"]
"""
import argparse
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

AUTOR = {"ilha": "Criado por Gabriel Yamashita. Venda proibida.", "free": "Versão de Gabriel Yamashita, a partir do MARK, de FatihMakes. Venda proibida."}
AQUI = Path(__file__).resolve().parent
NET = Path(os.environ["WINDIR"]) / "Microsoft.NET" / "Framework64" / "v4.0.30319"

p = argparse.ArgumentParser()
p.add_argument("qual", choices=["ilha", "free"])
p.add_argument("--icone", required=True)
p.add_argument("--saida", required=True)
p.add_argument("--carga")
p.add_argument("--versao", default="1.0")
p.add_argument("--tamanho", default="1,1 GB")
a = p.parse_args()
with tempfile.TemporaryDirectory() as tmp:
    cfg = Path(tmp) / "Cfg.cs"
    cfg.write_text(f'static partial class Cfg {{ public const string Versao = "{a.versao}", VersaoWin = "{".".join((a.versao.split(".") + ["0"] * 3)[:4])}", Tamanho = "{a.tamanho}", Autor = "{AUTOR[a.qual]}"; }}', encoding="utf-8")
    tela = Path(tmp) / "tela.exe"
    cmd = [NET / "csc.exe", "/nologo", "/target:winexe", "/optimize+", "/platform:x64", "/codepage:65001", f"/out:{tela}", f"/win32icon:{a.icone}",
           f"/win32manifest:{AQUI / 'app.manifest'}", f"/resource:{a.icone},icone.ico"]
    cmd += [f"/r:{NET / 'WPF' / (d + '.dll')}" for d in ("WindowsBase", "PresentationCore", "PresentationFramework")] + [f"/r:{NET / 'System.Xaml.dll'}"]
    if a.qual == "free":
        cmd += ["/define:FREE", f"/resource:{AQUI / 'rosto.bin'},rosto.bin"]
    r = subprocess.run([str(c) for c in cmd] + [str(f) for f in sorted(AQUI.glob("*.cs"))] + [str(cfg)], capture_output=True)
    if r.returncode:
        raise SystemExit(r.stdout.decode("cp850", "replace"))
    with open(a.saida, "wb") as s:
        with open(tela, "rb") as f:
            shutil.copyfileobj(f, s)
        if a.carga:
            with open(a.carga, "rb") as f:
                shutil.copyfileobj(f, s, 1 << 20)
            s.write(struct.pack("<q", os.path.getsize(a.carga)) + b"JARVIS01")
print(a.saida, os.path.getsize(a.saida))

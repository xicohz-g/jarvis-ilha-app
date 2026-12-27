# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Os arquivos da pessoa: procurar pelo que está escrito dentro, criar, trocar o nome, arrumar uma pasta e desfazer.

    buscar_dentro("contrato do aluguel")   -> os arquivos em que isso está escrito, com o trecho
    organizar("Downloads", "tipo")         -> cada coisa na sua pasta; nada é apagado nem trocado por cima
    desfazer()                             -> volta a última arrumação, mudança de lugar ou de nome
    texto_de(Path)                         -> o que está escrito em Word, Excel, PowerPoint, PDF e texto

Tudo aqui no PC, sem IA. Só mexe onde maos._livre deixa.
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import threading
import time
import zipfile
from pathlib import Path

import maos
import onde

PASTA = onde.DADOS
_trava = threading.Lock()
_ESCRITO = {".txt", ".md", ".csv", ".tsv", ".json", ".html", ".htm", ".xml", ".log", ".rtf", ".srt", ".py", ".js", ".ts", ".css"}
_OFFICE = {".docx": r"word/(document|header\d*|footer\d*|footnotes)\.xml", ".xlsx": r"xl/(sharedStrings|worksheets/sheet\d+)\.xml",
           ".pptx": r"ppt/slides/slide\d+\.xml", ".odt": r"content\.xml", ".ods": r"content\.xml"}
TIPOS = {"Imagens": ".jpg .jpeg .png .gif .webp .bmp .svg .heic .psd .ico", "Vídeos": ".mp4 .mkv .mov .avi .webm .wmv .m4v",
         "Músicas e áudios": ".mp3 .wav .ogg .m4a .flac .aac .opus", "Documentos": ".pdf .doc .docx .odt .txt .rtf .md .epub",
         "Planilhas": ".xls .xlsx .csv .ods .tsv", "Apresentações": ".ppt .pptx .odp", "Compactados": ".zip .rar .7z .tar .gz",
         "Instaladores": ".exe .msi .apk .iso .msix", "Código": ".py .js .ts .html .css .json .java .kt .c .cpp .cs .php .sql"}
_DE_EXT = {e: n for n, es in TIPOS.items() for e in es.split()}
_PROGRAMA = {".exe", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".msi", ".scr", ".reg", ".hta", ".wsf", ".lnk", ".url", ".com", ".pif", ".jse", ".vbe", ".psm1"}
_NAO_ARRUMA = {".lnk", ".url", ".ini", ".tmp", ".crdownload", ".part"}


# ---------------- ler ----------------
def texto_de(p: Path, maximo: int = 200_000) -> str:
    """Só o texto. O que não dá para ler devolve vazio."""
    ext = p.suffix.lower()
    try:
        if ext in _OFFICE:
            out, n = [], 0
            with zipfile.ZipFile(p) as z:
                for i in z.infolist():
                    if re.fullmatch(_OFFICE[ext], i.filename) and i.file_size < 30 * 2**20 and n < maximo:
                        with z.open(i) as f:                  # leio só até um tamanho: arquivo-bomba não enche a memória
                            x = f.read(8 * 2**20).decode("utf-8", errors="replace")
                        x = re.sub(r"</(w:p|a:p|text:p|row|si|w:tr)>|<w:br/>|<w:tab/>", "\n", x)
                        t = re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x)))
                        out.append(re.sub(r"\s*\n\s*", "\n", t).strip())
                        n += len(out[-1])
            return "\n".join(out)[:maximo]
        if ext == ".pdf":
            from pypdf import PdfReader
            t, r = "", PdfReader(str(p))
            for pg in r.pages[:60]:
                t += (pg.extract_text() or "") + "\n"
                if len(t) > maximo:
                    break
            return t[:maximo]
        if ext in _ESCRITO:
            with p.open("rb") as f:
                b = f.read(maximo * 2)
            t = b.decode("utf-8-sig", errors="replace")
            return (re.sub(r"<[^>]+>", " ", t) if ext in (".html", ".htm") else t)[:maximo]
    except Exception:  # noqa: BLE001 — arquivo quebrado ou com senha: não é este
        pass
    return ""


def buscar_dentro(termo: str, pastas: list[Path] | None = None, limite: int = 8, segundos: float = 12) -> list[dict]:
    """Os arquivos dele em que todas as palavras aparecem, os mais novos primeiro."""
    palavras = [w for w in re.findall(r"\w+", maos._sem_acento(termo)) if len(w) > 2 or w.isdigit()]
    if not palavras:
        raise ValueError("faltou o que procurar")
    fim, cand = time.time() + segundos, []
    for base in pastas or maos._pastas_dono():
        for raiz, dirs, arqs in os.walk(base):
            if time.time() > fim - segundos * .6:
                break
            dirs[:] = [d for d in dirs if d.lower() not in maos._PULAR and not d.startswith(".")]
            for n in arqs:
                e = os.path.splitext(n)[1].lower()
                if e in _OFFICE or e == ".pdf" or e in _ESCRITO:
                    p = os.path.join(raiz, n)
                    try:
                        s = os.stat(p)
                    except OSError:
                        continue
                    if 0 < s.st_size < 25 * 2**20:
                        cand.append((e in (".js", ".css", ".json", ".log", ".py", ".ts"), -s.st_mtime, p))     # código por último
    achados = []
    for _, _, p in sorted(cand):
        if time.time() > fim or len(achados) >= limite:
            break
        t = texto_de(Path(p))
        plano = maos._sem_acento(t)
        if all(w in plano for w in palavras):
            i = plano.find(max(palavras, key=len))
            achados.append({"arquivo": p, "trecho": " ".join(t[max(0, i - 80):i + 160].split())})
    return achados


# ---------------- desfazer ----------------
def _arq() -> Path:
    return PASTA / "arquivos_mexidos.json"


def _ler() -> list[dict]:
    try:
        return json.loads(_arq().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def anotar(o_que: str, pares: list[tuple[str, str]], pastas: list[str] | None = None) -> None:
    """Guarda de onde cada coisa saiu, para dar para voltar."""
    if not pares:
        return
    with _trava:
        l = (_ler() + [{"t": time.time(), "o_que": o_que, "pares": [[str(a), str(b)] for a, b in pares], "pastas": pastas or []}])[-20:]
        PASTA.mkdir(parents=True, exist_ok=True)
        tmp = _arq().with_suffix(".tmp")
        tmp.write_text(json.dumps(l, ensure_ascii=False), encoding="utf-8")
        tmp.replace(_arq())


def desfazer() -> str:
    with _trava:
        l = _ler()
        if not l:
            return "Não tenho nenhuma mudança de arquivo para desfazer."
        u, ok, nao = l.pop(), 0, []
        for de, para in reversed(u["pares"]):
            if os.path.exists(para) and not os.path.exists(de):
                Path(de).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(para, de)
                ok += 1
            else:
                nao.append(Path(para).name)
        for p in sorted(u.get("pastas") or [], key=len, reverse=True):
            try:
                os.rmdir(p)              # só some se ficou vazia
            except OSError:
                pass
        _arq().write_text(json.dumps(l, ensure_ascii=False), encoding="utf-8")
    return f"Desfiz: {u['o_que']}. {ok} de volta no lugar" + (f"; {len(nao)} já tinham mudado ({', '.join(nao[:3])})" if nao else "") + "."


# ---------------- mexer ----------------
def criar(caminho: str, texto: str = "") -> str:
    p = maos._livre(caminho)
    if not p.suffix:
        p = p.with_suffix(".txt")
    if p.suffix.lower() in _PROGRAMA:
        raise PermissionError("programa eu não crio assim; peça como trabalho")
    if p.suffix.lower() not in _ESCRITO:
        raise ValueError(f"direto eu só crio arquivo de texto; {p.suffix} vai como trabalho para o Claude Code")
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("x", encoding="utf-8") as f:            # "x": se já existe, dá erro em vez de passar por cima
        f.write(texto)
    return f"Criei {p}"


def renomear(alvo: str, novo: str) -> str:
    p = maos._um(alvo)
    novo = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(novo or "")).strip(" .")
    if not novo:
        raise ValueError("faltou o nome novo")
    if p.is_file() and not Path(novo).suffix:
        novo += p.suffix
    if p.is_file() and Path(novo).suffix.lower() in _PROGRAMA and p.suffix.lower() != Path(novo).suffix.lower():
        raise PermissionError("não transformo arquivo em programa")
    d = maos._livre(str(p.with_name(novo)))
    if d.exists() and str(d).lower() != str(p).lower():
        raise FileExistsError(f"já existe {d.name} lá")
    p.rename(d)
    anotar(f"o nome de {p.name}", [(str(p), str(d))])
    return f"{p.name} agora se chama {d.name}."


def _pasta(alvo: str) -> Path:
    nomes = {"area de trabalho": "Desktop", "desktop": "Desktop", "downloads": "Downloads", "documentos": "Documents", "imagens": "Pictures",
             "fotos": "Pictures", "videos": "Videos", "musicas": "Music"}
    n = nomes.get(re.sub(r"^(a|o|as|os|minha|meus|meu|pasta( de)?)\s+", "", maos._sem_acento(alvo).strip()))
    p = maos._livre(str(Path.home() / n)) if n else maos._um(alvo)
    if not p.is_dir():
        raise ValueError(f"{p.name} não é uma pasta")
    return p


def plano(alvo: str, como: str = "tipo") -> tuple[Path, list[tuple[Path, Path]]]:
    """O que iria para onde. Só os arquivos soltos: pastas, atalhos e o que está baixando ficam quietos."""
    p, ps, usados = _pasta(alvo), [], set()
    for a in sorted(p.iterdir()):
        try:
            if not a.is_file() or a.name.startswith((".", "~$")) or a.suffix.lower() in _NAO_ARRUMA or os.stat(a).st_file_attributes & 6:
                continue
            onde_ = time.strftime("%Y-%m", time.localtime(a.stat().st_mtime)) if "m" == como[:1] or "data" in como else _DE_EXT.get(a.suffix.lower(), "Outros")
        except OSError:
            continue
        d, i = p / onde_ / a.name, 2
        while d.exists() or str(d).lower() in usados:
            d, i = p / onde_ / f"{a.stem} ({i}){a.suffix}", i + 1
        usados.add(str(d).lower())
        ps.append((a, d))
    return p, ps


def resumo_plano(alvo: str, como: str = "tipo") -> tuple[str, str]:
    p, ps = plano(alvo, como)
    if not ps:
        raise ValueError(f"{p.name} já está arrumada: não tem arquivo solto")
    conta: dict[str, int] = {}
    for _, d in ps:
        conta[d.parent.name] = conta.get(d.parent.name, 0) + 1
    return str(p), f"{len(ps)} arquivos: " + ", ".join(f"{n} em {k}" for k, n in sorted(conta.items(), key=lambda x: -x[1])) + ". Dá para desfazer."


def organizar(alvo: str, como: str = "tipo") -> str:
    p, ps = plano(alvo, como)
    novas = sorted({str(d.parent) for _, d in ps if not d.parent.exists()})
    feitos, presos = [], 0
    for a, d in ps:
        try:
            d.parent.mkdir(exist_ok=True)
            shutil.move(str(a), str(d))
            feitos.append((str(a), str(d)))
        except OSError:                    # aberto em outro programa: fica onde está
            presos += 1
    anotar(f"a arrumação de {p.name}", feitos, novas)
    if not feitos:
        return f"{p.name} já estava arrumada."
    return f"Arrumei {len(feitos)} arquivos de {p.name} em {len({Path(d).parent for _, d in feitos})} pastas" + (f"; {presos} estavam em uso e ficaram" if presos else "") + ". Se não gostou, é só pedir para desfazer."

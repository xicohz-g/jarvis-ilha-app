# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Word, planilha e PDF sem instalar nada: o .docx e o .xlsx são montados aqui, e o PDF sai do Chrome que já está no PC.

    documentos.word(Path("proposta.docx"), "# Título\\n- item\\n| a | b |")
    documentos.planilha(Path("gastos.xlsx"), "Mês | Valor\\nJan | 100\\nTotal | =SUM(B2:B2)")
    documentos.pdf(Path("proposta.html"), Path("proposta.pdf"))
"""
from __future__ import annotations

import re
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

_CAB = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PAC = "http://schemas.openxmlformats.org/package/2006"
_RUIM = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _x(t: str) -> str:
    return escape(_RUIM.sub("", t))


def _gravar(arq: Path, partes: dict[str, str]) -> None:
    arq.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(arq, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, corpo in partes.items():
            z.writestr(nome, _CAB + corpo)


def _tipos(pares: list[tuple[str, str]]) -> str:
    return (f'<Types xmlns="{_PAC}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            + "".join(f'<Override PartName="{p}" ContentType="application/vnd.openxmlformats-officedocument.{t}+xml"/>' for p, t in pares) + "</Types>")


def _rels(pares: list[tuple[str, str]]) -> str:
    return (f'<Relationships xmlns="{_PAC}/relationships">'
            + "".join(f'<Relationship Id="rId{i}" Type="{_REL}/{t}" Target="{a}"/>' for i, (t, a) in enumerate(pares, 1)) + "</Relationships>")


def _celulas(linha: str) -> list[str]:
    return [c.strip() for c in linha.strip().strip("|").split("|")]


def _risco(linha: str) -> bool:
    """A linha |---|---| do Markdown, que não é dado."""
    return bool(re.fullmatch(r"[\s|:-]*-[\s|:-]*", linha))


# ---------------- Word ----------------
def _trechos(t: str, negrito: bool = False) -> str:
    out = []
    for i, p in enumerate(re.split(r"\*\*(.+?)\*\*", t)):
        if p:
            b = "<w:rPr><w:b/></w:rPr>" if negrito or i % 2 else ""
            out.append(f'<w:r>{b}<w:t xml:space="preserve">{_x(p)}</w:t></w:r>')
    return "".join(out)


def _paragrafo(t: str, estilo: str = "", negrito: bool = False) -> str:
    return f'<w:p>{f"<w:pPr><w:pStyle w:val={chr(34)}{estilo}{chr(34)}/></w:pPr>" if estilo else ""}{_trechos(t, negrito)}</w:p>'


def _tabela(linhas: list[list[str]]) -> str:
    n = max(len(l) for l in linhas)
    borda = "".join(f'<w:{b} w:val="single" w:sz="4" w:color="BFBFBF"/>' for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
    corpo = "".join("<w:tr>" + "".join(f'<w:tc><w:tcPr><w:tcW w:w="{9000 // n}" w:type="dxa"/></w:tcPr>{_paragrafo(c, negrito=not i)}</w:tc>'
                                       for c in l + [""] * (n - len(l))) + "</w:tr>" for i, l in enumerate(linhas))
    return (f'<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>{borda}</w:tblBorders></w:tblPr>'
            f'<w:tblGrid>{f"<w:gridCol w:w={chr(34)}{9000 // n}{chr(34)}/>" * n}</w:tblGrid>{corpo}</w:tbl><w:p/>')


def word(arq: Path, texto: str) -> None:
    """Entende # títulos, listas com - ou 1., **negrito** e tabelas com |."""
    corpo, tab = [], []
    for l in (texto or "").splitlines() + [""]:
        s = l.strip()
        if s.startswith("|") or (tab and "|" in s):
            if not _risco(s):
                tab.append(_celulas(s))
            continue
        if tab:
            corpo.append(_tabela(tab))
            tab = []
        if not s:
            continue
        m = re.match(r"(#{1,3})\s+(.*)", s)
        if m:
            corpo.append(_paragrafo(m[2], f"Titulo{len(m[1])}"))
        elif re.match(r"[-*•]\s+", s):
            corpo.append(_paragrafo("•  " + re.sub(r"^[-*•]\s+", "", s), "Item"))
        elif re.match(r"\d+[.)]\s+", s):
            corpo.append(_paragrafo(s, "Item"))
        else:
            corpo.append(_paragrafo(s))
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'

    def estilo(i, nome, ppr, rpr):
        return f'<w:style w:type="paragraph" w:styleId="{i}"><w:name w:val="{nome}"/><w:basedOn w:val="Normal"/><w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>'
    estilos = (f'<w:styles {w}><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:spacing w:after="140" w:line="288" '
               'w:lineRule="auto"/></w:pPr><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/></w:rPr></w:style>'
               + "".join(estilo(f"Titulo{n}", f"heading {n}", f'<w:keepNext/><w:spacing w:before="{280 - n * 40}" w:after="100"/><w:outlineLvl w:val="{n - 1}"/>',
                                f'<w:b/><w:sz w:val="{44 - n * 8}"/>') for n in (1, 2, 3))
               + estilo("Item", "Item", '<w:spacing w:after="60"/><w:ind w:left="420" w:hanging="240"/>', "") + "</w:styles>")
    _gravar(arq, {
        "[Content_Types].xml": _tipos([("/word/document.xml", "wordprocessingml.document.main"), ("/word/styles.xml", "wordprocessingml.styles")]),
        "_rels/.rels": _rels([("officeDocument", "word/document.xml")]), "word/_rels/document.xml.rels": _rels([("styles", "styles.xml")]), "word/styles.xml": estilos,
        "word/document.xml": f'<w:document {w}><w:body>{"".join(corpo) or "<w:p/>"}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1300" w:right="1300" '
                             'w:bottom="1300" w:left="1300" w:header="700" w:footer="700" w:gutter="0"/></w:sectPr></w:body></w:document>'})


# ---------------- planilha ----------------
def _coluna(i: int) -> str:
    s = ""
    while i >= 0:
        s, i = chr(65 + i % 26) + s, i // 26 - 1
    return s


def _numero(c: str) -> str:
    """'1.234,50' e '1234.5' viram número; telefone, data e CEP continuam texto."""
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?|-?\d+,\d+", c):
        return c.replace(".", "").replace(",", ".")
    return c if re.fullmatch(r"-?(0|[1-9]\d{0,14})(\.\d+)?", c) else ""


def planilha(arq: Path, texto: str) -> None:
    """Uma linha por linha, colunas separadas por | (a primeira é o cabeçalho). Começou com =, é fórmula (em inglês, separada por vírgula)."""
    linhas = [_celulas(l) for l in (texto or "").splitlines() if l.strip() and not _risco(l)]
    if not linhas:
        raise ValueError("a planilha veio vazia")
    larg = [min(60, max(len(l[i]) if i < len(l) and not l[i].startswith("=") else 8 for l in linhas) + 3) for i in range(max(map(len, linhas)))]
    corpo = []
    for r, l in enumerate(linhas, 1):
        cs = []
        for i, c in enumerate(l):
            onde, est = f"{_coluna(i)}{r}", ' s="1"' if r == 1 else ""
            if c.startswith("=") and len(c) > 1:
                cs.append(f'<c r="{onde}"{est}><f>{_x(c[1:])}</f></c>')
            elif _numero(c) and r > 1:
                cs.append(f'<c r="{onde}"{est}><v>{_numero(c)}</v></c>')
            elif c:
                cs.append(f'<c r="{onde}"{est} t="inlineStr"><is><t xml:space="preserve">{_x(c)}</t></is></c>')
        corpo.append(f'<row r="{r}">{"".join(cs)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    _gravar(arq, {
        "[Content_Types].xml": _tipos([("/xl/workbook.xml", "spreadsheetml.sheet.main"), ("/xl/worksheets/sheet1.xml", "spreadsheetml.worksheet"),
                                       ("/xl/styles.xml", "spreadsheetml.styles")]),
        "_rels/.rels": _rels([("officeDocument", "xl/workbook.xml")]),
        "xl/_rels/workbook.xml.rels": _rels([("worksheet", "worksheets/sheet1.xml"), ("styles", "styles.xml")]),
        "xl/workbook.xml": f'<workbook {ns} xmlns:r="{_REL}"><sheets><sheet name="Planilha" sheetId="1" r:id="rId1"/></sheets><calcPr fullCalcOnLoad="1"/></workbook>',
        "xl/styles.xml": f'<styleSheet {ns}><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
                         '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid">'
                         '<fgColor rgb="FFE8EEF7"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
                         '<cellXfs count="2"><xf xfId="0"/><xf fontId="1" fillId="2" applyFont="1" applyFill="1" xfId="0"/></cellXfs></styleSheet>',
        "xl/worksheets/sheet1.xml": f'<worksheet {ns}><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView>'
                                    f'</sheetViews><cols>{"".join(f"<col min={chr(34)}{i}{chr(34)} max={chr(34)}{i}{chr(34)} width={chr(34)}{w}{chr(34)} customWidth={chr(34)}1{chr(34)}/>" for i, w in enumerate(larg, 1))}</cols>'
                                    f'<sheetData>{"".join(corpo)}</sheetData></worksheet>'})


# ---------------- PDF ----------------
def pdf(origem: Path, destino: Path) -> None:
    import navegador
    exe = navegador._chrome()
    if not exe:
        raise RuntimeError("preciso do Chrome ou do Edge para fazer o PDF")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer", f"--user-data-dir={perfil}",
                        f"--print-to-pdf={destino}", origem.resolve().as_uri()], capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if not destino.is_file() or destino.stat().st_size < 500:
        raise RuntimeError("o PDF não saiu")

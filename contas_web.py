# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Google Drive e Outlook pelo navegador do Jarvis: a pessoa entra na conta uma vez e pronto.

Não precisa criar chave nem aplicativo em site nenhum. A senha é digitada pela pessoa, no Chrome, no site da empresa;
o Jarvis só usa a sessão que fica guardada no perfil dele (dados/navegador).

    entrar("drive")                  abre o Chrome para ela entrar; quando fecha, confere sozinho
    drive_buscar("contrato")         nomes e endereços dos arquivos
    drive_ler("contrato")            o texto de um Documento ou Planilha Google
    outlook_novos() / outlook_mandar(para, assunto, texto)
"""
from __future__ import annotations

import re
import threading
import urllib.parse

import contas
from navegador import nav

SITES = {"drive": ("Google Drive", "https://drive.google.com/drive/my-drive"),
         "outlook": ("Outlook", "https://outlook.live.com/mail/0/")}
OUTLOOK = ("https://outlook.live.com/mail/0/", "https://outlook.office.com/mail/")     # conta pessoal, depois a do trabalho
AVISAR = lambda nome, ok, erro="": None        # o servidor troca: conta para a tela se deu certo
_esperando: set[str] = set()


def esperando(nome: str) -> bool:
    return nome in _esperando


def entrar(nome: str) -> str:
    """Abre o Chrome do Jarvis naquele site. Quando a pessoa fecha a janela, confere se entrou."""
    if nome in _esperando:
        return "A janela já está aberta. Entre na conta e feche a janela."
    nav.entrar(SITES[nome][1])
    _esperando.add(nome)

    def esperar():
        try:
            nav._manual.wait()
            ok = conferir(nome)
            AVISAR(nome, ok, "" if ok else "você não chegou a entrar na conta")
        except Exception as e:  # noqa: BLE001
            AVISAR(nome, False, str(e)[:160])
        finally:
            _esperando.discard(nome)
    threading.Thread(target=esperar, daemon=True, name="conta-web").start()
    return "Abri uma janela. Entre na sua conta e feche a janela: eu confiro sozinho."


def conferir(nome: str) -> bool:
    try:
        with nav.trabalho("conta-" + nome):
            nav.fazer(_abrir_drive if nome == "drive" else _abrir_outlook, 90)
    except NaoEntrou:
        contas.remover(nome)
        return False
    if not contas.ligada(nome):
        contas.salvar(nome, {})
    return True


class NaoEntrou(RuntimeError):
    pass


def _precisa(nome: str) -> None:
    if not contas.ligada(nome):
        raise RuntimeError(f"o {SITES[nome][0]} não está ligado (Configurações, Conexões)")


# ───────────── Drive ─────────────
_LINHAS = """() => { const vi = new Set(), out = [];
  for (const e of document.querySelectorAll('[role=row][data-id], [role=gridcell][data-id], [role=option][data-id]')) {
    const id = e.dataset.id; if (!id || id.length < 15 || vi.has(id)) continue;
    const nome = (e.innerText || '').trim().split('\\n')[0]; if (!nome) continue;
    vi.add(id);
    const dica = [...e.querySelectorAll('[data-tooltip],[aria-label]')].map(x => x.dataset.tooltip || x.getAttribute('aria-label')).find(x => x && x.startsWith(nome)) || '';
    out.push({ id, nome, tipo: dica.slice(nome.length).trim() });
  } return out.slice(0, 15); }"""


def _abrir_drive(n, url: str = SITES["drive"][1]):
    pg = n.pagina()
    pg.goto(url, wait_until="domcontentloaded", timeout=45_000)
    if "drive.google.com/drive" not in pg.url:
        raise NaoEntrou("o login do Google venceu: entre de novo em Configurações, Conexões")
    return pg


def _listar(n, termo: str) -> list[dict]:
    pg = _abrir_drive(n, "https://drive.google.com/drive/search?q=" + urllib.parse.quote(termo) if termo
                      else "https://drive.google.com/drive/recent")
    for _ in range(20):
        achados = pg.evaluate(_LINHAS)
        if achados:
            return achados
        pg.wait_for_timeout(500)
    return []


def drive_buscar(termo: str = "") -> str:
    _precisa("drive")
    with nav.trabalho("conta-drive"):
        fs = nav.fazer(lambda n: _listar(n, termo.strip()), 90)
    if not fs:
        return f"Nada no Drive com “{termo}”."
    return "No Drive:\n" + "\n".join(f"- {f['nome']} ({f['tipo'] or 'arquivo'}): https://drive.google.com/open?id={f['id']}" for f in fs)


def _exportar(n, fid: str) -> str:
    """O texto do arquivo, se for um Documento ou uma Planilha do Google."""
    for tipo, fim in (("document", "txt"), ("spreadsheets", "csv"), ("presentation", "txt")):
        cam = "export/txt" if tipo == "presentation" else f"export?format={fim}"
        r = n.pagina().context.request.get(f"https://docs.google.com/{tipo}/d/{urllib.parse.quote(fid)}/{cam}", timeout=30_000)
        if r.ok and r.headers.get("content-type", "").startswith("text/") and "html" not in r.headers["content-type"]:
            return r.text().lstrip("\ufeff")
    return ""


def drive_ler(termo: str) -> str:
    _precisa("drive")

    def ir(n):
        fs = _listar(n, termo.strip())
        return fs, _exportar(n, fs[0]["id"]) if fs else ""
    with nav.trabalho("conta-drive"):
        fs, txt = nav.fazer(ir, 120)
    if not fs:
        return f"Nada no Drive com “{termo}”."
    outros = ", ".join(f["nome"] for f in fs[1:6])
    base = f"{fs[0]['nome']} (https://drive.google.com/open?id={fs[0]['id']})\n"
    return base + (txt[:9000] if txt else "Só leio Documentos, Planilhas e Apresentações do Google; este é de outro tipo.") \
        + (f"\n\nOutros achados: {outros}" if outros else "")


# ───────────── Outlook ─────────────
def _abrir_outlook(n, resto: str = ""):
    pg = n.pagina()
    for base in OUTLOOK:
        pg.goto(base + resto, wait_until="domcontentloaded", timeout=45_000)
        pg.wait_for_timeout(1500)
        host = urllib.parse.urlparse(pg.url).hostname or ""
        if host.startswith("outlook.") and "/mail" in pg.url:
            return pg
    raise NaoEntrou("o login do Outlook venceu: entre de novo em Configurações, Conexões")


# cada mensagem da lista traz, no nome acessível, se é nova, quem mandou, assunto, hora e começo do texto
_MENSAGENS = """() => [...document.querySelectorAll('[role=listbox] [role=option][aria-label], [data-convid][aria-label]')]
  .map(e => e.getAttribute('aria-label').trim()).filter(Boolean).slice(0, 20)"""
_NOVA = re.compile(r"^(n[ãa]o lid[ao]s?|unread)\b", re.I)


def outlook_novos() -> str:
    _precisa("outlook")

    def ir(n):
        pg = _abrir_outlook(n)
        for _ in range(30):
            ms = pg.evaluate(_MENSAGENS)
            if ms:
                return ms
            pg.wait_for_timeout(500)
        return []
    with nav.trabalho("conta-outlook"):
        ms = nav.fazer(ir, 120)
    novas = [_NOVA.sub("", m).strip(" ,.") for m in ms if _NOVA.search(m)]
    if not ms:
        return "Abri o Outlook, mas não consegui ler a lista de e-mails."
    if not novas:
        return "Nenhum e-mail não lido no Outlook."
    return f"{len(novas)} não lidos no Outlook:\n" + "\n".join("- " + m[:240] for m in novas[:8])


def outlook_mandar(para: str, assunto: str, texto: str) -> str:
    """Só é chamado depois do sim da pessoa na tela (servidor.resolver_pendente)."""
    _precisa("outlook")
    if "@" not in para:
        raise RuntimeError("falta o endereço de e-mail da pessoa")
    q = urllib.parse.urlencode({"to": para, "subject": assunto, "body": texto}, quote_via=urllib.parse.quote)

    def ir(n):
        pg = _abrir_outlook(n, "deeplink/compose?" + q)
        b = pg.get_by_role("button", name=re.compile(r"^(Enviar|Send)$")).first
        b.wait_for(state="visible", timeout=30_000)
        b.click()
        try:
            b.wait_for(state="hidden", timeout=20_000)      # a tela de escrever some quando sai
        except Exception:
            if not pg.is_closed():
                raise RuntimeError("cliquei em enviar, mas o Outlook não confirmou: olhe a janela dele") from None
    with nav.trabalho("conta-outlook"):
        nav.fazer(ir, 120)
    return f"E-mail enviado para {para} pelo Outlook."

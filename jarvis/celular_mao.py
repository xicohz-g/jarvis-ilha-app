# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""O celular do dono nas mãos do Jarvis: manda a ordem pelo portão e devolve a frase do que aconteceu.

    fazer({"acao": "lanterna", "valor": "sim"})   -> "Lanterna ligada."
    foto()                                        -> (jpeg, arquivo)   câmera do celular, guardada só no PC
"""
from __future__ import annotations

import base64
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

PASTA_FOTOS = Path.home() / "Pictures" / "Jarvis"
PASTA_CEL = Path.home() / "Downloads" / "Do celular"
ACOES = {
    "lanterna": "{valor=sim|nao}", "volume": "{valor=0-100}", "bateria": "", "achar": "toca bem alto para achar o celular",
    "abrir_app": "{alvo} SÓ abre; se ele quer que algo seja visto ou feito lá dentro, é mandar_tarefa com quem=celular", "fechar_app": "{alvo} fecha de verdade", "info": "modelo, Android, espaço, memória e rede do celular",
    "pegar_arquivo": "{alvo=última foto|último vídeo|último print|nome} traz do celular para o PC", "musica": "{alvo=música ou artista}", "midia": "{valor=tocar|pausar|proxima|anterior}",
    "ligar": "{alvo=contato} (ele confirma)", "whatsapp": "{alvo=contato, texto} (ele confirma)",
    "responder": "{alvo=quem, texto} responde a notificação (ele confirma)", "mensagens": "{alvo=pessoa ou app, valor=minutos} o que chegou",
    "despertador": "{valor=HH:MM, texto}", "timer": "{valor=minutos, texto}", "nao_perturbe": "{valor=sim|nao ou minutos}",
    "onde": "onde o celular está", "casa": "distância até em casa", "definir_casa": "aqui é a casa", "navegar": "{alvo=destino} abre o mapa",
    "agenda": "{valor=dias}", "criar_evento": "{texto, quando=AAAA-MM-DD HH:MM, valor=minutos, alvo=local}",
    "ler_tela": "o que está escrito na tela do celular", "tocar": "{alvo=texto do botão}", "escrever": "{texto}", "rolar": "{valor=baixo|cima}",
    "buscar": "{alvo=app, texto} abre o app já com a busca feita (YouTube, Spotify, Play Store, mapa, Google, Instagram…); use antes de tocar",
    "voltar": "", "inicio": "", "recentes": "", "espelhar": "mostra a tela do celular ao vivo no PC, e ele mexe nela com o mouse",
    "camera_viva": "{valor=tras|frente} a CÂMERA do celular ao vivo no PC, sem parar (para ele ficar vendo; para você responder sobre algo, use ver)",
    "mandar_texto": "{texto} vai para a área de transferência", "mandar_link": "{alvo=url} abre no celular",
    "mandar_arquivo": "{alvo=nome ou caminho no PC} baixa no celular",
}
PEDE_SIM = {"ligar", "whatsapp", "responder"}
SIMPLES = {"lanterna", "volume", "nao_perturbe", "musica", "midia", "abrir_app", "timer", "navegar", "bateria", "achar"}   # dá para fazer sem a IA


_GENERICO = set("ultima ultimo a o de do da que tirei gravei fiz foto fotos imagem selfie video print captura tela screenshot mais recente nova novo minha meu celular agora".split())


def _sim(v) -> bool:
    return str(v if v is not None else "sim").strip().lower() not in ("nao", "não", "false", "0", "desligar", "off")


def _n(v, padrao: float) -> float:
    m = re.search(r"\d+(?:[.,]\d+)?", str(v or ""))
    return float(m[0].replace(",", ".")) if m else padrao


def montar(a: dict) -> dict:
    """Do jeito que a IA fala para o jeito que o app entende."""
    acao, alvo, texto, v = a.get("acao"), str(a.get("alvo") or "").strip(), str(a.get("texto") or ""), a.get("valor")
    if acao not in ACOES:
        raise ValueError(f"não sei fazer “{acao}” no celular")
    agora = datetime.now()
    if acao in ("espelhar", "camera_viva"):
        raise ValueError("a imagem dele abre na janela do Jarvis, no PC")
    d: dict = {"acao": acao}
    if acao == "lanterna":
        d["ligar"] = _sim(v)
    elif acao == "volume":
        d["porcento"] = max(0, min(100, int(_n(v, 50))))
    elif acao in ("abrir_app", "musica", "navegar", "tocar"):
        if not alvo:
            raise ValueError("faltou dizer o quê")
        d["alvo"] = alvo
    elif acao == "fechar_app":
        if not alvo:
            raise ValueError("faltou dizer qual app")
        d["alvo"] = alvo
    elif acao == "pegar_arquivo":
        from rapido import limpo
        t = limpo(alvo or "ultima foto")
        d["tipo"] = "print" if re.search(r"\b(print|captura|screenshot)", t) else "video" if "video" in t else "foto" if re.search(r"\b(foto|imagem|selfie)", t) else ""
        d["alvo"] = " ".join(w for w in t.split() if w not in _GENERICO) if d["tipo"] else alvo
    elif acao == "midia":
        d["comando"] = str(v or alvo or "pausar")
    elif acao in PEDE_SIM:
        if not alvo or (acao != "ligar" and not texto):
            raise ValueError("faltou para quem" if not alvo else "faltou o texto")
        if not a.get("conferir") and a.get("confirmado") is not True:
            raise PermissionError("isso precisa do sim do dono")
        d.update(alvo=alvo, texto=texto, conferir=bool(a.get("conferir")))
    elif acao == "mensagens":
        d.update(alvo=alvo, minutos=int(_n(v, 60)))
    elif acao == "despertador":
        m = re.search(r"(\d{1,2})\s*(?:[:h]\s*(\d{1,2})?)?", str(v or texto))
        if not m or int(m[1]) > 23 or int(m[2] or 0) > 59:
            raise ValueError("faltou a hora do despertador")
        d.update(hora=int(m[1]), minuto=int(m[2] or 0), texto=texto if v else "")
    elif acao == "timer":
        d.update(segundos=max(1, int(_n(v, 5) * 60)), texto=texto)
    elif acao == "nao_perturbe":
        n = _n(v, 0)
        d.update(ligar=_sim(v), ate=int((time.time() + n * 60) * 1000) if n else 0)
    elif acao == "agenda":
        ini = agora.replace(hour=0, minute=0, second=0, microsecond=0)
        d.update(inicio=int(ini.timestamp() * 1000), fim=int((ini + timedelta(days=max(1, int(_n(v, 1))))).timestamp() * 1000))
    elif acao == "criar_evento":
        try:
            q = datetime.strptime(str(a.get("quando") or ""), "%Y-%m-%d %H:%M")
        except ValueError as e:
            raise ValueError("faltou o dia e a hora do compromisso") from e
        d.update(texto=texto or alvo, inicio=int(q.timestamp() * 1000), fim=int((q.timestamp() + _n(v, 60) * 60) * 1000), local=alvo if texto else "")
    elif acao == "buscar":
        if not alvo or not texto:
            raise ValueError("faltou o app" if not alvo else "faltou o que buscar")
        d.update(alvo=alvo, texto=texto[:200])
    elif acao in ("escrever", "mandar_texto"):
        if not texto:
            raise ValueError("faltou o texto")
        d["texto"] = texto
    elif acao == "rolar":
        d["alvo"] = "cima" if "cima" in str(v or alvo) else "baixo"
    elif acao == "mandar_link":
        u = alvo if "://" in alvo else "https://" + alvo
        if not re.fullmatch(r"https?://[\w-]+(\.[\w-]+)+(:\d+)?([/?#][^\s\"<>]*)?", u):
            raise ValueError("isso não é um link")
        d["alvo"] = u
    elif acao == "mandar_arquivo":
        import maos
        d["arquivo"] = str(maos._um(alvo))
    return d


def _mandar(d: dict, espera: float = 25) -> dict:
    import celular_portao
    if celular_portao.ATUAL:            # dentro do núcleo: direto
        return celular_portao.ATUAL.comandar(d, espera)
    import nucleo_cliente
    if not nucleo_cliente.garantir_ligado():
        raise RuntimeError("o núcleo do Jarvis não ligou")
    r = nucleo_cliente.post("/celular/comando", {"d": d, "espera": espera}, timeout=espera + 10)
    if not r.get("ok"):
        raise RuntimeError(r.get("erro") or "o celular não respondeu")
    return r


def fazer(a: dict) -> str:
    r = _mandar(montar(a), 150 if a.get("acao") == "pegar_arquivo" else 25)
    if not r.get("feito", True):
        raise RuntimeError(r.get("texto") or "o celular não conseguiu")
    return r.get("texto") or "Pronto."


def foto(tela: bool = False, frente: bool = False) -> tuple[bytes, Path]:
    """Câmera do celular (ou a tela dele). Nada fica no celular: a imagem vem pela ligação e é guardada no PC."""
    r = _mandar({"acao": "print"} if tela else {"acao": "foto", "frente": frente}, 20)
    if not r.get("jpg"):
        raise RuntimeError(r.get("texto") or "a foto não veio")
    b = base64.b64decode(r["jpg"])
    PASTA_FOTOS.mkdir(parents=True, exist_ok=True)
    arq = PASTA_FOTOS / time.strftime(("tela-celular" if tela else "celular") + "-%Y-%m-%d-%H%M%S.jpg")
    arq.write_bytes(b)
    return b, arq


def ultimas(n: int = 12) -> list[dict]:
    try:
        l = sorted(PASTA_FOTOS.glob("*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)[:n]
        return [{"nome": p.name, "t": p.stat().st_mtime} for p in l]
    except OSError:
        return []

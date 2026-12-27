# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Liga o piloto (piloto.py) na ilha: o que ele mostra, como pede o sim e onde a conversa fica guardada."""
from __future__ import annotations

import threading
import time
from pathlib import Path

import dados
import piloto
import vez


class CasaIlha(piloto.Casa):
    def __init__(self, origem: str = "pc"):
        d = dados.ler()
        self.nome, self.assistente, self.origem = d["perfil"].get("nome", ""), d["perfil"].get("assistente") or "Jarvis", origem
        self.p: piloto.Piloto | None = None
        try:
            import nucleo_cliente
            nivel = nucleo_cliente.get("/estado")["config"]["autonomia"]
            self.olhar, self.cauteloso = nivel == "olhar", nivel == "perguntar"
        except Exception:  # noqa: BLE001 — sem o núcleo valem as regras de sempre: eu peço o sim no que importa
            self.olhar = self.cauteloso = False
        self._ult = 0.0

    def lousa(self, d):
        import servidor
        if servidor.HOST:
            servidor.HOST.comando("lousa", d)

    def estado(self, texto, **extra):
        import servidor
        if any(p["tipo"] == "piloto" for p in servidor.PENDENTES):
            return                       # a pergunta fica na ilha até ele responder
        servidor.ilha("pilotando", texto, **extra)

    def nivel(self, n):
        import servidor
        if time.monotonic() - self._ult > .06:
            self._ult = time.monotonic()
            servidor.publicar("nivel", {"v": round(n, 2)})

    def pedir(self, pid, titulo, detalhe, voz):
        import servidor
        servidor.PENDENTES.insert(0, {"id": pid, "tipo": "piloto", "titulo": titulo, "resumo": detalhe[:300], "dados": {},
                                      "icone": "cadeado", "sim": "Pode", "nao": "Não"})
        servidor._mostrar_pendente()
        if voz and self.p and self.p.cfg["voz"]:
            threading.Thread(target=self._perguntar_alto, args=(pid, titulo), daemon=True).start()

    def _perguntar_alto(self, pid, titulo):
        import servidor
        import voz
        mp3 = voz.preparar_fala(titulo, dados.ler()["ajustes"].get("voz", "pt-BR-AntonioNeural"))
        if mp3 and servidor.HOST and any(p["id"] == pid for p in servidor.PENDENTES):
            self.p._voz_ate = time.monotonic() + Path(mp3).stat().st_size / 6000 + .4       # não ouço a minha própria pergunta
            servidor.HOST.falar(str(mp3), titulo, mudar_ilha=False)

    def resolvido(self, pid):
        import servidor
        servidor.PENDENTES[:] = [p for p in servidor.PENDENTES if p["id"] != pid]
        servidor.publicar("pendentes", {"lista": servidor.PENDENTES})

    def acabou(self, texto, ok, agiu):
        import servidor
        servidor.PENDENTES[:] = [p for p in servidor.PENDENTES if p["tipo"] != "piloto"]
        servidor.publicar("pendentes", {"lista": servidor.PENDENTES})
        r = self.p.resultado if self.p else ""
        if r:
            servidor._gravar_conversa({"ouvi": "", "resposta": r, "humor": "feliz" if ok else "triste"}, self.origem)
        if servidor.PENDENTES:
            servidor._mostrar_pendente()
        else:
            servidor.ilha("aviso", texto[:90] or "Saí da tela.", sub=r[:90] if r != texto else "", icone="ok" if ok else "alerta", cor="verde" if ok else "ambar", dur=3)


_ULTIMO = ["", -99.0]


def comecar(pedido: str = "", origem: str = "pc", ensinar: bool = False) -> str:
    """Entra ao vivo na tela. Já estava? O pedido vai para a conversa de agora."""
    import cerebro
    pedido = pedido.strip()
    if pedido and pedido == _ULTIMO[0] and time.monotonic() - _ULTIMO[1] < 8:
        return "Já estou fazendo isso. Não fale nada."            # a IA às vezes chama duas vezes a mesma coisa
    _ULTIMO[:] = [pedido, time.monotonic()]
    if ensinar and pedido:
        pedido = "Me ensina, mostrando na tela, sem fazer por mim: " + pedido
    p = piloto.ativo()
    if p:
        if pedido:
            p.mandar(pedido)
        return "Já estou na tela; passei o pedido."
    if not cerebro.chaves():
        raise RuntimeError("falta a chave do Gemini, em Configurações, Cérebro")
    d = dados.ler()
    cfg = {**d["piloto"], "qual_microfone": d["ajustes"].get("microfone", ""), "voz_live": d.get("cerebro", {}).get("voz_live") or ""}
    cfg["cor"] = cfg.get("cor") or d["mascote"].get("olhos") or ""
    cfg["voz"] = cfg["voz"] and d["ajustes"].get("falar", True)
    if origem == "celular":                 # ele está longe do PC: nada de microfone nem voz numa sala vazia
        cfg["voz"] = cfg["microfone"] = False
    casa = CasaIlha(origem)

    def ligar():
        casa.p = piloto.comecar(pedido, casa, cfg)
    if origem == "celular":
        ligar()
        return "Comecei na tela do PC. Diga em uma frase que começou; o resultado aparece na conversa."

    def trocar():
        """A conversa de antes sai de cena: agora quem ouve e fala é o piloto."""
        import servidor
        vez._minha.set(None)
        time.sleep(.05)
        servidor.calar()
        ligar()
    threading.Thread(target=trocar, daemon=True).start()
    return "Entrei na tela. Não fale nada."

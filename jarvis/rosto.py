# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Proteção com rosto: usa o reconhecimento do Jarvis X (OpenCV YuNet + SFace,
jarvis-x/motor/data/rosto) e o rosto que já está cadastrado lá. Tudo local."""
from __future__ import annotations

import json
import time

import conexoes  # noqa: F401  (põe o motor do Jarvis X no caminho)


def _r():
    import core.rosto as r
    return r


def estado() -> dict:
    try:
        r = _r()
        return {"pronto": r.pronto(), "cadastrado": r.cadastrado()}
    except Exception as e:
        return {"pronto": False, "cadastrado": False, "erro": str(e)[:120]}


def _camera_index() -> int:
    try:
        return int(json.loads((conexoes.MOTOR / "config" / "api_keys.json").read_text(encoding="utf-8-sig"))
                   .get("camera_index") or 0)
    except Exception:
        return 0


def conferir(segundos: float = 8.0, progresso=None) -> dict:
    """Abre a câmera e procura o dono. {"ok", "nota", "motivo"}."""
    import cv2
    r = _r()
    if not (r.pronto() and r.cadastrado()):
        return {"ok": False, "motivo": "Rosto não cadastrado no Jarvis X."}
    cam = cv2.VideoCapture(_camera_index(), cv2.CAP_DSHOW)
    if not cam.isOpened():
        return {"ok": False, "motivo": "Não consegui abrir a câmera."}
    melhor, viu = 0.0, False
    fim = time.time() + segundos
    try:
        for _ in range(5):
            cam.read()  # a câmera acorda escura
        while time.time() < fim:
            ok, quadro = cam.read()
            if not ok:
                continue
            _, jpg = cv2.imencode(".jpg", quadro, [cv2.IMWRITE_JPEG_QUALITY, 85])
            caixa, ass = r.analisar(jpg.tobytes())
            if ass is None:
                if progresso:
                    progresso("procurando")
                continue
            viu = True
            nota = float(r.parecido(ass))
            melhor = max(melhor, nota)
            if progresso:
                progresso("comparando")
            if r.confere(ass):
                return {"ok": True, "nota": round(nota, 2)}
    finally:
        cam.release()
    return {"ok": False, "nota": round(melhor, 2),
            "motivo": "Não reconheci você." if viu else "Não vi nenhum rosto na câmera."}

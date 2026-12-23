# arquivo: bateria.py
"""Avisa quando a bateria do notebook está acabando. Exemplo de função que roda sozinha."""
import psutil

DESCRICAO = "Quanto tem de bateria no notebook, e muda em quantos por cento ele avisa. Use quando ele falar da bateria do computador."
EXEMPLO = "Me avisa quando a bateria chegar em 30"
PARAMETROS = {"avisar_em": "porcentagem em que ele quer ser avisado"}
A_CADA_MINUTOS = 2


def fazer(j, avisar_em: int = 0):
    b = psutil.sensors_battery()
    if not b:
        raise RuntimeError("este computador não tem bateria")
    if avisar_em:
        j.guardar("limite", avisar_em)
    return f"Bateria em {b.percent}%. Aviso em {j.ler('limite', 20)}%."


def rodar(j):
    b = psutil.sensors_battery()
    if not b:
        return
    baixa = b.percent <= j.ler("limite", 20) and not b.power_plugged
    if baixa and not j.ler("avisei", False):
        j.avisar("Bateria acabando", f"Está em {b.percent}%", falar=True)
    j.guardar("avisei", baixa)

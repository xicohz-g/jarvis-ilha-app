# arquivo: dolar.py
"""Diz quanto está o dólar agora. Para usar: copie este arquivo como dolar.py, sem o _modelo_."""
import httpx

DESCRICAO = "Cotação de moeda em reais, agora. Use quando ele perguntar quanto está o dólar, o euro ou outra moeda."
EXEMPLO = "Quanto está o dólar?"
PARAMETROS = {"moeda": "sigla da moeda, como USD ou EUR"}


def fazer(j, moeda: str = "USD"):
    moeda = moeda.upper()
    r = httpx.get(f"https://economia.awesomeapi.com.br/json/last/{moeda}-BRL", timeout=10).json()
    if f"{moeda}BRL" not in r:
        raise RuntimeError(f"não achei a moeda {moeda}")
    return f"{moeda} está em R$ {float(r[f'{moeda}BRL']['bid']):.2f}".replace(".", ",")

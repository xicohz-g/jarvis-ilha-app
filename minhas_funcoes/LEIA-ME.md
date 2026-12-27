# Como fazer uma função para o Jarvis Ilha

Uma função = um arquivo `.py` nesta pasta. O nome do arquivo é o nome dela: minúsculas, sem acento, com `_` (ex.: `dolar.py`).
Salvou, já vale. Arquivos que começam com `_` são só modelos.

```python
# arquivo: dolar.py
"""Diz quanto está o dólar agora."""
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
```

## O que o arquivo pode ter

| Nome | Precisa? | Para quê |
|---|---|---|
| `DESCRICAO` | sim | Diz ao Jarvis o que ela faz e **quando usar**. É por aqui que ele escolhe a função quando a pessoa fala |
| `def fazer(j, …)` | sim | Faz o trabalho e **devolve um texto**. O Jarvis lê esse texto e responde falando |
| `EXEMPLO` | é bom | Uma frase de como pedir por voz |
| `PARAMETROS` | se tiver | Explica cada pedido de `fazer`. O tipo vem de `: str`, `: int` ou `: float`; sem valor padrão, é obrigatório |
| `CONFIRMAR = True` | se mandar, gastar ou apagar | O Jarvis mostra o pedido e só roda depois do sim da pessoa |
| `PRECISA = {"chave": "o que é e onde pegar"}` | se usar chave de site | A pessoa cola a chave nas Configurações, e a função lê com `j.segredo("chave")` |
| `PERMISSOES = ["arquivos"]` | só se precisar | O que ela pode além do normal (veja abaixo). A pessoa libera em Configurações, Criar com IA |
| `TESTE = {"moeda": "EUR"}` | se tiver pedido obrigatório | Valores para o Jarvis testar a função sozinho antes de guardar |
| `A_CADA_MINUTOS = 30` e `def rodar(j)` | se vigiar algo | Roda sozinha enquanto o Jarvis está aberto. Use `j.avisar` quando tiver novidade |

## O que o `j` faz

- `j.avisar("Título", "texto", falar=True)`: aviso na ilha e no celular; com `falar`, ele diz em voz alta.
- `j.guardar("nome", valor)` e `j.ler("nome", padrao)`: lembra de algo de um dia para o outro.
- `j.pasta`: uma pasta só desta função, para arquivos.
- `j.perguntar("resuma isto: …")`: usa a inteligência do Jarvis e devolve texto.
- `j.abrir("https://…")`: abre site, programa ou arquivo.
- `j.segredo("chave")`: lê a chave que a pessoa colou.
- `j.nome` e `j.assistente`: o nome da pessoa e o do Jarvis dela.

## Onde ela roda

Cada função roda num processo separado, com poucos poderes: usa a internet, lê e escreve só em `j.pasta`, usa até 1 GB de memória e tem
60 segundos (`rodar` tem 5 minutos). Precisa de mais? Peça só o necessário em `PERMISSOES`:

- `"arquivos"`: ler e mudar arquivos nas pastas da pessoa.
- `"programas"`: abrir programas (`subprocess`) e usar partes do Windows (`ctypes`, microfone, tela).
- `"rede_local"`: falar com aparelhos da casa e com programas deste PC.

Senhas do navegador, chaves e os dados do Jarvis ficam fechados sempre. Variável do arquivo não dura entre uma vez e outra: use `j.guardar`.

## Regras

1. Nunca escreva senha, chave ou dado pessoal no arquivo: use `PRECISA`.
2. Se manda mensagem, publica, gasta, apaga ou mexe em algo fora do PC, ponha `CONFIRMAR = True`.
3. Internet sempre com `timeout`, `follow_redirects=True` e um `headers={"User-Agent": "JarvisIlha/1.0"}` (vários sites recusam sem isso). Se demora mais de 20 segundos, faça em `rodar` e avise no fim.
4. Deu errado? `raise RuntimeError("frase simples do que houve")`. O Jarvis conta para a pessoa. Se um site recusou, diga o código (`r.status_code`): é o que
   permite consertar depois. Nunca invente um resultado.
5. Não abra janela nem use `input()`: tudo é por voz e pela ilha.
6. Bibliotecas que já vêm: `httpx`, `numpy`, `PIL`, `cv2`, `psutil`, `pypdf`, `mss`, `playwright`, `sounddevice`, `websockets`.
   Para outra, na pasta do Jarvis: `runtime\python.exe -m pip install nome` (pelo código, `.venv\Scripts\python -m pip install nome`).

## Testar sem abrir o Jarvis

```
runtime\python.exe extensoes.py conferir
runtime\python.exe extensoes.py testar dolar moeda=EUR
```

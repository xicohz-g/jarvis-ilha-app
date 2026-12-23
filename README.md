<div align="center">

<img src="docs/inicio.png" width="760" alt="O Jarvis Ilha: um robozinho numa ilha, no topo da tela do Windows">

# Jarvis Ilha

**Um robozinho que mora no topo da sua tela. Você fala, ele faz no computador.**

[**Baixar para Windows**](https://github.com/ferrreiraferreiro-commits/jarvis-ilha/releases/latest) · [No celular](#no-celular) · [Dúvidas](#dúvidas)

Grátis · Windows 10 e 11 · app para Android · usa o Gemini com a sua chave gratuita

</div>

---

## Instalar

1. [Baixe o **Instalar-Jarvis-Ilha.exe**](https://github.com/ferrreiraferreiro-commits/jarvis-ilha/releases/latest) e abra.
2. Clique em **Instalar**. Não precisa de Python nem de senha de administrador.
3. Ele se apresenta, pergunta o seu nome e te ajuda a pegar a chave grátis do Gemini.

<img src="docs/instalador.webp" width="820" alt="O instalador: o robozinho chega de barco e a ilha nasce enquanto os arquivos são copiados">

> Depois de abrir, espere até um minuto: o antivírus do Windows confere o arquivo antes de a tela aparecer.
>
> O Windows pode mostrar “O Windows protegeu o seu PC”, porque o programa é novo e não tem assinatura paga.
> Clique em **Mais informações** e depois em **Executar assim mesmo**.

## Como usar

- Aperte **Ctrl+Espaço** e fale.
- **Clique na ilha** para abrir a janela. Clique de novo para guardar.

| Peça assim | O que acontece |
|---|---|
| “abre o navegador” · “volume em 30” | Faz na hora |
| “olha isso” | Olha a sua tela, ou a câmera do celular, e responde |
| “comecei a correr” | Cria uma parte só disso, com metas, contas e lembretes |
| “o que eu anotei sobre a viagem?” | Procura nas suas notas do Obsidian |
| “faz um site para uma pizzaria” | Passa o trabalho para o Claude Code e avisa quando terminar |
| “não gostei dessa cor” | Ele muda, e dá para desfazer |

<img src="docs/funcoes.png" width="820" alt="A página Funções, com corrida, vestibular, leitura e natação">

Antes de publicar, apagar, mandar mensagem ou comprar, ele pergunta.

## No celular

O app para Android já vem dentro do Jarvis:

1. Na janela dele, abra **Celular** e clique em **Ligar o celular**.
2. Aponte a câmera do celular para o código.
3. Baixe, instale e volte na página para conectar.

<img src="docs/celular.png" width="820" alt="A página Celular, com o código para apontar a câmera e os três passos">

Por ele você conversa por voz, vê a tela do PC, manda foto e arquivo e aprova trabalhos, inclusive fora de casa.
O PC precisa estar ligado e com internet.

## Dúvidas

<details><summary><b>É grátis mesmo?</b></summary>

Sim. O Jarvis é grátis e o Gemini tem uma cota gratuita, que o Google define e pode mudar. Não pede cartão.
Só os trabalhos feitos pelo Claude Code usam a sua conta do Claude, se você tiver uma.
</details>

<details><summary><b>Onde ficam os meus dados?</b></summary>

No seu PC, em `%LOCALAPPDATA%\Programs\Jarvis Ilha\dados`. As senhas ficam no Gerenciador de Credenciais do Windows
e a IA não vê. O que você fala vai para o Gemini, que é quem responde.
</details>

<details><summary><b>O acesso pelo celular é seguro?</b></summary>

Só entra o celular que leu o código do seu PC, e você tira o acesso quando quiser. A ligação passa por um endereço
temporário da Cloudflare. Quando o endereço muda, ele vai para o celular cifrado, pelo ntfy.sh.
</details>

<details><summary><b>E no iPhone?</b></summary>

O app é só para Android.
</details>

<details><summary><b>Como tiro a ilha da tela ou desinstalo?</b></summary>

Diga “desativar ilha”, ou use o botão **Ilha na tela** na janela. Para desinstalar: Configurações do Windows →
Aplicativos → **Jarvis Ilha**.
</details>

## Para quem programa

Precisa do [Python 3.12](https://www.python.org/downloads/):

```
git clone https://github.com/ferrreiraferreiro-commits/jarvis-ilha.git
cd jarvis-ilha
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pythonw jarvis_ilha.py
```

Rodando pelo código, o acesso pelo celular precisa do `cloudflared.exe`
([site da Cloudflare](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/)) em `dados\bin\`.

| Pasta | O que tem |
|---|---|
| `jarvis_ilha.py`, `servidor.py` | A ilha, a janela e as páginas |
| `nucleo.py`, `gerente.py` | A fila de trabalhos e o gerente do Claude Code |
| `cerebro.py`, `aovivo.py` | A conversa com o Gemini |
| `web/` | O visual |
| `habilidades/` | Instruções para cada tipo de trabalho, em texto |
| `celular/` | O app para Android |
| `instalador/` | O instalador animado |
| `testes/` | `python -m pytest testes -q` |

## Licença

[MIT](LICENSE): use, modifique e distribua à vontade.

Conhece o outro? O [**Jarvis Free**](https://github.com/ferrreiraferreiro-commits/jarvis-free) tem um rosto 3D e se liga a mais de 30 serviços.

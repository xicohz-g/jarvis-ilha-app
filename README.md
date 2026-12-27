<div align="center">

<img src="docs/inicio.png" width="760" alt="O Jarvis Ilha: um robozinho numa ilha, no topo da tela do Windows">

# Jarvis Ilha

**Um robozinho que mora no topo da sua tela. Você fala, ele faz no computador.**

[**Baixar para Windows**](https://github.com/ferrreiraferreiro-commits/jarvis-ilha-app/releases/latest) · [O que instalar](#o-que-instalar) · [Faça o seu](#faça-o-seu) · [No celular](#no-celular) · [Dúvidas](#dúvidas) · [Estudar o código](COMO-FUNCIONA.md)

Grátis · Windows 10 e 11 · app para Android · usa o Gemini com a sua chave gratuita

**Criado por Gabriel Yamashita** · pode usar e mudar, **não pode vender sem autorização**

</div>

---

## Instalar

1. [Baixe o **Instalar-Jarvis-Ilha.exe**](https://github.com/ferrreiraferreiro-commits/jarvis-ilha-app/releases/latest) e abra.
2. Clique em **Instalar**. Se quiser, troque antes a pasta onde ficam os seus dados. Não precisa de Python nem de
   senha de administrador.
3. Ele se apresenta, pergunta o seu nome e te ajuda a pegar a chave grátis do Gemini.

<img src="docs/instalador.webp" width="820" alt="O instalador: o robozinho chega de barco e a ilha nasce enquanto os arquivos são copiados">

> Depois de abrir, espere até um minuto: o antivírus do Windows confere o arquivo antes de a tela aparecer.
>
> O Windows pode mostrar “O Windows protegeu o seu PC”, porque o programa é novo e não tem assinatura paga.
> Clique em **Mais informações** e depois em **Executar assim mesmo**.

## O que instalar

**Nada além do instalador.** Só falta a sua chave grátis do Gemini, e ele te leva até ela. Cada função precisa disto:

| Para usar | Precisa de |
|---|---|
| Conversar, mexer no PC, trabalhos, ao vivo na tela | Só a chave do Gemini |
| **Ligar e atender no WhatsApp** | Ligar a chave e ler o código com o celular. **Não precisa do VB-CABLE** nem de outro programa |
| O celular | O app para Android, que já vem dentro do Jarvis |
| Ficar sempre ouvindo pelo nome | Nada: na primeira vez ele baixa 480 MB sozinho |
| Suas notas | Obsidian, se você quiser |
| Mandar um trabalho para o Claude | Claude Code, com a sua conta, se você quiser |

Em Configurações → **O que instalar** você vê o que já está pronto e o que falta, com o botão que resolve.

<img src="docs/o-que-instalar.png" width="820" alt="A página O que instalar: cada função, se já está pronta e o botão que resolve">

## Como usar

- Aperte **Ctrl+Espaço** e fale.
- **Clique na ilha** para abrir a janela. Clique de novo para guardar.
- Quer falar sem apertar nada? Em Configurações → **Voz**, escolha **Sempre ouvindo** e comece a frase por “Jarvis”.

| Peça assim | O que acontece |
|---|---|
| “abre o navegador” · “volume em 30” | Faz na hora |
| “fica ao vivo na minha tela” · **Ctrl+Alt+L** | Vê a sua tela, mexe com um cursor só dele e desenha onde você tem que clicar |
| “olha isso” | Olha a sua tela, ou a câmera do celular, e responde |
| “comecei a correr” | Cria uma parte só disso, com metas, contas e lembretes |
| “o que eu anotei sobre a viagem?” | Procura nas suas notas do Obsidian |
| “liga para a oficina e pergunta se o carro ficou pronto” | Liga no WhatsApp, conversa e te conta a resposta |
| “acha o contrato no meu Drive” | Procura e lê o documento |
| “faz um site para uma pizzaria” | Pesquisa, faz os arquivos, confere e avisa quando terminar |
| “mostra o celular aqui no PC” | Mostra a tela do celular Android ao vivo, e você usa com o mouse |
| “não gostei dessa cor” | Ele muda, e dá para desfazer |

<img src="docs/funcoes.png" width="820" alt="A página Funções, com corrida, vestibular, leitura e natação">

Antes de publicar, apagar, mandar mensagem ou comprar, ele pergunta.

## Faça o seu

A ideia do Jarvis Ilha é esta: você pega e põe nele o que **só você** precisa. Não precisa saber programar, a sua IA faz.

**Pelo próprio Jarvis**, com qualquer IA (ChatGPT, Claude, Gemini…):

1. Abra Configurações → **Criar com IA** e escreva o que você quer.
2. Clique em **Copiar o pedido para a IA** e cole na sua IA.
3. Copie a resposta, cole de volta e clique em **Colocar no Jarvis**. Já pode pedir falando.

<img src="docs/criar.png" width="820" alt="A página Criar com IA: escreva o que quer, copie o pedido, cole a resposta">

Deu erro? Clique em **Pedir conserto para a IA**: o pedido novo já leva o erro junto.

**Com Claude Code, Cursor ou outra IA que mexe em arquivos:** no fim da instalação, clique em **Abrir a pasta** e abra ela no Claude (o
[FACA-O-SEU.txt](FACA-O-SEU.txt) tem o passo a passo e ideias). Peça, por exemplo “quero que ele me
avise quando o dólar passar de 6 reais”. O arquivo [AGENTS.md](AGENTS.md) já explica o projeto para a IA. Assim ela também
consegue mudar o visual e o resto.

Quem prefere escrever: uma função é um arquivo de umas dez linhas em [`minhas_funcoes`](minhas_funcoes/LEIA-ME.md).

> Uma função é um programa e pode mexer no seu PC. Coloque só as que você pediu ou de quem você confia.

## Ligações

Ele liga e atende no seu WhatsApp, conversa como seu assistente virtual e te conta o que ficou combinado.

1. Em Configurações → **Ligações**, ligue a chave.
2. Leia o código com o WhatsApp do celular, em **Aparelhos conectados**.

<img src="docs/ligacoes.png" width="820" alt="A página Ligações: o resumo de cada ligação e a conversa inteira">

Se alguém ligar e você não atender, ele atende, pergunta o que é e anota o recado. Para ele ligar, você sempre confirma antes.
Não precisa instalar mais nada, nem o VB-CABLE, e o seu microfone não é usado. O PC tem que estar ligado, com o Chrome ou o Edge.

> **Antes de usar:** o WhatsApp não oferece um jeito oficial de um assistente ligar por você. O Jarvis usa o WhatsApp Web no
> seu nome, e o WhatsApp pode limitar contas que usam automação. Use com quem espera a sua ligação, nunca para ligar em massa.
> As ligações pelo WhatsApp Web também estão sendo liberadas aos poucos: se a sua conta ainda não tem, o Jarvis avisa.

## O que dá para conectar

Gmail, Google Agenda, Google Drive, Outlook, aparelhos LG ThinQ, Obsidian, Spotify e o celular Android.
Fica em Configurações → **Conexões**, e cada cartão explica o que fazer.

## No celular

O app para Android já vem dentro do Jarvis:

1. Na janela dele, clique em **Instalar no celular**, do lado esquerdo, e depois no botão com o mesmo nome.
2. Aponte a câmera do celular para o código.
3. Baixe, instale e volte na página para conectar.

<img src="docs/celular.png" width="820" alt="A página Celular, com o código para apontar a câmera e os três passos">

Por ele você conversa por voz, vê a tela do PC, manda foto e arquivo e aprova trabalhos, inclusive fora de casa.
O PC precisa estar ligado e com internet.

## Dúvidas

<details><summary><b>É grátis mesmo?</b></summary>

Sim. O Jarvis é grátis e o Gemini tem uma cota gratuita, que o Google define e pode mudar. Não pede cartão.
Os trabalhos também são feitos com o Gemini. Se você disser “manda pro Claude” e tiver o Claude Code, aí ele usa a sua conta do Claude.
</details>

<details><summary><b>Onde ficam os meus dados?</b></summary>

Numa pasta do seu PC. O instalador cria uma sozinho (`Dados do Jarvis`, na sua pasta de usuário) ou você escolhe outra.
Para abrir: Configurações → **Mais** → **Seus dados**.

Não existe conta, servidor nem banco de dados do Jarvis: eu não recebo nada. O que sai do PC vai direto para os
serviços que ele usa: a conversa vai para o Gemini, com a sua chave. A lista completa está em
[Como funciona](COMO-FUNCIONA.md#onde-ficam-os-dados).

As senhas ficam no Gerenciador de Credenciais do Windows e a IA não vê.
</details>

<details><summary><b>Ao vivo na tela, o que ele vê?</b></summary>

Só enquanto está ligado, a imagem da tela e o som do microfone vão para o Gemini, com a sua chave. No plano grátis, o Google
pode usar isso para melhorar os produtos dele. Você escolhe janelas que ele nunca vê, em Configurações → **Ao vivo na tela**.
Mandar, publicar e apagar pedem o seu sim, e pagar é sempre você que aperta. **Esc** duas vezes para tudo.
</details>

<details><summary><b>Ele se passa por mim nas ligações?</b></summary>

Não. Ele se apresenta como seu assistente virtual, não inventa resposta e não promete nem paga nada. A conversa fica
escrita só no seu PC, e você apaga quando quiser. O som da ligação passa pelo Gemini, que é quem conversa.
</details>

<details><summary><b>O acesso pelo celular é seguro?</b></summary>

Só entra o celular que leu o código do seu PC, e você tira o acesso quando quiser. A ligação passa por um endereço
temporário da Cloudflare. Quando o endereço muda, ele vai para o celular cifrado, pelo ntfy.sh. São serviços de
outras empresas, usados só com o celular ligado.
</details>

<details><summary><b>E no iPhone?</b></summary>

O app é só para Android.
</details>

<details><summary><b>Como tiro a ilha da tela ou desinstalo?</b></summary>

Diga “desativar ilha”, ou use o botão **Ilha na tela** na janela. Para desinstalar: Configurações do Windows →
Aplicativos → **Jarvis Ilha**. A pasta dos seus dados continua no PC; apague se não quiser mais.
</details>

## Para estudar o código

O código está todo aqui para você ler, mudar e aprender. Comece por [**Como funciona**](COMO-FUNCIONA.md): o caminho de um
pedido, por onde começar a ler e onde mexer.

| Onde | O que é |
|---|---|
| `jarvis_ilha.py` | O programa que você abre: a ilha e a janela |
| `jarvis/` | As peças: voz, cérebro, mãos, contas, celular |
| `web/` | As telas, em HTML, CSS e JavaScript puros |
| `minhas_funcoes/` | As funções que cada pessoa cria |
| `nucleo.py`, `servico.py` | O programa sem tela, que segue os trabalhos longos |
| `celular/` | O app para Android |
| `instalador/` · `testes/` | O instalador animado · mais de 600 testes |

Para rodar, precisa do [Python 3.12](https://www.python.org/downloads/):

```
git clone https://github.com/ferrreiraferreiro-commits/jarvis-ilha-app.git
cd jarvis-ilha-app
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pythonw jarvis_ilha.py
```

Rodando pelo código, os dados ficam em `dados\`, dentro da pasta do projeto.

Testes: `.venv\Scripts\python -m pip install pytest` e `.venv\Scripts\python -m pytest testes -q`.

## Licença

O Jarvis Ilha foi criado por **Gabriel Yamashita**.

| Pode | Não pode |
|---|---|
| Usar, estudar e mudar | Vender, mudado ou não |
| Criar as suas funções | Cobrar por um serviço que seja só ele |
| Dar uma cópia, de graça | Tirar o crédito de quem criou |

**Quer vender ou usar num produto pago?** Só com a minha autorização por escrito. Mande um e-mail para **fivemxico@gmail.com**.

O texto completo está em [LICENSE](LICENSE) (MIT com a Commons Clause). As bibliotecas que ele usa têm
[as licenças delas](LICENCAS-DE-TERCEIROS.md).

Conhece o outro? O [**Jarvis Free**](https://github.com/ferrreiraferreiro-commits/jarvis-v1-free) tem um rosto 3D e se liga a mais de 30 serviços.

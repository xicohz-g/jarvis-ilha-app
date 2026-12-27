# Como o Jarvis Ilha funciona

Um guia para quem quer estudar o código. Todo arquivo `.py` começa dizendo o que ele faz e por quê: leia essa parte
antes do resto. Os nomes de funções e variáveis estão em português.

O Jarvis Ilha foi criado por **Gabriel Yamashita** ([@criadoordesites](https://instagram.com/criadoordesites)). O código está aqui
como está, sem promessa de versões novas, para você pegar e deixar do seu jeito. Só não pode vender sem autorização
(peça em fivemxico@gmail.com): veja a [licença](LICENSE).

**Não programa?** Abra esta pasta no Claude Code, no Cursor ou em outra IA que mexe em arquivos e peça o que quer. Ela lê o
[AGENTS.md](AGENTS.md), que explica o projeto para ela. Ou use a página **Criar com IA**, nas Configurações do Jarvis.

## A ideia em um minuto

São dois programas no seu PC, que conversam entre si por endereços que só existem dentro dele (`127.0.0.1`):

```
 você fala                                              celular
    │                                                      │
    ▼                                                      ▼  internet (túnel da Cloudflare)
┌──────────────── a ilha ────────────────┐     ┌──────── o núcleo ─────────┐
│ jarvis_ilha.py   janelas, som, atalho  │     │ nucleo.py    porta 8795   │
│ servidor.py      telas e API  (8790)   │◄───►│ gerente.py   trabalhos    │
│ web/             o que você vê         │     │ celular_portao.py  (8797) │
└───────────────┬────────────────────────┘     └───────────┬───────────────┘
                ▼                                          ▼
        Gemini (com a sua chave)          a oficina: o Gemini faz o trabalho
                         │                          │
                         └────► a sua pasta de dados ◄┘
```

- **A ilha** é o que aparece. Fechou, ela some.
- **O núcleo** não tem tela e fica sempre ligado: cuida dos trabalhos longos e do celular. O `servico.py` liga ele com
  o Windows e religa se cair.

Por que dois? Se a tela travar ou for fechada, um trabalho de vinte minutos continua.

## O que tem em cada pasta

| Onde | O que é |
|---|---|
| `jarvis_ilha.py` | O programa que você abre: a ilha e a janela |
| `nucleo.py`, `servico.py` | O programa sem tela, e quem liga ele com o Windows |
| `jarvis/` | As peças: voz, cérebro, mãos, contas, celular. **Quase todo o código em Python está aqui** |
| `web/` | As telas |
| `minhas_funcoes/`, `extensoes.py` | As funções que cada pessoa cria |
| `habilidades/`, `fichas_ia/` | Textos que ensinam um trabalho ao Claude Code e o uso de outras IAs. Não são código |
| `celular/`, `celular-pronto/` | O código do app para Android e o app já montado |
| `instalador/`, `instalacao.py` | O instalador e o que ele faz no final |
| `testes/` | Os testes |

Daqui para baixo, um nome solto como `vez.py` é um arquivo de `jarvis/`.

## O caminho de um pedido

Você aperta Ctrl+Espaço e diz “coloca o volume em 30”:

1. `jarvis_ilha.py` percebe o atalho e chama o servidor.
2. `vez.py` abre uma *vez de falar*. Só existe uma por vez, e a mais nova ganha: é por isso que dá para interromper.
3. `voz.py` grava o microfone e corta sozinho quando você para.
4. `aovivo.py` manda o som para o Gemini Live, que ouve e já responde falando.
5. Se precisa fazer algo, a IA não faz: ela **pede uma ferramenta**. A lista está em `ferramentas.py`.
6. `servidor.py` recebe o pedido e chama quem sabe fazer. Neste caso, `maos.py`.
7. O resultado volta para a IA, ela responde, e a ilha mostra tudo ao vivo por `/api/eventos`.

Pedidos simples escritos no chat nem passam pela IA: `rapido.py` reconhece e faz na hora.

## Por onde começar a ler

Nesta ordem, do menor para o maior:

| Leia | Para entender |
|---|---|
| `onde.py`, `dados.py` | Onde tudo fica guardado e como se grava sem perder nada |
| `ferramentas.py` | O que a IA pode pedir e o texto que diz a ela como se comportar |
| `rapido.py` | Como entender uma frase sem usar IA |
| `vez.py` | Como interromper uma conversa no meio |
| `politica.py` | O que o Claude Code pode fazer sozinho, em cada nível de autonomia, e o que precisa do seu sim |
| `aovivo.py` | Voz ao vivo com o Gemini |
| `fila.py`, `gerente.py`, `projetos.py` | Trabalhos longos que sobrevivem a desligar o PC, e projetos com passos em ordem |
| `memoria.py` | A memória separada por assunto, e como só o que serve vai para a IA |
| `caixa.py`, `caixa_filha.py` | Como uma função roda isolada, sem alcançar senhas nem pastas |
| `tunel.py`, `celular_portao.py` | O celular falando com o PC de qualquer lugar |
| `ligacoes.py`, `web/telefone.js` | Uma conversa por telefone: como a voz da IA entra na ligação e a da pessoa chega nela |
| `servidor.py` | Onde tudo se junta. É o maior: deixe por último |

Os testes em `testes/` também servem de exemplo: cada um mostra uma situação e o que tem que acontecer.

## O resto, por assunto

| Assunto | Arquivos |
|---|---|
| Quem pensa | `cerebro.py` (Gemini por texto), `cerebros.py` (qual IA e a reserva), `pipeline.py` (as que não falam ao vivo) |
| Mexer no PC | `maos.py`, `sistema.py`, `operador.py` (olha a tela e age passo a passo), `superficies.py`, `navegador.py` |
| Sempre ouvindo: responde quando a frase começa pelo nome | `escuta.py` (procura o nome aqui no PC; o que não é com ele é esquecido) |
| Ao vivo na tela, com cursor próprio | `piloto.py` (a conversa e as ações), `mira.py` (acha o botão pelo nome e percebe quando você mexe), `lousa.py` (cursor e desenhos), `piloto_ilha.py` (liga tudo na ilha) |
| Vários monitores, vigia do PC | `telas.py`, `vigia.py` |
| Tela e câmera do celular ao vivo no PC | `espelho.py`, `adb.py` (sem cabo), `web/espelho.js` |
| Cota da IA grátis, cópia de segurança | `cota.py`, `copia.py` |
| Arquivos dele: procurar dentro, criar, arrumar, desfazer | `arquivos.py` |
| Configurações do Windows, tema, desligar | `ajustes_windows.py` |
| Tarefas que se repetem | `rotinas.py` |
| Texto de fora que tenta dar ordens | `fora.py` |
| Usar um app do celular em vários passos | `operador.py` com `superficies.Celular` |
| Ver | `visao.py` |
| As suas funções em Python | `extensoes.py`, `minhas_funcoes/` (cada arquivo vira uma coisa que ele sabe fazer) |
| Funções criadas na conversa | `funcoes.py`, `modelos_funcoes.py` |
| Quem criou e a licença | `creditos.py`, `LICENSE` |
| Trabalhos que o próprio Jarvis faz, com o Gemini | `oficina.py` (pesquisa, escreve os arquivos numa pasta, confere e entrega), `documentos.py` (Word, planilha, PDF), `executores.py` (quem faz) |
| Pôr um vídeo do YouTube para tocar | `videos.py` |
| Trabalhos com o Claude Code, **só quando a pessoa diz “manda pro Claude”** | `redator.py`, `claude_sessao.py`, `executores.py`, `aprovador_mcp.py`, `orcamento.py`, `habilidades/` |
| Outras IAs pelo navegador | `ias.py`, `ias_web.py`, `fichas_ia/` |
| Notas, arquivos, clima | `notas.py`, `conexoes.py` |
| Gmail, Google Agenda, LG ThinQ | `contas.py` |
| Google Drive e Outlook (pelo navegador) | `contas_web.py` |
| Ligações do WhatsApp | `ligacoes.py`, `web/telefone.js` |
| Senhas | `cofre.py` |
| Celular | `celular_voz.py`, `celular_mao.py`, `celular/` (o app, em Java, com as telas em HTML) |
| O que falta instalar no PC, com o botão que resolve | `preparo.py` (Configurações, O que instalar) |
| O Jarvis falando de si | `eu.py`, `ajustar.py`, `iniciativa.py`, `registro.py`, `recursos.py` |
| Telas | `web/`: `app.js` (janela), `config.js` (configurações), `ilha.html`, `cena.js` (a paisagem), `mascote.js` |
| Instalador | `instalador/animado/` (o que você vê, em C#), `instalador/JarvisIlha.iss` (o que copia), `instalacao.py` |

As telas são HTML, CSS e JavaScript puros, sem framework e sem etapa de compilar: mude o arquivo e abra de novo.

O código cita às vezes o *Jarvis X*. É um projeto anterior do autor, que não foi publicado. Sem ele no PC, essas partes
ficam desligadas e não fazem falta.

## Como ele fala ao telefone

O WhatsApp Web faz e recebe chamadas. O Jarvis abre ele escondido, num Chrome só para isso, e põe o `web/telefone.js`
dentro da página antes de ela carregar:

1. A página pede o microfone. Em vez do seu, ela recebe a voz do Jarvis. O microfone do Windows não é tocado.
2. O som da outra pessoa, que iria para a caixa de som, vai também para o `ligacoes.py`, que manda para o Gemini Live.
3. O Gemini responde falando, e essa voz volta para o passo 1.

Quem atende é sempre a IA pronta: o botão de atender só é apertado depois que o Gemini conectou. E ele não consegue
desligar antes de a pessoa ter falado: quem decide é o código (`Chamada.pode_encerrar`), não a IA.

Para mexer sem gastar ligação, `testes/telefone_falso.html` imita a página do WhatsApp.

Não é um caminho oficial. Se o WhatsApp mudar a página, essa parte pode parar até alguém ajustar o código.

## Onde ficam os dados

Numa pasta só, no PC de quem usa. O instalador pergunta qual e grava o caminho em `onde.txt`; o `onde.py` lê. Quem roda
pelo código usa a pasta `dados/`. Nos comentários, `dados/algum-arquivo` quer dizer “dentro dessa pasta”.

| Arquivo | O que tem |
|---|---|
| `estado.json` | Conversa, tarefas, lembretes, ajustes |
| `funcoes.json` | As funções que você criou |
| `fila.db` | Os trabalhos (SQLite) |
| `memoria.db` | O que ele sabe de você, projetos, decisões, erros e como fazer |
| `uso.db` | Quantos pedidos foram à IA grátis e quais modelos estão descansando |
| `copias/` | As cópias de segurança (sem senhas) |
| `versoes_funcoes/` | As versões antigas das suas funções |
| `registro.jsonl` | Tudo que ele fez, uma linha por vez |
| `chave.txt` | A sua chave do Gemini |
| `celular.json` | Os celulares que podem entrar |
| `contas.json` | Quais contas estão ligadas (sem as senhas) |
| `ligacoes.json` | As últimas ligações, com o resumo e a conversa |
| `navegador/`, `navegador-whatsapp/` | As sessões dos sites em que você entrou. Trate como senha: não mande para ninguém |

As senhas do cofre e das contas ficam no Gerenciador de Credenciais do Windows, não nessa pasta.

**Não existe servidor nem banco de dados do Jarvis.** O que sai do PC vai direto para o serviço que você usa:

| Serviço | O que recebe | Quando |
|---|---|---|
| Google Gemini | O que você fala, e a tela ou a foto quando você pede para olhar | Ao conversar |
| Microsoft Edge TTS | O texto que ele vai falar | Quando a voz não vem do Gemini |
| Open-Meteo | A cidade | Ao mostrar o tempo |
| Cloudflare | O tráfego do celular, que passa por ela | Só com o celular ligado |
| ntfy.sh | O endereço do PC, cifrado | Só com o celular ligado |
| Google Gemini, nas ligações | O que você e a outra pessoa dizem | Só com as ligações ligadas |
| WhatsApp | A ligação, como em qualquer chamada | Só com as ligações ligadas |
| O que você conectar | Gmail, Agenda, Drive, Outlook, LG, outras IAs | Só se você conectar |

## Ideias para mexer

- **Uma função só sua:** crie um arquivo em `minhas_funcoes/`. O [guia](minhas_funcoes/LEIA-ME.md) mostra o formato. É o melhor começo.
- **Um comando novo na hora:** copie um exemplo de `rapido.py` e escreva o teste em `testes/test_rapido.py`.
- **Um tipo de trabalho novo:** crie um `.md` em `habilidades/`. Não precisa de código.
- **Uma ferramenta que mexe por dentro do Jarvis:** descreva em `ferramentas.py` e trate o pedido em `servidor.py`.
- **Outra cara:** as cores estão no topo de `web/app.css`, e o robozinho em `web/mascote.js`.

Rode os testes antes e depois: `python -m pytest testes -q`.

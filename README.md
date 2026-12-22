# Jarvis Ilha

Assistente por voz para Windows com um visual diferente: uma **ilha no topo da tela** (sempre por cima, com um
mascotinho que reage) e um **app que sai dela** quando você precisa de mais. Conversa em português usando o
**Gemini** (chave grátis do Google AI Studio).

## O que ele faz
- **Funções que nascem na conversa:** conte que começou triatlo, abelhas ou um curso e ele monta uma parte só disso, com
  campos, metas, contas, gráfico, lembretes e botões. São 74 modelos prontos, e a IA desenha os que não existem. Uma função é
  só dados, nunca código.
- **Nunca te deixa esperando:** fale por cima quando quiser, a fala nova passa na frente. Se a IA ou uma ferramenta demorar ou
  falhar, ele diz isso e já está livre para a próxima.
- **Ilha opcional:** "desativar ilha" tira ela da tela; o Jarvis segue no atalho, na janela e no ícone perto do relógio.
- **Lembra pelo seu Obsidian:** acha a nota pelo assunto, mesmo com outra palavra, sem acento ou transcrita errado, e mostra o mapa
  das suas notas. Nota marcada como sensível (🔒) só entra numa resposta se você perguntar dela.
- **Muda quando você reclama:** "não tô gostando dessa ilha" vira "se quiser, eu tiro". Tamanho da resposta, voz, cor, tema, apelido e
  regras suas mudam na conversa, com desfazer.
- **Só mostra o que tem uso:** cofre, trabalhos, rotinas e o resto entram na barra quando você começa a usar.
- **Uma ilha viva:** a tela inicial é um lugar com o céu da sua cidade agora. Cada função vira um marco e cada trabalho, um barco.
- **Sabe de si mesmo:** "o que você sabe fazer?" responde com o que está ligado, o que falta ligar e o que falhou há pouco.
- **Celular e PC juntos:** "olha isso" abre a câmera do celular e a foto vai só para o PC; no celular você vê a tela e a
  webcam do PC ao vivo e usa o mouse e o teclado dele com o dedo.
- **Gerente de IA:** ele não faz o projeto, manda o Claude Code fazer. Você fala a ideia; ele escreve um prompt
  profissional, pergunta só o que muda o resultado, abre uma sessão do Claude Code (retomável),
  mostra a porcentagem na ilha, repassa as perguntas e os pedidos de aprovação do Claude e entrega o resultado
  (prévia, links, pasta e zip). Página **Trabalhos** no app.
- **Sempre pede o sim** antes de publicar, apagar, mandar mensagem ou comprar — vale também para o Claude Code que
  ele abre (a regra fica no código do Jarvis, num servidor MCP próprio de aprovação).
- **Mãos no PC:** clica, digita e navega pelos programas e sites para fazer o que você pediu, com o botão Parar tudo
  sempre à mão.
- **Na hora:** "abre o navegador", "volume em 30", "fecha a calculadora" são feitos em menos de um segundo, sem IA. Trabalhos grandes rodam em paralelo.
- **Cofre de senhas:** ficam no Gerenciador de Credenciais do Windows e a IA nunca vê. Cada login tem um nível:
  perguntar sempre, permitir uma vez ou regra. Pagamento pergunta toda vez, sem exceção.
- **Usa qualquer IA:** as que têm chave e também as que só existem no navegador, com a sua conta.
- **App para Android** (pasta `celular/`): conversa por voz ao vivo, manda trabalho por voz, texto, link, foto ou
  arquivo, acompanha tudo, aprova com a digital, recebe a entrega e controla o PC. Funciona no 4G por um túnel próprio,
  atende pelos botões de volume e guarda os pedidos quando fica sem internet.
- **Sempre ligado:** um núcleo sem tela abre com o Windows e volta sozinho se cair; PC e celular entram na mesma
  fila (que não se perde ao reiniciar), tudo fica registrado e há um orçamento mensal para recursos pagos.
- **Toma a iniciativa:** quando um trabalho precisa de você, ele fala primeiro e já ouve o seu "sim"/"não" ou a resposta.
  Três jeitos de falar com ele (Configurações → Voz): apertar e falar, segurar para falar, ou voz ativa (conversa contínua).
- **Habilidades em arquivos** (`habilidades/*.md`: site, deploy, vídeo, pesquisa, app, documento, automação) e
  **batimento** a cada 20 min olhando a fila, tarefas paradas e o orçamento.
- **Sabe o que tem à disposição:** mapeia o seu PC (programas instalados, navegadores, IAs locais como Claude Code
  e Ollama, contas que você cadastra) e usa essas coisas sozinho — abre qualquer programa pelo nome e pode pedir
  tarefas ao Claude Code em segundo plano
- **Vários cérebros:** Gemini ao vivo (grátis, padrão), Claude, ChatGPT ou Llama no PC — troque em
  Configurações → Cérebro; se o escolhido falhar, ele volta sozinho para o Gemini
- Conversa **ao vivo** com o Gemini Live: ouve enquanto você fala e responde em voz em menos de 1 s (Ctrl+Espaço para falar)
- Mascote com olhos, cores e acessórios personalizáveis
- Mostra uso do PC (memória, processador, disco)
- Configurações em janela própria: Cérebro, Voz, Rotinas, Atalhos, Conexões e mais
- Fala as respostas com voz neural (Edge TTS)

## Instalar pronto
O instalador (`instalador/JarvisIlha.iss`, Inno Setup) leva o próprio Python, não pede administrador e, se achar uma cópia antiga, traz os
dados dela. Na primeira abertura ele pede seu nome e a chave grátis do Gemini.

## Instalar pelo código
1. Instale o **Python 3.12** (python.org, marque "Add Python to PATH").
2. Nesta pasta, abra o terminal e rode:
   ```
   py -3.12 -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```
3. Pegue sua chave grátis em https://aistudio.google.com/apikey e salve num arquivo `dados\chave.txt`
   (só a chave, uma por linha — dá para colocar duas). Ou use a variável de ambiente `GEMINI_API_KEY`.
4. Abra: `.venv\Scripts\pythonw jarvis_ilha.py`
5. Para ele abrir com o Windows e ficar sempre ligado: `.venv\Scripts\python servico.py instalar`
   (desfazer: `servico.py remover`). Para o gerente funcionar, o Claude Code precisa estar instalado e logado
   (`claude` e depois `/login` no terminal).

## Celular
1. Gere o APK (veja [celular/LEIA-ME.md](celular/LEIA-ME.md)) e instale no Android 11 ou mais novo.
2. Baixe o `cloudflared.exe` (site da Cloudflare) e coloque em `dados\bin\`.
3. No PC: Configurações → Celular e agendas → ligue o acesso → Parear um celular, e leia o QR com o app.

O PC abre um túnel temporário da Cloudflare. O endereço muda, então ele é publicado **cifrado** com a chave do seu celular
no ntfy.sh. Sem a chave do QR ninguém entra, e você tira o acesso de um celular no PC quando quiser.

## Navegador
Para usar sites e IAs do navegador ele controla o Edge ou o Chrome instalado, num perfil só dele.

## Opcional
Algumas conexões (WhatsApp, Gmail/Agenda, rosto, app antigo do celular) usam o motor do Jarvis X quando ele está instalado
na pasta vizinha `jarvis-x`. Sem ele, o resto funciona normalmente.

## Testes
```
.venv\Scripts\python -m pytest testes -q
```

## Licença
MIT — veja [LICENSE](LICENSE).

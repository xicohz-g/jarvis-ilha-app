# Jarvis Ilha

Assistente por voz para Windows com um visual diferente: uma **ilha no topo da tela** (sempre por cima, com um
mascotinho que reage) e um **app que sai dela** quando você precisa de mais. Conversa em português usando o
**Gemini** (chave grátis do Google AI Studio).

## O que ele faz
- **Sabe o que tem à disposição:** mapeia o seu PC (programas instalados, navegadores, IAs locais como Claude Code
  e Ollama, contas que você cadastra) e usa essas coisas sozinho — abre qualquer programa pelo nome e pode pedir
  tarefas ao Claude Code em segundo plano
- **Vários cérebros:** Gemini ao vivo (grátis, padrão), Claude, ChatGPT ou Llama no PC — troque em
  Configurações → Cérebro; se o escolhido falhar, ele volta sozinho para o Gemini
- Conversa **ao vivo** com o Gemini Live: ouve enquanto você fala e responde em voz em menos de 1 s (Ctrl+Espaço para falar)
- Mascote com olhos, cores e acessórios personalizáveis
- Mostra uso do PC (memória, processador, disco) e ajuda a limpar
- Configurações em janela própria: Cérebro, Voz, Rotinas, Atalhos, Conexões e mais
- Fala as respostas com voz neural (Edge TTS)

## Instalar
1. Instale o **Python 3.12** (python.org, marque "Add Python to PATH").
2. Nesta pasta, abra o terminal e rode:
   ```
   py -3.12 -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```
3. Pegue sua chave grátis em https://aistudio.google.com/apikey e salve num arquivo `dados\chave.txt`
   (só a chave, uma por linha — dá para colocar duas). Ou use a variável de ambiente `GEMINI_API_KEY`.
4. Abra: `.venv\Scripts\pythonw jarvis_ilha.py`

## Opcional
Algumas conexões (WhatsApp, Gmail/Agenda, rosto, celular) usam o motor do Jarvis X quando ele está instalado
na pasta vizinha `jarvis-x`. Sem ele, o resto funciona normalmente.

## Testes
```
.venv\Scripts\python -m pytest testes -q
```

## Licença
MIT — veja [LICENSE](LICENSE).

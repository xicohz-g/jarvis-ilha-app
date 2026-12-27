# App do Jarvis Ilha para Android

Fala com o núcleo do PC por uma ligação só (WebSocket), com chave própria de cada celular e prova dos dois lados.

- `app/src/main/java`: motor nativo (ligação, voz, botões de volume, avisos, fila sem internet, digital).
- `app/src/main/assets`: a tela.
- `teste/teste.js`: faz o papel do Android para abrir a tela no navegador do PC. Não entra no APK.

## Gerar

JDK 17, Android SDK 35 e Gradle: `gradle testDiretoReleaseUnitTest assembleRelease`. Saem dois APKs em `app/build/outputs/apk`:
`direto` instala tocando no arquivo; `cabo` é o completo: também lê mensagens e mexe na tela. O Android só aceita esse pelo adb, e o Jarvis faz isso sem fio
(Configurações, Celular e agendas, Sem cabo; precisa da Depuração sem fio do Android 11 ou mais novo). Os dois mostram a tela do celular no PC
depois do sim do Android; tocar e escrever nele precisa do completo ou da Depuração sem fio.
Sem a pasta de assinatura (fora do repositório) use `assembleDebug`.

## Usar

1. Instale o APK.
2. No PC: Configurações, Celular e agendas. Ligue o acesso e toque em Parear um celular.
3. No app: Ler o QR do PC.

Letra Rubik (SIL Open Font License 1.1, licença dentro do próprio arquivo da fonte).

# Bibliotecas de outras pessoas

O instalador leva junto o Python e as bibliotecas que o Jarvis Ilha usa. Cada uma continua com a licença dela, que está em
`runtime\Lib\site-packages\<nome>.dist-info`. A licença do Jarvis Ilha não muda nem limita nenhuma delas.

As que pedem um aviso:

| Biblioteca | Licença | Código-fonte |
|---|---|---|
| PySide6 e Qt 6 (janelas e páginas) | [LGPL 3](https://www.gnu.org/licenses/lgpl-3.0.html) | <https://code.qt.io/cgit/pyside/pyside-setup.git> e <https://download.qt.io/official_releases/qt/> |
| Chromium, dentro do Qt WebEngine | BSD e outras | <https://code.qt.io/cgit/qt/qtwebengine.git> |
| FFmpeg, dentro do Qt Multimedia | LGPL 2.1 | <https://ffmpeg.org> |
| edge-tts (voz) | LGPL 3 | <https://github.com/rany2/edge-tts> |
| certifi | MPL 2.0 | <https://github.com/certifi/python-certifi> |

As bibliotecas LGPL ficam em arquivos separados em `runtime\Lib\site-packages`. Você pode trocar qualquer uma por outra versão, com
`runtime\python.exe -m pip install --upgrade <nome>`.

O `bin\cloudflared.exe`, usado para ligar o celular, é da Cloudflare (Apache 2.0): <https://github.com/cloudflare/cloudflared>.

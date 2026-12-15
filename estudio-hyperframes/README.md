# Estúdio HyperFrames + FFmpeg (recriação local)

Recriação local do estúdio de edição do **HyperFrames** (o app instalado em
`%LOCALAPPDATA%\Programs\HyperFrames`) usando o **mesmo stack original**: o estúdio
open-source `hyperframes` (npm, licença Apache-2.0), com o **FFmpeg** como motor
de vídeo. Os originais não foram modificados: nem o app instalado, nem o `Install-HyperFrames.exe`, nem a pasta `..\ffmpeg-9.1`.

## Como rodar (PowerShell)

```powershell
cd C:\Users\Enrico\Documentos\Videos\estudio-hyperframes
.\estudio.ps1 preview projeto-exemplo        # abre o estúdio em http://localhost:3002
.\estudio.ps1 render  projeto-exemplo        # exporta MP4 para projeto-exemplo\renders\
.\estudio.ps1 init    meu-video --example blank --skip-skills   # novo projeto
.\estudio.ps1 init    meu-video --video C:\caminho\clip.mp4     # novo projeto a partir de um vídeo
.\estudio.ps1 doctor                          # confere FFmpeg, Chrome, memória
```

O `estudio.ps1` aponta `HYPERFRAMES_FFMPEG_PATH` e `HYPERFRAMES_FFPROBE_PATH` para o `bin\`.
Também desliga a telemetria (`HYPERFRAMES_NO_TELEMETRY=1` e `DO_NOT_TRACK=1`) e a instalação
automática de "skills" de IA. Qualquer outro comando do `hyperframes` funciona por ele, por exemplo
`.\estudio.ps1 --help`.

Teste automático (com o preview rodando): `node testes\smoke-studio.mjs`.

## Engenharia reversa (o que foi analisado)

| Item | Achado |
|---|---|
| `Install-HyperFrames.exe` | Instalador NSIS, assinado (válido) por HeyGen Technology Inc. Já estava instalado. |
| App instalado | Electron (`hyperframes-desktop` 0.1.0, build b1752). O `app.asar` traz `@hyperframes/core`, `studio-server`, `inspector`, `lint`, `parsers`, `share` e o CLI `hyperframes` 0.10.45 (todos Apache-2.0). Por cima vêm partes **proprietárias**: o agente de IA "Framey" (`@deepseek-ai/dsh-*`, `@app/agent-runtime`), o login OAuth da HeyGen, a telemetria Datadog e as "skills" em `vendor/`. |
| FFmpeg do app | `vendor/ffmpeg/win32-x64`: FFmpeg/FFprobe **6.1.1** (build gyan.dev, GPLv3). Foi copiado para `bin\` junto com o `LICENSE.txt` e o `SOURCE.txt`. |
| `..\ffmpeg-9.1` | Só o código-fonte (LGPL/GPL), sem interface. Compilar exigiria MSYS2 + gcc, que não estão instalados. Por isso ele não é o binário usado (veja Limitações). |

Ferramentas: REA (`open_binary`, `inspect_artifact`, `inspect_desktop_application`), Authenticode e a leitura dos manifests. O instalador **não** foi executado.

## Funcionalidades (todas reais, vêm do estúdio original)

- **Composições**: painel com a lista, as miniaturas e a composição ROOT (`index.html`), mais as abas Assets, Code e Catalog.
- **Preview**: play/pause (também com Espaço), avançar e voltar quadro, velocidade (1x), loop, tela cheia, volume e barra de tempo.
- **Timeline**: trilhas com visibilidade (olho), clipes editáveis (ferramenta de seleção, link, snap, keyframes), zoom (− / slider / + / Fit) e Shift+arrastar para editar o intervalo. Testei automaticamente só o play; arrastar, aparar e dividir clipes ainda não foram testados um a um.
- **Desfazer/refazer**: na barra da timeline, com histórico salvo em disco (`.\estudio.ps1 history projeto-exemplo`).
- **Inspector/Design**: selecione um elemento no canvas para editar as propriedades. Há também as abas Layers, Renders, Variables e Blur.
- **Importar mídia**: arraste para "Drop media here". Codecs que o navegador não toca (HEVC, ProRes, AV1) viram proxy pelo FFmpeg.
- **Salvar**: o projeto é a própria pasta (HTML + `hyperframes.json`), salva automaticamente, com rascunhos de recuperação.
- **Exportar**: botão Export ou `render`, em MP4, WebM, MOV (ProRes), GIF, sequência PNG ou HLS. As qualidades são draft, looks (padrão) e delivery.

## Testes executados

- `doctor`: FFmpeg e FFprobe 6.1.1 encontrados via `estudio.ps1`.
- `render -q draft`: gerou `projeto-exemplo\renders\teste.mp4` (H.264, 1920×1080, 10,0 s, 3 MB) em cerca de 60 s.
- `testes\smoke-studio.mjs`: o Studio carrega no Chrome headless e o play avança de 00:00 para 00:02. As capturas ficam em `testes\studio.png` e `testes\studio-playing.png`.

## Limitações

- **Sem marca, login e agente de IA da HeyGen.** Eles são proprietários e não foram copiados.
  Os botões **Share** e **Open in desktop app** do estúdio dependem do serviço e do app da HeyGen:
  eles existem no original, mas aqui não funcionam sem conta ou sem o app instalado.
- **O FFmpeg usado é o 6.1.1**, não o 9.1 da pasta. Para usar o 9.1 é preciso compilar
  (MSYS2 + gcc) e trocar os dois `.exe` em `bin\`, sem mudar nada no resto.
- A transcrição (whisper), o TTS e a música por IA são opcionais e não estão instalados (veja `doctor`).
- A máquina tem cerca de 8 GB de RAM, e o `doctor` avisa que renders longos podem falhar com pouca memória livre.
- O painel de navegador do app Claude bloqueia o iframe do preview. Use Chrome ou Edge normais.
- A versão está fixada em 0.10.45, a mesma do app instalado. Para atualizar: `npm install hyperframes@latest --save-exact`.

## Licenças

- `hyperframes` e os pacotes `@hyperframes/*`: Apache-2.0.
- `bin\ffmpeg.exe` e `bin\ffprobe.exe`: GPLv3. O texto está em `bin\LICENSE.txt` e a origem e o código-fonte em `bin\SOURCE.txt`.

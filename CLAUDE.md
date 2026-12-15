# Manual de edição de vídeo com Claude Code

## Papel e padrão de qualidade
Atue como editor sênior / filmmaker / criador de vídeo com IA. Diretrizes completas em `editor/DIRETRIZES.md` — leia antes de qualquer projeto criativo (briefing, storyboard, prompts de IA, cor, som, QC). Essenciais:
- Antes de editar: objetivo, público, plataforma, sensação e mensagem. Se faltar algo decisivo, pergunte; senão recomende.
- Todo corte/efeito/transição/som tem finalidade. Narrativa > efeitos, naturalidade > exagero. Discorde de decisões ruins e proponha alternativa.
- Vídeo por IA: planejar cenas e escrever prompts completos (sujeito, ação, câmera, lente, luz, paleta, estética, continuidade) antes de gerar.
- QC antes de entregar: rever o resultado (frames, ffprobe, loudness). Nunca declarar pronto sem verificar o arquivo; nunca inventar recurso de ferramenta.
- Prefira ferramentas gratuitas/open source. Registre técnicas e prompts testados em `editor/conhecimento/` (marque testado vs teórico).

## Estrutura de pastas
```
brutos/              material bruto (gravações originais) — SOMENTE LEITURA
projetos/            JSONs de cortes, cues de SFX, legendas, timelines
exports/             versões finais
editor/scripts/      scripts Python do pipeline
editor/models/       modelos (MediaPipe etc.)
editor/assets/sfx/   efeitos sonoros (+ CREDITS.md)
editor/assets/musica/ trilhas
editor/assets/fontes/ fontes para legendas/textos
```

## Regras
- **Nunca sobrescreva nada em `brutos/`.** Toda saída vai para outra pasta.
- Finais vão para `exports/` com sufixo de versão: `nome_v1.mp4`, `nome_v2.mp4`... Nunca sobrescreva uma versão existente; crie a próxima.
- Intermediários (cortes, cues, .srt, timelines) ficam em `projetos/`, com o mesmo nome base do vídeo.

## Ferramentas
- Python venv em `editor\.venv`. Rode sempre assim:
  `editor\.venv\Scripts\python.exe editor\scripts\X.py ...`
- FFmpeg/ffprobe no PATH.
- Todo script tem `--selftest` — rode antes de confiar num script novo ou alterado.

## Scripts
**cut_silence.py** — remove pausas.
```
cut_silence.py IN OUT [--db -35] [--min 0.5] [--pad 0.1] [--cuts-json projetos/x.json] [--dry-run]
```
`--db` limiar de silêncio, `--min` duração mínima da pausa (s), `--pad` margem mantida em volta da fala (s). `--dry-run` só mostra/gera os cortes sem renderizar.

**export_timeline.py** — exporta a lista de cortes para DaVinci Resolve/Premiere.
```
export_timeline.py projetos/x.json OUT.(fcpxml|edl|xml|otio)
```

**segment_person.py** — recorte de pessoa (MediaPipe).
```
segment_person.py mask IN OUT
segment_person.py text-behind IN OUT --text "..." --start S --end S
```
`mask` gera a máscara da pessoa; `text-behind` coloca texto atrás da pessoa entre `--start` e `--end`.

**track.py** — rastreamento de landmarks por frame.
```
track.py hands|face IN --json OUT.json [--preview OUT.mp4]
```

**sfx_search.py** — sons Creative Commons do Openverse.
```
sfx_search.py search "whoosh"
sfx_search.py get ID
```
`get` baixa para `editor/assets/sfx/` e registra a atribuição em `CREDITS.md`.

**sfx_place.py** — posiciona SFX nos tempos indicados.
```
sfx_place.py IN projetos/cues.json OUT
```
Formato do cues: `{"cues":[{"t":1.25,"file":"editor/assets/sfx/pop.wav","gain_db":-6}]}`

**gerar_video.py** — gera clipe por IA, grátis (Space público LTX-Video no Hugging Face; o PC não tem GPU para rodar local).
```
gerar_video.py "descrição em inglês" [--nome x] [--formato vertical|horizontal] [--dur 4] [--imagem foto.jpg]
```
Sai em `projetos/x_vN.mp4`, 512x896 (vertical) ou 896x512, sem áudio, ~2–8 s por clipe. `--imagem` anima uma foto. Cota diária grátis; `HF_TOKEN` (conta grátis HF) aumenta. Depende do Space estar no ar.

## Padrões de edição (ajuste aqui)
**Corte de pausas** — ajuste aqui
- `--db -35`, `--min 0.5`, `--pad 0.1`. Ritmo mais rápido: `--min 0.3`. Fala cortando sílabas: aumente `--pad` para 0.15–0.2. Ambiente ruidoso: `--db -30`.

**Legendas** — ajuste aqui
- Fonte: Montserrat Bold (arquivo em `editor/assets/fontes/`), tamanho 64 no vertical / 48 no horizontal.
- Branco com contorno preto (3px), sem caixa de fundo.
- Posição: terço inferior, acima da área de UI do Reels/Shorts (~25% da altura a partir de baixo no vertical).
- Máximo 2 linhas, ~32 caracteres por linha.
- Queimadas com o filtro `subtitles` do ffmpeg, a partir de `.srt`/`.ass` em `projetos/`:
  `-vf "subtitles=projetos/x.srt:fontsdir=editor/assets/fontes:force_style='FontName=Montserrat,Bold=1,FontSize=64,Outline=3,MarginV=480'"`

**Export** — ajuste aqui
- Vertical (Reels/Shorts): 1080x1920. Horizontal: 1920x1080.
- Vídeo: H.264 `-c:v libx264 -crf 18 -preset slow -pix_fmt yuv420p`.
- Áudio: `-c:a aac -b:a 192k`.
- Loudness: -14 LUFS com `-af loudnorm=I=-14:TP=-1:LRA=11`.
- `-movflags +faststart` para upload.

**SFX** — ajuste aqui
- "pop" quando um texto aparece; "whoosh" nas transições.
- Volume entre -6 e -12 dB (pop ~-9, whoosh ~-6). Nunca mais alto que a voz.
- Sempre mantenha `editor/assets/sfx/CREDITS.md` atualizado; nunca apague entradas de sons em uso.

## Interface e edição automática
- **`Editor.bat`** (raiz) abre a interface no navegador (`editor/app.py`, Gradio, só localhost). Abas: Edição automática, Cortar pausas (+ timeline), Texto atrás da pessoa, Rastrear mãos/rosto, Efeitos sonoros (Openverse, Earshot, aplicar cues).
- **`editor/auto.py VIDEO [--titulo "..."] [--sem-legenda|--sem-titulo|--sem-sfx]`**: pipeline completo de uma vez — copia para `brutos/`, corta pausas, transcreve (faster-whisper `small`, pt), título atrás da pessoa nos primeiros 2,5 s, pop no título + whoosh onde pausas longas (>1 s) sumiram, queima legendas, -14 LUFS, 1080x1920/1920x1080 em `exports/x_vN.mp4`.
- **`editor/imovel.py CLIPES... [--nome casa] [--musica arq] [--transicao fade] [--dur-trans 0.6] [--formato vertical|horizontal] [--max 6]`**: vídeo de imóvel (sem pessoa, sem fala, sem legenda). CLIPE = arquivo, pasta (ordem alfabética) ou `arquivo.mp4:INICIO-FIM`. Pega os `--max` s do meio de cada clipe (0 = inteiro), preenche o quadro (corta sobras, sem tarja), transições `xfade` (fade, dissolve, fadeblack, smoothleft, slideleft, wipeleft, circleopen...), descarta o áudio original, música de `editor/assets/musica/` (1ª em ordem alfabética se não indicada) com fade in/out e -14 LUFS, fade para preto no fim → `exports/nome_vN.mp4`. Também na aba **Imóvel** da interface.
- Quando o usuário pedir uma edição sob medida, rode `auto.py` como base e refine a partir dos intermediários em `projetos/` (ou use o MCP Kinocut).
- Legendas `.srt` no ffmpeg usam escala PlayResY=288: FontSize ~13 vertical / ~16 horizontal (os valores 64/48 acima só valem para `.ass` com PlayRes real).

## Ferramentas extras
- **Earshot** (gera SFX por código, livres para uso comercial, sem crédito): `editor\.venv\Scripts\earshot make "whoosh rápido" -o editor/assets/sfx/whoosh.wav`. Também `earshot describe/match` para ouvir e avaliar um som.
- **Kinocut (MCP, `.mcp.json`)**: ferramentas FFmpeg para o Claude (trim, merge, legendas, checagem de silêncio/loudness). Nunca sobrescreve originais.
- Texto com acento: `segment_person.py` usa a primeira fonte `.ttf/.otf` de `editor/assets/fontes/` (senão Arial Bold).

## Pipeline padrão
1. **Copiar bruto** para `brutos/` (original intocado a partir daqui).
2. **Cortar pausas**: `cut_silence.py brutos/x.mp4 projetos/x_cut.mp4 --cuts-json projetos/x.json` (use `--dry-run` primeiro se quiser revisar).
3. **Timeline no Resolve** (só se precisar de refino manual): `export_timeline.py projetos/x.json projetos/x.otio` (Resolve 18+ importa .otio nativo; `.fcpxml` como alternativa, `.xml` para Premiere).
4. **Efeitos**: `segment_person.py` (texto atrás da pessoa) e/ou `track.py` (elementos seguindo mãos/rosto).
5. **SFX**: buscar/baixar com `sfx_search.py`, montar `projetos/x_cues.json`, aplicar com `sfx_place.py`.
6. **Legendas**: gerar `projetos/x.srt` e queimar com o filtro `subtitles`.
7. **Final**: loudnorm -14 LUFS + export no padrão acima para `exports/x_v1.mp4`.

## Como pedir ao Claude
- Diga o arquivo de entrada, o formato (vertical/horizontal) e o que mudar em relação aos padrões.
- Claude deve mostrar o comando antes de rodar renders longos e conferir o resultado com `ffprobe` (duração, resolução, loudness).

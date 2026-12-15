"""Interface local do editor. Abra com: editor\\.venv\\Scripts\\python.exe editor\\app.py  (ou Editor.bat)"""
import json
import os
import subprocess
import sys

import gradio as gr

import auto
import imovel

ED = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
S = lambda name: os.path.join(ED, "scripts", name)
PROJ = os.path.join(auto.ROOT, "projetos")


def sh(cmd):
    p = subprocess.run(list(map(str, cmd)), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (p.stdout + ("\n" + p.stderr[-1500:] if p.returncode else "")).strip()


def out_path(video, suffix, ext=".mp4"):
    os.makedirs(PROJ, exist_ok=True)
    stem = os.path.splitext(os.path.basename(video))[0].replace(" ", "_")
    return os.path.join(PROJ, f"{stem}_{suffix}{ext}")


def auto_edit(video, titulo, legenda, com_titulo, sfx, progress=gr.Progress()):
    if not video:
        raise gr.Error("Envie um vídeo primeiro.")
    logs = []
    log = lambda m: (logs.append(m), progress(0, desc=m[:80]))
    try:
        final = auto.edit(video, titulo or None, legenda, com_titulo, sfx, log=log)
    except Exception as e:
        raise gr.Error(f"{e}\n\n" + "\n".join(logs[-5:]))
    return final, "\n".join(logs)


def imovel_edit(files, nome, trans, t, max_s, formato, musica):
    if not files:
        raise gr.Error("Envie os clipes primeiro.")
    logs = []
    try:
        final = imovel.edit([getattr(f, "name", f) for f in files], nome or "imovel",
                            os.path.join(imovel.MUSICA_DIR, musica) if musica else None,
                            trans, t, None if formato == "auto" else formato, max_s, log=logs.append)
    except (Exception, SystemExit) as e:
        raise gr.Error(f"{e}\n\n" + "\n".join(logs[-5:]))
    return final, "\n".join(logs)


def text_behind(video, text, start, end):
    out = out_path(video, "texto")
    return out, sh([PY, S("segment_person.py"), "text-behind", video, out, "--text", text, "--start", start, "--end", end])


def mask(video):
    out = out_path(video, "mascara")
    return out, sh([PY, S("segment_person.py"), "mask", video, out])


def track(video, mode):
    js, prev = out_path(video, mode, ".json"), out_path(video, f"{mode}_preview")
    log = sh([PY, S("track.py"), mode, video, "--json", js, "--preview", prev])
    return prev, js, log


def cut(video, db, mn, pad):
    out, js = out_path(video, "cut"), out_path(video, "cut", ".json")
    return out, js, sh([PY, S("cut_silence.py"), video, out, "--db", db, "--min", mn, "--pad", pad, "--cuts-json", js])


def timeline(cuts_json, fmt):
    out = os.path.splitext(cuts_json)[0] + fmt
    log = sh([PY, S("export_timeline.py"), cuts_json, out])
    return (out if os.path.exists(out) else None), log


def sfx_search(q):
    return sh([PY, S("sfx_search.py"), "search", q, "--n", 15])


def sfx_get(sid):
    return sh([PY, S("sfx_search.py"), "get", sid.strip()])


def earshot(desc, name):
    out = os.path.join(auto.SFX_DIR, (name or "earshot").strip().replace(" ", "_") + ".wav")
    log = sh([os.path.join(os.path.dirname(PY), "earshot"), "make", desc, "-o", out])
    return (out if os.path.exists(out) else None), log


def sfx_place(video, cues):
    json.loads(cues)  # valida antes de rodar
    cj = out_path(video, "cues", ".json")
    open(cj, "w", encoding="utf-8").write(cues)
    out = out_path(video, "sfx")
    return out, sh([PY, S("sfx_place.py"), video, cj, out])


def sfx_list():
    return "\n".join(f for f in sorted(os.listdir(auto.SFX_DIR)) if f.lower().endswith((".mp3", ".wav", ".ogg", ".flac")))


# Visual: sala de corte escura (grafite azulado) com âmbar de "tally"/timecode como único destaque.
GRAFITE = gr.themes.Color(c50="#F3F4F7", c100="#E4E6EC", c200="#C9CDD7", c300="#A3A9B7", c400="#7D8495", c500="#5D6474",
                          c600="#454B59", c700="#333844", c800="#262A33", c900="#1D2027", c950="#16181E")
AMBAR = gr.themes.Color(c50="#FFF8EB", c100="#FEEDC7", c200="#FDDA8A", c300="#FBC44F", c400="#F5B13A", c500="#E89A1E",
                        c600="#C77A12", c700="#9F5B12", c800="#834816", c900="#6E3C17", c950="#3F1F08")
THEME = gr.themes.Base(
    primary_hue=AMBAR, secondary_hue=AMBAR, neutral_hue=GRAFITE, radius_size=gr.themes.sizes.radius_md,
    font=[gr.themes.GoogleFont("Manrope"), "Segoe UI", "sans-serif"],
    font_mono=[gr.themes.GoogleFont("JetBrains Mono"), "Consolas", "monospace"],
).set(
    body_background_fill_dark="#16181E", background_fill_primary_dark="#1D2027", background_fill_secondary_dark="#16181E",
    block_background_fill_dark="#1D2027", block_border_color_dark="#2C313B", block_border_width="1px",
    block_label_background_fill_dark="#1D2027", block_label_text_color_dark="#A3A9B7", block_title_text_color_dark="#C9CDD7",
    input_background_fill_dark="#16181E", input_border_color_dark="#333844", input_border_color_focus_dark="#F5B13A",
    body_text_color_dark="#E4E6EC", body_text_color_subdued_dark="#7D8495", border_color_primary_dark="#2C313B",
    button_primary_background_fill_dark="#F5B13A", button_primary_background_fill_hover_dark="#FBC44F",
    button_primary_text_color_dark="#1F1404", button_primary_border_color_dark="#F5B13A",
    button_secondary_background_fill_dark="#262A33", button_secondary_background_fill_hover_dark="#333844",
    button_secondary_text_color_dark="#E4E6EC", button_secondary_border_color_dark="#3A3F4B",
    checkbox_background_color_selected_dark="#F5B13A", checkbox_border_color_selected_dark="#F5B13A",
    slider_color_dark="#F5B13A", color_accent_soft_dark="#3F2A0C",
)
CSS = """
.gradio-container { max-width: 1240px !important; margin: 0 auto !important; padding: 28px 28px 56px !important; }
#topo { display: flex; align-items: baseline; justify-content: space-between; flex-wrap: wrap; gap: 8px 24px;
        padding: 4px 2px 20px; border-bottom: 1px solid #2C313B; margin-bottom: 8px; }
#topo h1 { font-size: 1.5rem; font-weight: 800; letter-spacing: -0.02em; margin: 0; color: #F3F4F7;
           display: flex; align-items: center; gap: 12px; }
#topo h1::before { content: ""; width: 10px; height: 10px; border-radius: 50%; background: #F5B13A;
                   box-shadow: 0 0 0 4px rgba(245,177,58,.16); }
#topo p { margin: 0; color: #7D8495; font-size: .875rem; }
#topo code { color: #C9CDD7; background: #1D2027; border: 1px solid #2C313B; padding: 1px 6px; border-radius: 4px; }
.tab-wrapper button[role="tab"] { font-weight: 600; font-size: .9rem; color: #7D8495; padding: 12px 16px; }
.tab-wrapper button[role="tab"][aria-selected="true"] { color: #F3F4F7; }
.tab-wrapper button[role="tab"][aria-selected="true"]::after { background: #F5B13A !important; height: 2px !important; }
.intro p { color: #A3A9B7; font-size: .925rem; margin: 6px 0 4px; max-width: 72ch; }
.secao h3 { font-size: 1rem; font-weight: 700; color: #E4E6EC; margin: 18px 0 2px; }
.secao p { color: #7D8495; font-size: .85rem; margin: 0; }
.log textarea { font-family: "JetBrains Mono", Consolas, monospace !important; font-size: 12.5px !important;
                line-height: 1.55 !important; color: #A3A9B7 !important; }
button.primary { font-weight: 700; letter-spacing: .01em; }
:focus-visible { outline: 2px solid #F5B13A !important; outline-offset: 2px; }
"""
FORCA_ESCURO = "() => { document.body.classList.add('dark'); }"


def log_box(lines=8, label="Log"):
    return gr.Textbox(label=label, lines=lines, max_lines=lines * 2, elem_classes="log")


def secao(titulo, sub=""):
    gr.Markdown(f"### {titulo}" + (f"\n\n{sub}" if sub else ""), elem_classes="secao")


def intro(texto):
    gr.Markdown(texto, elem_classes="intro")


with gr.Blocks(title="Editor de Vídeo") as app:
    gr.HTML("<div id='topo'><h1>Editor de Vídeo</h1>"
            "<p>Originais em <code>brutos/</code>, intermediários em <code>projetos/</code>, finais em <code>exports/</code></p></div>")

    with gr.Tab("Edição automática"):
        intro("Corta as pausas, transcreve e legenda, põe o título atrás da pessoa, adiciona efeitos sonoros "
              "e entrega no volume e formato de Reels/YouTube.")
        with gr.Row(equal_height=False):
            with gr.Column():
                v = gr.Video(label="Seu vídeo")
                titulo = gr.Textbox(label="Título de abertura", placeholder="Vazio usa as primeiras palavras da fala")
                with gr.Row():
                    leg, tit, sf = gr.Checkbox(True, label="Legendas"), gr.Checkbox(True, label="Título atrás da pessoa"), gr.Checkbox(True, label="Efeitos sonoros")
                go = gr.Button("Editar vídeo", variant="primary", size="lg")
            with gr.Column():
                vout = gr.Video(label="Resultado")
                lout = log_box(10)
        go.click(auto_edit, [v, titulo, leg, tit, sf], [vout, lout])

    with gr.Tab("Imóvel"):
        intro("Monta os clipes na ordem enviada, usa o trecho do meio de cada um, liga com transições e põe música a -14 LUFS. "
              "Sem o áudio original e sem legenda.")
        with gr.Row(equal_height=False):
            with gr.Column():
                ic = gr.File(label="Clipes", file_count="multiple", file_types=["video"])
                inome = gr.Textbox(label="Nome do imóvel", value="imovel")
                with gr.Row():
                    itr = gr.Dropdown(["fade", "dissolve", "fadeblack", "smoothleft", "slideleft", "wipeleft", "circleopen"], value="fade", label="Transição")
                    ifmt = gr.Dropdown(["auto", "vertical", "horizontal"], value="auto", label="Formato")
                with gr.Row():
                    idt, imax = gr.Number(0.6, label="Duração da transição (s)"), gr.Number(6, label="Máx. por clipe (s, 0 = inteiro)")
                imus = gr.Dropdown(sorted(f for f in os.listdir(imovel.MUSICA_DIR) if not f.endswith(".md")), label="Música")
                ib = gr.Button("Montar vídeo", variant="primary", size="lg")
            with gr.Column():
                iout, ilog = gr.Video(label="Resultado"), log_box(10)
        ib.click(imovel_edit, [ic, inome, itr, idt, imax, ifmt, imus], [iout, ilog])

    with gr.Tab("Cortar pausas"):
        with gr.Row(equal_height=False):
            with gr.Column():
                v2 = gr.Video(label="Vídeo")
                with gr.Row():
                    db, mn, pad = gr.Number(-35, label="Limiar (dB)"), gr.Number(0.5, label="Pausa mínima (s)"), gr.Number(0.1, label="Margem (s)")
                b = gr.Button("Cortar pausas", variant="primary", size="lg")
            with gr.Column():
                o2 = gr.Video(label="Resultado")
                j2 = gr.File(label="Lista de cortes (JSON)")
                l2 = log_box(6)
        b.click(cut, [v2, db, mn, pad], [o2, j2, l2])
        secao("Exportar timeline", "Abra os cortes no DaVinci Resolve, Premiere ou Final Cut para ajustar à mão.")
        with gr.Row(equal_height=False):
            with gr.Column():
                fmt = gr.Dropdown([".otio", ".fcpxml", ".xml", ".edl"], value=".otio", label="Formato")
                bt = gr.Button("Exportar timeline")
            with gr.Column():
                ft, lt = gr.File(label="Timeline"), log_box(3)
        bt.click(timeline, [j2, fmt], [ft, lt])

    with gr.Tab("Texto atrás da pessoa"):
        with gr.Row(equal_height=False):
            with gr.Column():
                v3 = gr.Video(label="Vídeo")
                txt = gr.Textbox(label="Texto")
                with gr.Row():
                    st, en = gr.Number(0, label="Início (s)"), gr.Number(3, label="Fim (s)")
                with gr.Row():
                    b3, bm = gr.Button("Aplicar texto", variant="primary", size="lg"), gr.Button("Só gerar máscara", size="lg")
            with gr.Column():
                o3, l3 = gr.Video(label="Resultado"), log_box(6)
        b3.click(text_behind, [v3, txt, st, en], [o3, l3])
        bm.click(mask, [v3], [o3, l3])

    with gr.Tab("Rastrear mãos e rosto"):
        with gr.Row(equal_height=False):
            with gr.Column():
                v4 = gr.Video(label="Vídeo")
                mode = gr.Radio([("Rosto", "face"), ("Mãos", "hands")], value="face", label="O que rastrear")
                b4 = gr.Button("Rastrear", variant="primary", size="lg")
            with gr.Column():
                o4, j4, l4 = gr.Video(label="Prévia"), gr.File(label="Pontos por frame (JSON)"), log_box(6)
        b4.click(track, [v4, mode], [o4, j4, l4])

    with gr.Tab("Efeitos sonoros"):
        with gr.Row(equal_height=False):
            with gr.Column():
                secao("Buscar no Openverse", "Sons Creative Commons; os créditos vão para CREDITS.md.")
                with gr.Row(equal_height=True):
                    q = gr.Textbox(label="Buscar", value="whoosh", scale=4)
                    bs = gr.Button("Buscar", scale=1)
                res = log_box(10, "Resultados")
                with gr.Row(equal_height=True):
                    sid = gr.Textbox(label="ID para baixar", scale=4)
                    bg = gr.Button("Baixar", scale=1)
                lg = log_box(3)
                bs.click(sfx_search, q, res)
                bg.click(sfx_get, sid, lg)
            with gr.Column():
                secao("Gerar com Earshot", "Sons sintetizados, livres para uso comercial sem crédito.")
                desc, nm = gr.Textbox(label="Descrição", value="whoosh rápido"), gr.Textbox(label="Nome do arquivo", value="whoosh_rapido")
                be = gr.Button("Gerar som")
                ae, le = gr.Audio(label="Som gerado"), log_box(3)
                be.click(earshot, [desc, nm], [ae, le])
        secao("Aplicar sons no vídeo", "Cada cue diz o tempo (s), o arquivo e o volume em dB.")
        with gr.Row(equal_height=False):
            with gr.Column():
                v5 = gr.Video(label="Vídeo")
                lib = gr.Textbox(label="Sons disponíveis em editor/assets/sfx", value=sfx_list, lines=4, elem_classes="log")
                cues = gr.Code(language="json", label="Cues (caminhos relativos a projetos/)",
                               value='{"cues": [{"t": 0.5, "file": "../editor/assets/sfx/NOME.mp3", "gain_db": -9}]}')
                b5 = gr.Button("Aplicar sons", variant="primary", size="lg")
            with gr.Column():
                o5, l5 = gr.Video(label="Resultado"), log_box(6)
        b5.click(sfx_place, [v5, cues], [o5, l5])

if __name__ == "__main__":
    app.launch(inbrowser=True, allowed_paths=[auto.ROOT], theme=THEME, css=CSS, js=FORCA_ESCURO)  # só localhost

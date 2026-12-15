"""Interface local do editor. Abra com: editor\\.venv\\Scripts\\python.exe editor\\app.py  (ou Editor.bat)"""
import json
import os
import subprocess
import sys

import gradio as gr

import auto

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


with gr.Blocks(title="Editor de Vídeo") as app:
    gr.Markdown("# Editor de Vídeo\nOriginais vão para `brutos/`, intermediários para `projetos/`, finais para `exports/`.")

    with gr.Tab("Edição automática"):
        gr.Markdown("Corta pausas → legenda (transcrição) → título atrás da pessoa → SFX → volume -14 LUFS → formato Reels/YouTube.")
        with gr.Row():
            with gr.Column():
                v = gr.Video(label="Seu vídeo")
                titulo = gr.Textbox(label="Título de abertura (vazio = primeiras palavras da fala)")
                with gr.Row():
                    leg, tit, sf = gr.Checkbox(True, label="Legendas"), gr.Checkbox(True, label="Título atrás da pessoa"), gr.Checkbox(True, label="Efeitos sonoros")
                go = gr.Button("Editar", variant="primary")
            with gr.Column():
                vout = gr.Video(label="Resultado")
                lout = gr.Textbox(label="Log", lines=12)
        go.click(auto_edit, [v, titulo, leg, tit, sf], [vout, lout])

    with gr.Tab("Cortar pausas"):
        v2 = gr.Video(label="Vídeo")
        with gr.Row():
            db, mn, pad = gr.Number(-35, label="Limiar dB"), gr.Number(0.5, label="Pausa mínima (s)"), gr.Number(0.1, label="Margem (s)")
        b = gr.Button("Cortar", variant="primary")
        o2, j2, l2 = gr.Video(), gr.File(label="Lista de cortes (JSON)"), gr.Textbox(label="Log", lines=6)
        b.click(cut, [v2, db, mn, pad], [o2, j2, l2])
        gr.Markdown("### Exportar timeline (DaVinci / Premiere / Final Cut)")
        with gr.Row():
            fmt = gr.Dropdown([".otio", ".fcpxml", ".xml", ".edl"], value=".otio", label="Formato")
            bt = gr.Button("Exportar")
        ft, lt = gr.File(label="Timeline"), gr.Textbox(label="Log")
        bt.click(timeline, [j2, fmt], [ft, lt])

    with gr.Tab("Texto atrás da pessoa"):
        v3 = gr.Video(label="Vídeo")
        with gr.Row():
            txt, st, en = gr.Textbox(label="Texto"), gr.Number(0, label="Início (s)"), gr.Number(3, label="Fim (s)")
        with gr.Row():
            b3, bm = gr.Button("Aplicar texto", variant="primary"), gr.Button("Só gerar máscara")
        o3, l3 = gr.Video(), gr.Textbox(label="Log")
        b3.click(text_behind, [v3, txt, st, en], [o3, l3])
        bm.click(mask, [v3], [o3, l3])

    with gr.Tab("Rastrear mãos/rosto"):
        v4 = gr.Video(label="Vídeo")
        mode = gr.Radio(["hands", "face"], value="face", label="O que rastrear")
        b4 = gr.Button("Rastrear", variant="primary")
        o4, j4, l4 = gr.Video(label="Prévia"), gr.File(label="Pontos por frame (JSON)"), gr.Textbox(label="Log")
        b4.click(track, [v4, mode], [o4, j4, l4])

    with gr.Tab("Efeitos sonoros"):
        with gr.Row():
            with gr.Column():
                gr.Markdown("**Buscar no Openverse** (sons livres; créditos em `CREDITS.md`)")
                q = gr.Textbox(label="Buscar", value="whoosh")
                bs = gr.Button("Buscar")
                res = gr.Textbox(label="Resultados", lines=10)
                sid = gr.Textbox(label="ID para baixar")
                bg = gr.Button("Baixar")
                lg = gr.Textbox(label="Log")
                bs.click(sfx_search, q, res)
                bg.click(sfx_get, sid, lg)
            with gr.Column():
                gr.Markdown("**Gerar com Earshot** (livre para uso comercial)")
                desc, nm = gr.Textbox(label="Descrição", value="whoosh rápido"), gr.Textbox(label="Nome do arquivo", value="whoosh_rapido")
                be = gr.Button("Gerar")
                ae, le = gr.Audio(label="Som gerado"), gr.Textbox(label="Log")
                be.click(earshot, [desc, nm], [ae, le])
        gr.Markdown("**Aplicar sons no vídeo**")
        lib = gr.Textbox(label="Sons disponíveis em editor/assets/sfx", value=sfx_list, lines=4)
        v5 = gr.Video(label="Vídeo")
        cues = gr.Code(language="json", label="Cues (caminhos relativos a projetos/)",
                       value='{"cues": [{"t": 0.5, "file": "../editor/assets/sfx/NOME.mp3", "gain_db": -9}]}')
        b5 = gr.Button("Aplicar", variant="primary")
        o5, l5 = gr.Video(), gr.Textbox(label="Log")
        b5.click(sfx_place, [v5, cues], [o5, l5])

if __name__ == "__main__":
    app.launch(inbrowser=True, allowed_paths=[auto.ROOT])  # só localhost

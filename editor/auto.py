"""Edição automática: bruto -> cortes -> legendas -> texto atrás da pessoa -> SFX -> loudnorm -> exports/.

Uso: editor\\.venv\\Scripts\\python.exe editor\\auto.py VIDEO.mp4 [--titulo "TEXTO"] [--sem-legenda] [--sem-titulo] [--sem-sfx]
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
sys.stdout.reconfigure(encoding="utf-8")
ED = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ED)
PY = sys.executable
SFX_DIR = os.path.join(ED, "assets", "sfx")


def run(cmd, log, cwd=None):
    log(f"$ {' '.join(map(str, cmd))}")
    p = subprocess.run(list(map(str, cmd)), capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd)
    if p.returncode:
        raise RuntimeError(f"falhou ({p.returncode}):\n{(p.stderr or p.stdout)[-2000:]}")
    return p.stdout


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                          "-of", "json", path], capture_output=True, text=True).stdout
    j = json.loads(out)
    return j["streams"][0]["width"], j["streams"][0]["height"], float(j["format"]["duration"])


def free_path(folder, stem, ext):
    """Próximo nome livre (nunca sobrescreve): stem_v1, stem_v2..."""
    n = 1
    while os.path.exists(os.path.join(folder, f"{stem}_v{n}{ext}")):
        n += 1
    return os.path.join(folder, f"{stem}_v{n}{ext}")


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def chunk_words(words, max_chars=32, max_gap=0.6):
    """words: [(start, end, text)] -> [(start, end, linha)] com no máx. max_chars por linha."""
    out, cur = [], []
    for w in words:
        txt = " ".join(x[2] for x in cur + [w])
        if cur and (len(txt) > max_chars or w[0] - cur[-1][1] > max_gap):
            out.append((cur[0][0], cur[-1][1], " ".join(x[2] for x in cur)))
            cur = []
        cur.append(w)
    if cur:
        out.append((cur[0][0], cur[-1][1], " ".join(x[2] for x in cur)))
    return out


def transcribe(video, srt_path, log, model="small"):
    import numpy as np
    from faster_whisper import WhisperModel
    log(f"transcrevendo (whisper {model}, 1ª vez baixa o modelo)...")
    # decodifica com ffmpeg (o PyAV do faster-whisper quebra com versões novas do av)
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, np.float32)
    segs, _ = WhisperModel(model, device="cpu", compute_type="int8").transcribe(audio, language="pt", word_timestamps=True, vad_filter=True)
    words = [(w.start, w.end, w.word.strip()) for s in segs for w in (s.words or []) if w.word.strip()]
    lines = chunk_words(words)
    with open(srt_path, "w", encoding="utf-8") as f:
        for i, (a, b, t) in enumerate(lines, 1):
            f.write(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{t}\n\n")
    log(f"{len(lines)} legendas -> {srt_path}")
    return " ".join(w[2] for w in words)


def pick_sfx(pattern):
    hits = sorted(glob.glob(os.path.join(SFX_DIR, pattern)))
    return hits[0] if hits else None


def whoosh_times(cuts_json, min_removed=1.0, min_spacing=4.0):
    """Instantes (no vídeo cortado) onde uma pausa longa foi removida — viram whoosh."""
    clips = json.load(open(cuts_json, encoding="utf-8"))["clips"]
    times, t, last = [], 0.0, -99.0
    for prev, nxt in zip(clips, clips[1:]):
        t += prev["out"] - prev["in"]
        if nxt["in"] - prev["out"] >= min_removed and t - last >= min_spacing:
            times.append(round(t, 3))
            last = t
    return times


def edit(video, titulo=None, legenda=True, com_titulo=True, sfx=True, log=print):
    stem = os.path.splitext(os.path.basename(video))[0].replace(" ", "_")
    brutos, proj, exp = (os.path.join(ROOT, d) for d in ("brutos", "projetos", "exports"))
    for d in (brutos, proj, exp):
        os.makedirs(d, exist_ok=True)

    # 1. bruto intocado
    raw = os.path.join(brutos, os.path.basename(video).replace(" ", "_"))
    if os.path.abspath(video) != os.path.abspath(raw):
        if os.path.exists(raw):
            raw = free_path(brutos, stem, os.path.splitext(video)[1])
            stem = os.path.splitext(os.path.basename(raw))[0]
        shutil.copy2(video, raw)
    log(f"bruto: {raw}")

    # 2. cortar pausas
    cut, cuts_json = os.path.join(proj, f"{stem}_cut.mp4"), os.path.join(proj, f"{stem}.json")
    run([PY, os.path.join(ED, "scripts", "cut_silence.py"), raw, cut, "--cuts-json", cuts_json], log)
    cur = cut
    w, h, dur = probe(cur)
    log(f"após cortes: {dur:.1f}s ({w}x{h})")

    # 3. legendas (transcrição)
    srt, texto = os.path.join(proj, f"{stem}.srt"), ""
    if legenda or (com_titulo and not titulo):
        texto = transcribe(cur, srt, log)

    # 4. título atrás da pessoa (primeiras palavras, se não informado)
    if com_titulo:
        titulo = (titulo or " ".join(texto.split()[:4])).strip().upper()
        if titulo:
            fx = os.path.join(proj, f"{stem}_fx.mp4")
            scale = min(w / 250, 0.05 * w / max(len(titulo), 1))  # cabe em ~90% da largura
            run([PY, os.path.join(ED, "scripts", "segment_person.py"), "text-behind", cur, fx, "--text", titulo,
                 "--start", 0, "--end", min(2.5, dur), "--font-scale", f"{scale:.2f}", "--y", 0.3], log)
            cur = fx

    # 5. SFX: pop quando o título aparece, whoosh onde pausas longas sumiram
    if sfx:
        pop, whoosh = pick_sfx("pop*"), pick_sfx("*whoosh*")
        cues = ([{"t": 0.05, "file": pop, "gain_db": -9}] if pop and com_titulo and titulo else [])
        cues += [{"t": t, "file": whoosh, "gain_db": -12} for t in whoosh_times(cuts_json)] if whoosh else []
        if cues:
            cues_path = os.path.join(proj, f"{stem}_cues.json")
            json.dump({"cues": cues}, open(cues_path, "w", encoding="utf-8"), indent=1)
            out = os.path.join(proj, f"{stem}_sfx.mp4")
            run([PY, os.path.join(ED, "scripts", "sfx_place.py"), cur, cues_path, out], log)
            cur = out
            log(f"{len(cues)} efeitos sonoros")

    # 6. final: formato da plataforma + legendas queimadas + loudnorm -14 LUFS
    vertical = h > w
    W, H = (1080, 1920) if vertical else (1920, 1080)
    vf = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1"
    if legenda and os.path.exists(srt) and os.path.getsize(srt):
        # SRT usa PlayResY=288: tamanhos abaixo são nessa escala
        style = "FontName=Arial,Bold=1,FontSize=13,Outline=2,BorderStyle=1,MarginV=70" if vertical else \
                "FontName=Arial,Bold=1,FontSize=16,Outline=2,BorderStyle=1,MarginV=20"
        vf += f",subtitles={os.path.basename(srt)}:force_style='{style}'"  # cwd=projetos evita escapar C:\
    final = free_path(exp, stem, ".mp4")
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", cur, "-vf", vf,
         "-af", "loudnorm=I=-14:TP=-1:LRA=11", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", final], log, cwd=proj)
    log(f"PRONTO: {final}")
    return final


def selftest():
    assert chunk_words([(0, .5, "olá"), (.5, 1, "mundo"), (2, 2.5, "depois")]) == [(0, 1, "olá mundo"), (2, 2.5, "depois")]
    assert len(chunk_words([(i, i + .1, "palavra") for i in range(0, 1)] * 10)) > 1
    assert srt_time(3661.5) == "01:01:01,500"
    import tempfile
    d = tempfile.mkdtemp()
    p = os.path.join(d, "c.json")
    json.dump({"clips": [{"in": 0, "out": 2}, {"in": 4, "out": 9}, {"in": 9.2, "out": 12}, {"in": 15, "out": 16}]}, open(p, "w"))
    assert whoosh_times(p) == [2, 9.8], whoosh_times(p)
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", nargs="?")
    ap.add_argument("--titulo")
    ap.add_argument("--sem-legenda", action="store_true")
    ap.add_argument("--sem-titulo", action="store_true")
    ap.add_argument("--sem-sfx", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.video:
        edit(a.video, a.titulo, not a.sem_legenda, not a.sem_titulo, not a.sem_sfx)
    else:
        ap.print_help()

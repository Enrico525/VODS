"""Vídeo de imóvel: clipes -> trechos -> transições -> música (sem áudio original, sem legenda) -> exports/.

Uso: editor\\.venv\\Scripts\\python.exe editor\\imovel.py CLIPES... [--nome casa] [--musica arq.mp3]
         [--transicao fade] [--dur-trans 0.6] [--formato vertical|horizontal] [--max 6]
  CLIPE pode ser um arquivo, uma pasta (todos os vídeos em ordem alfabética) ou arquivo.mp4:INICIO-FIM (segundos).
  --max limita cada clipe aos N segundos do meio (0 = inteiro). Transições: fade, dissolve, fadeblack, wipeleft,
  slideleft, smoothleft, circleopen... (nomes do filtro xfade do ffmpeg).
"""
import argparse
import glob
import os
import re
import shutil
import sys

import auto

VIDEO_EXT = (".mp4", ".mov", ".mkv", ".m4v", ".avi")
MUSICA_DIR = os.path.join(auto.ED, "assets", "musica")


def parse_clip(spec):
    """'a.mp4:3-8.5' -> ('a.mp4', 3.0, 8.5); 'a.mp4' -> ('a.mp4', None, None)."""
    m = re.fullmatch(r"(.+):(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", spec)
    return (m[1], float(m[2]), float(m[3])) if m and not os.path.exists(spec) else (spec, None, None)


def expand(specs):
    out = []
    for s in specs:
        if os.path.isdir(s):
            out += [(f, None, None) for f in sorted(glob.glob(os.path.join(s, "*"))) if f.lower().endswith(VIDEO_EXT)]
        else:
            out.append(parse_clip(s))
    return out


def window(dur, a, b, max_s):
    """Trecho [início, fim] usado de um clipe: o pedido, ou os max_s segundos do meio."""
    a, b = (a or 0.0), min(b if b is not None else dur, dur)
    if max_s and b - a > max_s:
        a += (b - a - max_s) / 2
        b = a + max_s
    return round(a, 3), round(b, 3)


def offsets(durs, t):
    """Offsets do xfade em cadeia; cada transição sobrepõe t segundos."""
    acc, out = 0.0, []
    for d in durs[:-1]:
        acc += d - t
        out.append(round(acc, 3))
    return out


def build_cmd(clips, musica, out, W, H, trans, t, fps=30):
    """clips: [(arquivo, inicio, fim)]."""
    durs = [b - a for _, a, b in clips]
    total = sum(durs) - t * (len(clips) - 1)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for f, a, b in clips:
        cmd += ["-ss", str(a), "-t", str(b - a), "-i", f]
    cmd += ["-stream_loop", "-1", "-i", musica]
    # preenche o quadro (corta sobras) — imóvel fica melhor sem tarjas pretas
    fc = [f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={fps},"
          f"format=yuv420p,settb=AVTB,setpts=PTS-STARTPTS[v{i}]" for i in range(len(clips))]
    last = "v0"
    for i, off in enumerate(offsets(durs, t), 1):
        fc.append(f"[{last}][v{i}]xfade=transition={trans}:duration={t}:offset={off}[x{i}]")
        last = f"x{i}"
    fo = max(total - 2.5, 0)
    fc.append(f"[{len(clips)}:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=1,afade=t=out:st={fo:.3f}:d=2.5,"
              f"loudnorm=I=-14:TP=-1:LRA=11,aresample=48000[a]")
    fc.append(f"[{last}]fade=t=out:st={max(total - 1, 0):.3f}:d=1[v]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
            "-c:v", "libx264", "-crf", "18", "-preset", "slow", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out]
    return cmd, total


def edit(specs, nome=None, musica=None, trans="fade", t=0.6, formato=None, max_s=6.0, log=print):
    raw = expand(specs)
    if not raw:
        raise SystemExit("nenhum clipe encontrado")
    musica = musica or next(iter(sorted(f for f in glob.glob(os.path.join(MUSICA_DIR, "*")) if not f.endswith(".md"))), None)
    if not musica:
        raise SystemExit(f"nenhuma música em {MUSICA_DIR} (use --musica)")
    nome = (nome or os.path.splitext(os.path.basename(parse_clip(specs[0])[0].rstrip("\\/")))[0]).replace(" ", "_")
    brutos, exp = os.path.join(auto.ROOT, "brutos"), os.path.join(auto.ROOT, "exports")
    os.makedirs(brutos, exist_ok=True), os.makedirs(exp, exist_ok=True)

    clips = []
    for f, a, b in raw:
        dst = os.path.join(brutos, os.path.basename(f).replace(" ", "_"))
        if os.path.abspath(f) != os.path.abspath(dst) and not os.path.exists(dst):
            shutil.copy2(f, dst)  # bruto intocado; se já existe com o mesmo nome, usa o original informado
        w, h, dur = auto.probe(f)
        a, b = window(dur, a, b, max_s)
        if b - a <= t:
            raise SystemExit(f"{f}: trecho de {b - a:.1f}s é curto demais para transição de {t}s")
        clips.append((f, a, b))
        log(f"{os.path.basename(f)}: {a:.1f}-{b:.1f}s")

    if formato is None:
        w, h, _ = auto.probe(clips[0][0])
        formato = "vertical" if h > w else "horizontal"
    W, H = (1080, 1920) if formato == "vertical" else (1920, 1080)
    out = auto.free_path(exp, nome, ".mp4")
    cmd, total = build_cmd(clips, musica, out, W, H, trans, t)
    log(f"{len(clips)} clipes, {total:.1f}s, {W}x{H}, música: {os.path.basename(musica)}")
    auto.run(cmd, log)
    log(f"PRONTO: {out}")
    return out


def selftest():
    assert parse_clip("sala.mp4:3-8.5") == ("sala.mp4", 3.0, 8.5)
    assert parse_clip("C:\\v\\sala.mp4") == ("C:\\v\\sala.mp4", None, None)
    assert window(20, None, None, 6) == (7, 13)
    assert window(4, None, None, 6) == (0, 4)
    assert window(20, 2, 5, 6) == (2, 5)
    assert offsets([5, 5, 5], 0.5) == [4.5, 9.0]
    cmd, total = build_cmd([("a.mp4", 0, 5), ("b.mp4", 1, 6), ("c.mp4", 0, 4)], "m.mp3", "o.mp4", 1080, 1920, "fade", 0.5)
    assert total == 13.0 and "offset=9.0" in cmd[cmd.index("-filter_complex") + 1], cmd
    print("selftest ok")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clipes", nargs="*")
    ap.add_argument("--nome")
    ap.add_argument("--musica")
    ap.add_argument("--transicao", default="fade")
    ap.add_argument("--dur-trans", type=float, default=0.6)
    ap.add_argument("--formato", choices=["vertical", "horizontal"])
    ap.add_argument("--max", type=float, default=6.0)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.clipes:
        edit(a.clipes, a.nome, a.musica, a.transicao, a.dur_trans, a.formato, a.max)
    else:
        ap.print_help()

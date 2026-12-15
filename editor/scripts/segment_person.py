"""Segmentação de pessoa em vídeo (MediaPipe Tasks ImageSegmenter, modo VIDEO).

Uso:
  python segment_person.py mask IN.mp4 OUT_mask.mp4
  python segment_person.py text-behind IN.mp4 OUT.mp4 --text "TEXTO" [--start 0 --end 5]
  python segment_person.py --selftest
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

DEFAULT_MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "selfie_segmenter.tflite")


def make_segmenter(model_path):
    opts = vision.ImageSegmenterOptions(
        base_options=mp_python.BaseOptions(model_asset_path=model_path),
        running_mode=vision.RunningMode.VIDEO,
        output_confidence_masks=True,
        output_category_mask=False,
    )
    return vision.ImageSegmenter.create_from_options(opts)


def person_matte(seg, frame_bgr, ts_ms):
    """Retorna matte float32 0..1 (1 = pessoa) no tamanho do frame."""
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    res = seg.segment_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts_ms)
    # selfie_segmenter has one channel (person); multi-class models put person last
    m = res.confidence_masks[-1].numpy_view().astype(np.float32)
    if m.ndim == 3:
        m = m[..., 0]
    h, w = frame_bgr.shape[:2]
    return cv2.resize(m, (w, h)) if m.shape != (h, w) else m


def find_font():
    # first .ttf/.otf in assets/fontes, else Arial Bold (PIL, so accents like ã/ç render)
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fontes")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.lower().endswith((".ttf", ".otf")):
            return os.path.join(d, f)
    return "C:/Windows/Fonts/arialbd.ttf"


def draw_text(img, text, scale, color, y_frac):
    from PIL import Image, ImageDraw, ImageFont
    h, w = img.shape[:2]
    font = ImageFont.truetype(find_font(), max(8, int(scale * 30)))  # ~Hershey scale in px
    pil = Image.fromarray(img)  # array is BGR, so color tuple stays B,G,R
    draw = ImageDraw.Draw(pil)
    x0, y0, x1, y1 = draw.textbbox((0, 0), text, font=font)
    draw.text(((w - (x1 - x0)) // 2 - x0, int(h * y_frac) - (y1 - y0) // 2 - y0), text, font=font, fill=tuple(color))
    img[:] = np.asarray(pil)


def process(inp, out, mode, model, text=None, start=0.0, end=5.0, font_scale=None, color=(255, 255, 255), y=0.5):
    cap = cv2.VideoCapture(inp)
    if not cap.isOpened():
        sys.exit(f"Não consegui abrir {inp}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    scale = font_scale or w / 250  # big by default, proportional to width
    tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
    writer = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h), isColor=(mode != "mask"))
    i = 0
    with make_segmenter(model) as seg:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            t = i / fps
            matte = person_matte(seg, frame, int(t * 1000))
            if mode == "mask":
                writer.write((matte * 255).clip(0, 255).astype(np.uint8))
            elif start <= t <= end:
                bg = frame.copy()
                draw_text(bg, text, scale, color, y)
                a = matte[..., None]
                writer.write((frame * a + bg * (1 - a)).astype(np.uint8))
            else:
                writer.write(frame)
            i += 1
    cap.release()
    writer.release()
    if i == 0:
        os.remove(tmp)
        sys.exit("Nenhum frame lido.")
    # re-encode to h264 and copy original audio if present
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", inp, "-map", "0:v", "-map", "1:a?",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest", out]
    try:
        subprocess.run(cmd, check=True)
    finally:
        os.remove(tmp)
    print(f"OK: {out} ({i} frames)")


def selftest(model):
    d = tempfile.mkdtemp()
    try:
        src, dst = os.path.join(d, "in.mp4"), os.path.join(d, "mask.mp4")
        vw = cv2.VideoWriter(src, cv2.VideoWriter_fourcc(*"mp4v"), 10, (160, 120))
        for k in range(10):
            f = np.full((120, 160, 3), 200, np.uint8)
            cv2.circle(f, (60 + k * 4, 60), 30, (40, 80, 160), -1)
            vw.write(f)
        vw.release()
        process(src, dst, "mask", model)
        cap = cv2.VideoCapture(dst)
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        ok, f = cap.read()
        cap.release()
        assert ok and f.shape[:2] == (120, 160) and n == 10, (ok, n)
        print("SELFTEST OK")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    p = argparse.ArgumentParser(description="Segmentação de pessoa (máscara / texto atrás da pessoa).")
    p.add_argument("--model", default=DEFAULT_MODEL, help="Caminho do selfie_segmenter.tflite")
    p.add_argument("--selftest", action="store_true", help="Gera vídeo sintético e testa o modo mask")
    sub = p.add_subparsers(dest="cmd")
    m = sub.add_parser("mask", help="Gera vídeo de máscara (matte) em tons de cinza")
    m.add_argument("input")
    m.add_argument("output")
    t = sub.add_parser("text-behind", help="Desenha texto no fundo, atrás da pessoa")
    t.add_argument("input")
    t.add_argument("output")
    t.add_argument("--text", required=True, help="Texto a desenhar")
    t.add_argument("--start", type=float, default=0.0, help="Início em segundos")
    t.add_argument("--end", type=float, default=5.0, help="Fim em segundos")
    t.add_argument("--font-scale", type=float, default=None, help="Escala da fonte (padrão: largura/250)")
    t.add_argument("--color", default="255,255,255", help="Cor B,G,R (padrão branco)")
    t.add_argument("--y", type=float, default=0.5, help="Posição vertical 0..1 (centro do texto)")
    a = p.parse_args()

    if not os.path.isfile(a.model):
        sys.exit(f"Modelo não encontrado: {a.model}")
    if a.selftest:
        return selftest(a.model)
    if a.cmd == "mask":
        process(a.input, a.output, "mask", a.model)
    elif a.cmd == "text-behind":
        color = tuple(int(c) for c in a.color.split(","))
        process(a.input, a.output, "text", a.model, a.text, a.start, a.end, a.font_scale, color, a.y)
    else:
        p.print_help()


if __name__ == "__main__":
    main()

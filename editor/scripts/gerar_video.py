#!/usr/bin/env python3
"""Gera um clipe de vídeo por IA, grátis, no Space público LTX-Video do Hugging Face.

  gerar_video.py "descrição da cena" [--nome clip] [--formato vertical|horizontal] [--dur 4] [--imagem foto.jpg]
  gerar_video.py --selftest

--imagem anima uma foto (image-to-video) em vez de gerar do zero. Sem áudio.
Saída: projetos/<nome>_vN.mp4 (nunca sobrescreve). Prompt em inglês dá resultado melhor.
HF_TOKEN no ambiente (conta grátis do Hugging Face) aumenta a cota diária de GPU.
"""
import argparse
import os
import shutil
import sys
import tempfile

SPACE = "Lightricks/ltx-video-distilled"
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SIZES = {"vertical": (896, 512), "horizontal": (512, 896)}  # (altura, largura), múltiplos de 32


def free_path(folder, stem, ext=".mp4"):
    n = 1
    while os.path.exists(os.path.join(folder, f"{stem}_v{n}{ext}")):
        n += 1
    return os.path.join(folder, f"{stem}_v{n}{ext}")


def generate(prompt, formato="vertical", dur=4.0, imagem=None):
    """-> caminho temporário do mp4 gerado pelo Space."""
    from gradio_client import Client, handle_file
    h, w = SIZES[formato]
    client = Client(SPACE, verbose=False, token=os.environ.get("HF_TOKEN"))
    args = dict(prompt=prompt, height_ui=h, width_ui=w, duration_ui=dur)
    if imagem:
        res, _ = client.predict(input_image_filepath=handle_file(imagem), mode="image-to-video",
                                api_name="/image_to_video", **args)
    else:
        res, _ = client.predict(mode="text-to-video", api_name="/text_to_video", **args)
    return res["video"]


def selftest():
    d = tempfile.mkdtemp(prefix="gerar_selftest_")
    assert free_path(d, "x").endswith("x_v1.mp4")
    open(os.path.join(d, "x_v1.mp4"), "w").close()
    assert free_path(d, "x").endswith("x_v2.mp4")
    assert all(h % 32 == 0 and w % 32 == 0 for h, w in SIZES.values())
    assert SIZES["vertical"][0] > SIZES["vertical"][1]
    print("selftest passed:", d)


def main():
    if "--selftest" in sys.argv:
        return selftest()
    ap = argparse.ArgumentParser(description="Gera clipe de vídeo por IA (grátis, Hugging Face).")
    ap.add_argument("prompt")
    ap.add_argument("--nome", default="gerado")
    ap.add_argument("--formato", choices=SIZES, default="vertical")
    ap.add_argument("--dur", type=float, default=4.0, help="segundos (o Space limita ~2–8)")
    ap.add_argument("--imagem", help="foto para animar (image-to-video)")
    a = ap.parse_args()
    if a.imagem and not os.path.isfile(a.imagem):
        sys.exit(f"imagem não encontrada: {a.imagem}")
    try:
        tmp = generate(a.prompt, a.formato, a.dur, a.imagem)
    except Exception as e:  # Space fora do ar, cota esgotada etc.
        sys.exit(f"falha no Space {SPACE}: {e}\n(cota grátis esgotada? tente mais tarde ou defina HF_TOKEN)")
    out = free_path(os.path.join(ROOT, "projetos"), a.nome)
    shutil.copy(tmp, out)
    print(out)


if __name__ == "__main__":
    main()

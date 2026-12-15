"""Track hands or faces in a video with MediaPipe Tasks (VIDEO mode) and dump per-frame landmarks to JSON.

Usage: track.py hands|face IN.mp4 --json OUT.json [--preview OUT_preview.mp4] [--model PATH]
       track.py --selftest
JSON: {fps, width, height, frames:[{t, items:[{landmarks:[[x,y],...], bbox:[x0,y0,x1,y1]}]}]}, coords normalized 0..1.
"""
import argparse, json, os, sys, tempfile

import cv2
import mediapipe as mp
import numpy as np

MODELS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models")
V = mp.tasks.vision


def make_detector(mode, model):
    base = mp.tasks.BaseOptions(model_asset_path=model)
    if mode == "hands":
        opts = V.HandLandmarkerOptions(base_options=base, running_mode=V.RunningMode.VIDEO, num_hands=2)
        return V.HandLandmarker.create_from_options(opts), "hand_landmarks"
    opts = V.FaceLandmarkerOptions(base_options=base, running_mode=V.RunningMode.VIDEO, num_faces=2)
    return V.FaceLandmarker.create_from_options(opts), "face_landmarks"


def track(mode, src, json_out, preview=None, model=None):
    model = model or os.path.join(MODELS, "hand_landmarker.task" if mode == "hands" else "face_landmarker.task")
    cap = cv2.VideoCapture(src)
    if not cap.isOpened():
        sys.exit(f"cannot open {src}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    writer = cv2.VideoWriter(preview, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h)) if preview else None
    frames, i, last_ts = [], 0, -1
    det, attr = make_detector(mode, model)
    with det:
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            ts = max(int(i * 1000 / fps), last_ts + 1)  # VIDEO mode needs strictly increasing ms
            last_ts = ts
            img = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
            items = []
            for lms in getattr(det.detect_for_video(img, ts), attr):
                pts = [[round(p.x, 5), round(p.y, 5)] for p in lms]
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                items.append({"landmarks": pts, "bbox": [min(xs), min(ys), max(xs), max(ys)]})
                if writer:
                    for x, y in pts:
                        cv2.circle(bgr, (int(x * w), int(y * h)), 2, (0, 255, 0), -1)
                    cv2.rectangle(bgr, (int(min(xs) * w), int(min(ys) * h)), (int(max(xs) * w), int(max(ys) * h)), (0, 0, 255), 2)
            frames.append({"t": round(i / fps, 4), "items": items})
            if writer:
                writer.write(bgr)
            i += 1
    cap.release()
    if writer:
        writer.release()
    data = {"fps": fps, "width": w, "height": h, "frames": frames}
    with open(json_out, "w") as f:
        json.dump(data, f)
    return data


def selftest():
    d = tempfile.mkdtemp()
    src = os.path.join(d, "syn.mp4")
    vw = cv2.VideoWriter(src, cv2.VideoWriter_fourcc(*"mp4v"), 10, (160, 120))
    for k in range(10):
        f = np.full((120, 160, 3), 40, np.uint8)
        cv2.circle(f, (40 + k * 8, 60), 20, (200, 180, 160), -1)
        vw.write(f)
    vw.release()
    for mode in ("hands", "face"):
        out, prev = os.path.join(d, mode + ".json"), os.path.join(d, mode + "_preview.mp4")
        track(mode, src, out, prev)
        data = json.load(open(out))
        assert {"fps", "width", "height", "frames"} <= data.keys(), data.keys()
        assert (data["width"], data["height"]) == (160, 120) and len(data["frames"]) == 10, data
        for fr in data["frames"]:
            assert isinstance(fr["t"], float) and isinstance(fr["items"], list)
            for it in fr["items"]:
                assert len(it["bbox"]) == 4 and all(len(p) == 2 for p in it["landmarks"])
        assert os.path.getsize(prev) > 0
        print(f"selftest {mode}: ok ({sum(len(f['items']) for f in data['frames'])} detections)")
    print("selftest passed")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
        sys.exit()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["hands", "face"])
    ap.add_argument("input")
    ap.add_argument("--json", required=True)
    ap.add_argument("--preview")
    ap.add_argument("--model", help="override .task model path")
    a = ap.parse_args()
    track(a.mode, a.input, a.json, a.preview, a.model)

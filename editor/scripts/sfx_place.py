#!/usr/bin/env python3
"""Mix sound effects into a video at exact timestamps.

Usage:
  sfx_place.py IN.mp4 cues.json OUT.mp4 [--duck-db 0]
  sfx_place.py --selftest

cues.json: {"cues": [{"t": 1.25, "file": "../assets/sfx/pop.wav", "gain_db": -6}, ...]}
Relative cue paths resolve against the JSON file's folder.
--duck-db applies a constant gain (dB) to the original audio, e.g. -3 to make SFX stand out.
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile


def probe(path, entries, stream=None):
    cmd = ["ffprobe", "-v", "error"]
    if stream:
        cmd += ["-select_streams", stream]
    cmd += ["-show_entries", entries, "-of", "default=nw=1:nk=1", path]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


def build_cmd(inp, cues_path, out, duck_db=0.0):
    with open(cues_path, encoding="utf-8") as f:
        cues = json.load(f)["cues"]
    base_dir = os.path.dirname(os.path.abspath(cues_path))
    has_audio = bool(probe(inp, "stream=index", "a"))
    dur = float(probe(inp, "format=duration"))

    cmd = ["ffmpeg", "-y", "-hide_banner", "-i", inp]
    if has_audio:
        base = "0:a"
    else:
        # silent bed so the output keeps the full video length
        cmd += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        base = "1:a"
    first_cue = 1 if has_audio else 2  # input index of the first cue file

    parts = [f"[{base}]volume={duck_db}dB[base]"]
    labels = ["[base]"]
    for i, c in enumerate(cues):
        t, path = float(c["t"]), c["file"]
        if t < 0:
            sys.exit(f"cue {i}: negative time {t}")
        path = path if os.path.isabs(path) else os.path.join(base_dir, path)
        if not os.path.isfile(path):
            sys.exit(f"cue {i}: file not found: {path}")
        cmd += ["-i", path]
        ms = int(round(t * 1000))
        parts.append(f"[{first_cue + i}:a]adelay={ms}:all=1,volume={float(c.get('gain_db', 0))}dB[s{i}]")
        labels.append(f"[s{i}]")
    # duration=first: output audio length follows the original/silent bed
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0,"
                 "aformat=sample_rates=48000:channel_layouts=stereo[aout]")

    cmd += ["-filter_complex", ";".join(parts),
            "-map", "0:v?", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", out]
    return cmd


def run(cmd):
    print(" ".join(shlex.quote(a) for a in cmd))
    subprocess.run(cmd, check=True)


def selftest():
    d = tempfile.mkdtemp(prefix="sfx_selftest_")
    vid, vid_mute, beep = (os.path.join(d, n) for n in ("in.mp4", "mute.mp4", "beep.wav"))
    q = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    subprocess.run(q + ["-f", "lavfi", "-i", "testsrc=d=3:s=320x240:r=25",
                        "-f", "lavfi", "-i", "sine=f=440:d=3",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", vid], check=True)
    subprocess.run(q + ["-f", "lavfi", "-i", "testsrc=d=3:s=320x240:r=25",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", vid_mute], check=True)
    subprocess.run(q + ["-f", "lavfi", "-i", "sine=f=1500:d=0.15", beep], check=True)
    cues = os.path.join(d, "cues.json")
    with open(cues, "w", encoding="utf-8") as f:
        json.dump({"cues": [{"t": 0.5, "file": "beep.wav", "gain_db": -6},
                            {"t": 2.9, "file": "beep.wav"}]}, f)  # 2nd cue runs past the end: must be cut
    for src in (vid, vid_mute):
        out = src.replace(".mp4", "_out.mp4")
        run(build_cmd(src, cues, out, duck_db=-3))
        din, dout = float(probe(src, "format=duration")), float(probe(out, "format=duration"))
        assert probe(out, "stream=codec_name", "a") == "aac", "no aac audio in output"
        assert abs(dout - din) < 0.15, f"duration mismatch: in={din} out={dout}"
        print(f"OK {os.path.basename(src)}: in={din:.3f}s out={dout:.3f}s")
    print("selftest passed:", d)


def main():
    if "--selftest" in sys.argv:
        return selftest()
    ap = argparse.ArgumentParser(description="Place SFX into a video at timestamps.")
    ap.add_argument("input")
    ap.add_argument("cues")
    ap.add_argument("output")
    ap.add_argument("--duck-db", type=float, default=0.0, help="gain in dB on the original audio")
    a = ap.parse_args()
    run(build_cmd(a.input, a.cues, a.output, a.duck_db))


if __name__ == "__main__":
    main()

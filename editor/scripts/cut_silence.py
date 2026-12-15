#!/usr/bin/env python3
"""Remove pauses from talking-head videos (jump cuts) using ffmpeg silencedetect.

Usage:
  cut_silence.py IN.mp4 OUT.mp4 [--db -35] [--min 0.5] [--pad 0.1] [--min-keep 0.15]
                 [--cuts-json cuts.json] [--dry-run]
  cut_silence.py --selftest
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile


def find_tool(name):
    """ffmpeg/ffprobe from PATH, else from a WinGet install (fresh installs may not be on PATH yet)."""
    p = shutil.which(name)
    if p:
        return p
    root = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet")
    hits = glob.glob(os.path.join(root, "**", name + ".exe"), recursive=True)
    return hits[0] if hits else None


def parse_silences(log):
    """Parse silencedetect stderr into [(start, end_or_None), ...]. end None = silence runs to EOF."""
    out = []
    for m in re.finditer(r"silence_(start|end):\s*(-?[\d.]+)", log):
        t = float(m.group(2))
        if m.group(1) == "start":
            out.append([max(t, 0.0), None])
        elif out and out[-1][1] is None:
            out[-1][1] = t
    return [tuple(s) for s in out]


def keep_segments(silences, duration, pad=0.1, min_keep=0.15):
    """Complement of silences within [0, duration], grown by pad, merged, short ones dropped."""
    keeps, cur = [], 0.0
    for s, e in silences:
        e = duration if e is None else e
        if s > cur:
            keeps.append((cur, s))
        cur = max(cur, e)
    if cur < duration:
        keeps.append((cur, duration))
    merged = []
    for s, e in keeps:
        s, e = max(0.0, s - pad), min(duration, e + pad)
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    return [(round(s, 3), round(e, 3)) for s, e in merged if e - s >= min_keep]


def probe(ffprobe, path):
    """Return (duration_seconds, fps) of the first video stream."""
    r = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=r_frame_rate:format=duration",
                        "-of", "json", path], capture_output=True, text=True, check=True)
    info = json.loads(r.stdout)
    num, den = info["streams"][0]["r_frame_rate"].split("/")
    return float(info["format"]["duration"]), round(float(num) / float(den), 3)


def detect(ffmpeg, path, db, min_sil):
    r = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", path, "-vn",
                        "-af", f"silencedetect=noise={db}dB:d={min_sil}", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        sys.exit(f"ffmpeg silencedetect failed:\n{r.stderr[-2000:]}")
    return parse_silences(r.stderr)


def render(ffmpeg, src, dst, segs):
    parts, labels = [], ""
    for i, (s, e) in enumerate(segs):
        parts.append(f"[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS[v{i}];"
                     f"[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS[a{i}];")
        labels += f"[v{i}][a{i}]"
    graph = "".join(parts) + f"{labels}concat=n={len(segs)}:v=1:a=1[v][a]"
    # graph goes through a file: hundreds of cuts would exceed the Windows command-line limit
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(graph)
    try:
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", src,
                        "-/filter_complex", f.name, "-map", "[v]", "-map", "[a]",
                        "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", dst], check=True)
    finally:
        os.unlink(f.name)


def run(args):
    ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
    if not ffmpeg or not ffprobe:
        sys.exit("ffmpeg/ffprobe not found on PATH or under %LOCALAPPDATA%\\Microsoft\\WinGet")
    src = os.path.abspath(args.input)
    if not os.path.isfile(src):
        sys.exit(f"input not found: {src}")
    duration, fps = probe(ffprobe, src)
    segs = keep_segments(detect(ffmpeg, src, args.db, args.min), duration, args.pad, args.min_keep)
    if not segs:
        sys.exit("nothing left after cutting silence (try a lower --db)")
    kept = sum(e - s for s, e in segs)
    print(f"{len(segs)} segments, {duration:.2f}s -> {kept:.2f}s (removed {duration - kept:.2f}s)")
    for s, e in segs:
        print(f"  {s:9.3f} -> {e:9.3f}")
    if args.cuts_json:
        name = os.path.splitext(os.path.basename(src))[0]
        doc = {"fps": fps, "name": name,
               "clips": [{"src": src, "in": s, "out": e} for s, e in segs]}
        with open(args.cuts_json, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=2)
        print(f"wrote {args.cuts_json}")
    if not args.dry_run:
        render(ffmpeg, src, args.output, segs)
        print(f"wrote {args.output}")


def selftest():
    log = """
[silencedetect @ 0x1] silence_start: -0.002
[silencedetect @ 0x1] silence_end: 0.8 | silence_duration: 0.802
[silencedetect @ 0x1] silence_start: 2.5
[silencedetect @ 0x1] silence_end: 4.0 | silence_duration: 1.5
[silencedetect @ 0x1] silence_start: 4.1
[silencedetect @ 0x1] silence_end: 4.7 | silence_duration: 0.6
[silencedetect @ 0x1] silence_start: 9.0
"""
    sil = parse_silences(log)
    assert sil == [(0.0, 0.8), (2.5, 4.0), (4.1, 4.7), (9.0, None)], sil
    # 4.0-4.1 is a 0.1s blip: padded to 3.9-4.2, it overlaps neither neighbour and survives min_keep 0.15
    assert keep_segments(sil, 10.0, 0.1, 0.15) == [(0.7, 2.6), (3.9, 4.2), (4.6, 9.1)], keep_segments(sil, 10.0, 0.1, 0.15)
    assert keep_segments(sil, 10.0, 0.1, 0.5) == [(0.7, 2.6), (4.6, 9.1)]
    assert keep_segments(sil, 10.0, 0.0, 0.0) == [(0.8, 2.5), (4.0, 4.1), (4.7, 9.0)]
    assert keep_segments([], 5.0) == [(0.0, 5.0)]
    assert keep_segments([(0.0, None)], 5.0) == []
    assert keep_segments([(1.0, 1.15)], 5.0, 0.1) == [(0.0, 5.0)]  # pads merge across a tiny gap
    print("unit tests: OK")

    ffmpeg = find_tool("ffmpeg")
    if not ffmpeg or not find_tool("ffprobe"):
        print("ffmpeg not found: skipped render test")
        return
    with tempfile.TemporaryDirectory() as d:
        src, dst, cj = (os.path.join(d, n) for n in ("in.mp4", "out.mp4", "cuts.json"))
        # 8s tone, silent at 2-4s and 5.5-7s -> ~4.5s should remain
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                        "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30:d=8",
                        "-f", "lavfi", "-i", "sine=f=440:d=8",
                        "-af", "volume='if(between(t,2,4)+between(t,5.5,7),0,1)':eval=frame",
                        "-c:v", "libx264", "-c:a", "aac", "-shortest", src], check=True)
        run(argparse.Namespace(input=src, output=dst, db=-35, min=0.5, pad=0.1, min_keep=0.15,
                               cuts_json=cj, dry_run=False))
        din, _ = probe(find_tool("ffprobe"), src)
        dout, _ = probe(find_tool("ffprobe"), dst)
        cuts = json.load(open(cj, encoding="utf-8"))
        assert cuts["fps"] == 30 and cuts["name"] == "in" and len(cuts["clips"]) == 3, cuts
        assert dout < din - 2.5, (din, dout)
        print(f"render test: OK ({din:.2f}s -> {dout:.2f}s)")


def main():
    if "--selftest" in sys.argv:
        return selftest()
    ap = argparse.ArgumentParser(description="Cut silences out of a video (jump cuts).")
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--db", type=float, default=-35, help="silence threshold in dB (default -35)")
    ap.add_argument("--min", type=float, default=0.5, help="min silence length to cut, s (default 0.5)")
    ap.add_argument("--pad", type=float, default=0.1, help="margin kept around speech, s (default 0.1)")
    ap.add_argument("--min-keep", type=float, default=0.15, help="drop kept segments shorter than this, s")
    ap.add_argument("--cuts-json", help="write kept segments as JSON for the DaVinci exporter")
    ap.add_argument("--dry-run", action="store_true", help="only print/write cuts, no render")
    run(ap.parse_args())


if __name__ == "__main__":
    main()

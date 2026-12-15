"""Cut list JSON -> NLE timeline (.otio / .fcpxml / .edl / .xml).

Usage:
  export_timeline.py cuts.json OUT.fcpxml     # format chosen by extension
  export_timeline.py --selftest

cuts.json: {"fps":30, "name":"Projeto", "clips":[{"src":"../brutos/a.mp4","in":1.5,"out":7.2}, ...]}
(src relative to the JSON file, times in seconds)
"""
import json
import pathlib
import subprocess
import sys
import tempfile

import opentimelineio as otio

# extension -> adapter name (fcp_xml needs the separate otio-fcp-adapter package)
ADAPTERS = {".otio": "otio_json", ".fcpxml": "fcpx_xml", ".edl": "cmx_3600", ".xml": "fcp_xml"}
DEFAULT_DURATION = 3600.0  # used when the file is missing or ffprobe fails


def probe_duration(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return float(out)
    except (OSError, subprocess.CalledProcessError, ValueError):
        return None


def build_timeline(cuts, base_dir):
    fps = float(cuts.get("fps", 30))
    rt = lambda s: otio.opentime.RationalTime(round(s * fps), fps)
    tl = otio.schema.Timeline(name=cuts.get("name", "Timeline"))
    tl.global_start_time = otio.opentime.RationalTime(0, fps)
    track = otio.schema.Track(name="V1", kind=otio.schema.TrackKind.Video)
    audio = otio.schema.Track(name="A1", kind=otio.schema.TrackKind.Audio)
    tl.tracks.extend([track, audio])
    durations = {}
    for i, c in enumerate(cuts["clips"]):
        src = (base_dir / c["src"]).resolve()
        if c["out"] <= c["in"]:
            raise ValueError(f"clip {i}: out ({c['out']}) <= in ({c['in']})")
        if src not in durations:
            durations[src] = probe_duration(src) if src.exists() else None
        dur = durations[src] or DEFAULT_DURATION
        if c["out"] > dur + 1 / fps:
            raise ValueError(f"clip {i}: out {c['out']}s beyond media duration {dur}s ({src.name})")
        ref = otio.schema.ExternalReference(
            target_url=src.as_uri(),
            available_range=otio.opentime.TimeRange(rt(0), rt(dur)),
        )
        ref.name = src.name
        clip = otio.schema.Clip(
            name=src.stem,  # EDL reel/clip name
            media_reference=ref,
            source_range=otio.opentime.range_from_start_end_time(rt(c["in"]), rt(c["out"])),
        )
        track.append(clip)
        audio.append(clip.clone())  # same cut on A1 so the sound comes along
    return tl


def export(json_path, out_path):
    json_path, out_path = pathlib.Path(json_path), pathlib.Path(out_path)
    adapter = ADAPTERS.get(out_path.suffix.lower())
    if not adapter:
        sys.exit(f"unknown extension {out_path.suffix}; use one of {', '.join(ADAPTERS)}")
    if adapter not in otio.adapters.available_adapter_names():
        sys.exit(f"adapter '{adapter}' not installed (pip install otio-fcp-adapter for .xml)")
    cuts = json.loads(json_path.read_text(encoding="utf-8"))
    tl = build_timeline(cuts, json_path.parent)
    otio.adapters.write_to_file(tl, str(out_path), adapter_name=adapter)
    return tl


def selftest():
    d = pathlib.Path(tempfile.mkdtemp(prefix="otio_selftest_"))
    cuts = {"fps": 30, "name": "Selftest", "clips": [
        {"src": "../brutos/a.mp4", "in": 1.5, "out": 7.2},
        {"src": "../brutos/b.mp4", "in": 0, "out": 4},
        {"src": "../brutos/a.mp4", "in": 10, "out": 12.5},
    ]}
    (d / "cuts").mkdir()
    jp = d / "cuts" / "cuts.json"
    jp.write_text(json.dumps(cuts), encoding="utf-8")
    avail = otio.adapters.available_adapter_names()
    print("adapters:", avail)
    for ext, name in ADAPTERS.items():
        if name not in avail:
            print(f"SKIP {ext}: adapter {name} not installed")
            continue
        out = d / f"out{ext}"
        export(jp, out)
        print(f"OK   {ext}: {out} ({out.stat().st_size} bytes)")
    tl = otio.adapters.read_from_file(str(d / "out.otio"))
    clips = list(tl.find_clips())
    assert len(clips) == 6, clips  # 3 video + 3 audio
    assert clips[0].source_range.start_time.value == 45, clips[0].source_range  # 1.5s @30fps
    assert clips[0].media_reference.target_url.endswith("brutos/a.mp4")
    assert abs(tl.duration().to_seconds() - 12.2) < 1e-6, tl.duration()
    print("selftest passed:", d)


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif len(sys.argv) == 3:
        export(sys.argv[1], sys.argv[2])
        print("wrote", sys.argv[2])
    else:
        sys.exit(__doc__)

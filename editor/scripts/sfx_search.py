#!/usr/bin/env python3
"""Search and download free/CC sound effects from the Openverse API (anonymous).

  sfx_search.py search "whoosh" [--n 10] [--commercial]
  sfx_search.py get ID [--out DIR]

API docs: https://api.openverse.org/v1/  (anonymous: max page_size 20, rate limited)
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.openverse.org/v1/audio/"
UA = "video-editor-toolkit/1.0"
DEFAULT_OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sfx"))


def fetch(url, retries=3):
    """GET url -> bytes. Retries on 429/5xx honoring Retry-After; exits cleanly on other errors."""
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if (e.code == 429 or e.code >= 500) and attempt < retries:
                wait = e.headers.get("Retry-After")
                wait = int(wait) if wait and wait.isdigit() else 2 ** (attempt + 1)
                print(f"HTTP {e.code}, retrying in {wait}s...", file=sys.stderr)
                time.sleep(min(wait, 120))
                continue
            body = e.read(300).decode("utf-8", "replace")
            sys.exit(f"HTTP {e.code} for {url}: {body}")
        except urllib.error.URLError as e:
            if attempt < retries:
                time.sleep(2 ** (attempt + 1))
                continue
            sys.exit(f"Network error for {url}: {e.reason}")


def get_json(url):
    return json.loads(fetch(url))


def search(q, n, commercial):
    # category=sound_effect is NOT sent: Freesound items (the bulk of SFX) have category=null and would be excluded.
    params = {"q": q, "page_size": max(1, min(n, 20))}
    if commercial:
        params["license_type"] = "commercial"
    data = get_json(API + "?" + urllib.parse.urlencode(params))
    results = data.get("results", [])
    if not results:
        print("No results.")
    for i, r in enumerate(results, 1):
        dur = r.get("duration")
        dur = f"{dur / 1000:.1f}s" if dur else "?"
        lic = f"{r.get('license', '?')} {r.get('license_version') or ''}".strip()
        print(f"{i:2}. {r.get('title')!s:<40.40} {dur:>7}  {lic:<10} {r.get('creator')!s:<20.20} {r['id']}")
    return results


def slug(s):
    s = re.sub(r"[^a-z0-9]+", "-", (s or "sound").lower()).strip("-")
    return s[:40] or "sound"


def get(audio_id, out):
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", audio_id):
        sys.exit(f"Not a valid Openverse id: {audio_id}")
    r = get_json(f"{API}{audio_id}/")
    url = r.get("url")
    if not url:
        sys.exit("Result has no download url.")
    ext = r.get("filetype") or os.path.splitext(urllib.parse.urlparse(url).path)[1].lstrip(".") or "mp3"
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"{slug(r.get('title'))}-{audio_id}.{ext}")
    data = fetch(url)
    with open(path, "wb") as f:
        f.write(data)
    lic = f"{r.get('license', '')} {r.get('license_version') or ''}".strip()
    line = (f"- **{os.path.basename(path)}**: \"{r.get('title')}\" by {r.get('creator')} | "
            f"License: {lic} ({r.get('license_url')}) | Source: {r.get('foreign_landing_url')}\n")
    credits = os.path.join(out, "CREDITS.md")
    new = not os.path.exists(credits)
    with open(credits, "a", encoding="utf-8") as f:
        if new:
            f.write("# Sound effect credits\n\n")
        f.write(line)
    print(f"Saved {path} ({len(data)} bytes)\nCredit appended to {credits}")


def main():
    p = argparse.ArgumentParser(description="Openverse sound effect search/download")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--n", type=int, default=10, help="results (max 20 anonymous)")
    s.add_argument("--commercial", action="store_true", help="only licenses allowing commercial use")
    g = sub.add_parser("get")
    g.add_argument("id")
    g.add_argument("--out", default=DEFAULT_OUT)
    a = p.parse_args()
    if a.cmd == "search":
        search(a.query, a.n, a.commercial)
    else:
        get(a.id, a.out)


if __name__ == "__main__":
    main()

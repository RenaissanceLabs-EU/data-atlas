#!/usr/bin/env python3
"""Render 1200x630 Open Graph preview images into assets/og/ using headless Chrome.

Usage:
  python3 tools/make_og.py                # render home, gaps, + curated/top countries & languages
  python3 tools/make_og.py --all          # render all countries and languages
  python3 tools/make_og.py --force        # overwrite existing images
"""
import functools
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PORT = 8846
FORCE = "--force" in sys.argv
ALL = "--all" in sys.argv
os.makedirs("assets/og", exist_ok=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def render(kind, item_id, out_jpg, profile):
    png = tempfile.mktemp(suffix=".png")
    url = f"http://127.0.0.1:{PORT}/tools/og/card.html?kind={kind}&id={item_id}"
    cmd = [
        CHROME,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-first-run",
        "--no-default-browser-check",
        f"--user-data-dir={profile}",
        "--window-size=1200,630",
        "--force-device-scale-factor=1",
        "--virtual-time-budget=5000",
        f"--screenshot={png}",
        url,
    ]
    subprocess.run(cmd, capture_output=True, timeout=60)
    if not os.path.exists(png) or os.path.getsize(png) < 5000:
        if os.path.exists(png):
            os.unlink(png)
        return False
    r = subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "84", png, "--out", out_jpg], capture_output=True)
    os.unlink(png)
    return r.returncode == 0


def main():
    atlas = json.load(open("data/atlas.json", encoding="utf-8"))
    jobs = [("home", "", "assets/og/home.jpg"), ("gaps", "", "assets/og/gaps.jpg")]

    if ALL:
        for c in atlas["countries"].values():
            jobs.append(("country", c["slug"], f"assets/og/country-{c['slug']}.jpg"))
        for code in atlas["languages"]:
            jobs.append(("lang", code, f"assets/og/lang-{code}.jpg"))
    else:
        # Priority countries (all countries with labs or curated languages + top economies)
        curated_langs = set(json.load(open("data/curated/flagship.json", encoding="utf-8")).get("languages", {}).keys())
        for c in atlas["countries"].values():
            if c["labs"] or any(lc in curated_langs for lc in c["primary_languages"]):
                jobs.append(("country", c["slug"], f"assets/og/country-{c['slug']}.jpg"))
        for code in curated_langs:
            if code in atlas["languages"]:
                jobs.append(("lang", code, f"assets/og/lang-{code}.jpg"))

    srv = serve()
    profile = tempfile.mkdtemp(prefix="data-og-")
    ok = skip = fail = 0
    try:
        for kind, item_id, out in jobs:
            if os.path.exists(out) and not FORCE:
                skip += 1
                continue
            try:
                if render(kind, item_id, out, profile):
                    ok += 1
                else:
                    fail += 1
                    print("failed:", out, flush=True)
            except Exception as e:
                fail += 1
                print("err:", out, e, flush=True)
            if (ok + fail) % 10 == 0:
                print(f"  {ok + fail}/{len(jobs)} done", flush=True)
    finally:
        srv.shutdown()
        shutil.rmtree(profile, ignore_errors=True)
    print(f"OG images: {ok} rendered, {skip} skipped, {fail} failed (total jobs {len(jobs)})")


if __name__ == "__main__":
    main()

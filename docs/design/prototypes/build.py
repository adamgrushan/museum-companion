#!/usr/bin/env python3
"""Assemble the screen prototypes into one page, and optionally screenshot them.

  python3 docs/design/prototypes/build.py                      # all parts -> screens.html (the page we publish)
  python3 docs/design/prototypes/build.py --only g2            # only parts/g2-*.html -> out/g2.html
  python3 docs/design/prototypes/build.py --only g2 --shot     # ...plus out/g2-light.png and out/g2-dark.png

Parts are HTML fragments in parts/, named g<N>-<slug>.html, assembled in name order.
Screenshots use the Google Chrome installed in /Applications, headless.
"""
import argparse
import math
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
KIT = HERE / "kit"
PARTS = HERE / "parts"
OUT = HERE / "out"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def assemble(parts):
    template = (KIT / "template.html").read_text()
    css = (KIT / "shared.css").read_text()
    defs = (KIT / "defs.svg.html").read_text()
    body = "\n".join(p.read_text() for p in parts)
    return (template.replace("/*KIT_CSS*/", css)
                    .replace("<!--KIT_DEFS-->", defs)
                    .replace("<!--PARTS-->", body))


def standalone(html):
    """Local previews need a real document; the published page gets its skeleton from the host."""
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
            '</head><body>' + html + '</body></html>')


def shoot(html_path, png_path, frames, theme):
    rows = max(1, math.ceil(frames / 4))
    height = 800 + rows * 1250
    url = html_path.as_uri() + f"?theme={theme}"
    profile = tempfile.mkdtemp(prefix="artroom-shot-")  # own profile, so several agents can shoot at once
    cmd = [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
           f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
           f"--window-size=1840,{height}", "--virtual-time-budget=6000", f"--screenshot={png_path}", url]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="group id, e.g. g2")
    ap.add_argument("--shot", action="store_true", help="also take light and dark screenshots (needs --only)")
    args = ap.parse_args()

    if args.only:
        parts = sorted(PARTS.glob(f"{args.only}-*.html"))
        if not parts:
            sys.exit(f"no parts/{args.only}-*.html yet")
        OUT.mkdir(exist_ok=True)
        html = assemble(parts)
        page = OUT / f"{args.only}.html"
        page.write_text(standalone(html))
        print(f"wrote {page}")
        if args.shot:
            frames = len(re.findall(r'class="frame[ "]', html))
            for theme in ("light", "dark"):
                png = OUT / f"{args.only}-{theme}.png"
                shoot(page, png, frames, theme)
                print(f"wrote {png}")
    else:
        parts = sorted(PARTS.glob("g*-*.html"))
        page = HERE / "screens.html"
        page.write_text(assemble(parts))
        OUT.mkdir(exist_ok=True)
        (OUT / "all.html").write_text(standalone(assemble(parts)))
        print(f"wrote {page} from {len(parts)} parts")


if __name__ == "__main__":
    main()

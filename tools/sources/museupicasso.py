#!/usr/bin/env python3
"""Museu Picasso, Barcelona: the online collection on museupicassobcn.cat.

Source: the "Collection > Artworks" list at https://museupicassobcn.cat/en/collection/artworks (4,810
works in 201 pages of 24 in November 2026) and each work page (/en/collection/artwork/... or /en/node/N); robots.txt
allows both. The site marks no works as on view, so we take every collection work that has an image.
Work pages give the inventory number (MPB ...), medium, dimensions, date and a web image served
through colleccions.eicub.net (the "large" rendition, about 1,200 px long edge).

Rights: Picasso (d. 1973) and the other artists are in copyright, so every work goes to restricted.json
with its web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/museupicasso.py
"""

import html
import json
import os
import re
import sys

from common import Downloader, clean, details_line

MUSEUM_ID = "museu-picasso"
BASE = "https://museupicassobcn.cat"


def text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment or ""))).strip()


def field(page, name):
    m = re.search(rf'class="field-{name}__content node-field__content">(.*?)</div>', page, re.S)
    return text(m.group(1)) or None if m else None


def listing(d):
    urls, pages, n = [], 1, 0
    while n < pages:
        body = d.get(f"{BASE}/en/collection/artworks?page={n}").decode("utf-8", "replace")
        if n == 0:
            pages = max([int(x) for x in re.findall(r"[?&]page=(\d+)", body)] + [0]) + 1
            print(f"  {pages} list pages", flush=True)
        urls += [u for u in re.findall(r'<article[^>]*about="(/en/[^"]+)"', body) if u not in urls]
        n += 1
    return urls


def work(d, about):
    cache = os.path.join(d.cache, "works", re.sub(r"[^A-Za-z0-9._-]+", "_", about.strip("/")) + ".json")
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            return json.load(f)
    page = d.get(BASE + about).decode("utf-8", "replace")
    page = re.sub(r"<script.*?</script>|<!--.*?-->", "", page, flags=re.S)
    m = re.search(r'<h1 class="node-title">(.*?)</h1>', page, re.S)
    img = re.search(r'id="main-carousel".*?<img src="([^"]+)"', page, re.S)
    desc = re.search(r'<div class="node-description">(.*?)</div>', page, re.S)
    rec = {
        "about": about, "title": text(m.group(1)) if m else None,
        "author": field(page, "autor"), "date": field(page, "fecha"), "medium": field(page, "tecnica"),
        "dimensions": field(page, "dimensiones"), "inventory": field(page, "numero-ingresos"),
        "image": html.unescape(img.group(1)).strip() if img else None,
        "description": clean(desc.group(1)) if desc else None,
    }
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False)
    return rec


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    urls = listing(d)
    print(f"{MUSEUM_ID}: {len(urls)} works listed", flush=True)
    restricted = []
    for n, about in enumerate(urls, 1):
        try:
            w = work(d, about)
        except Exception as error:
            if "403" in str(error) or "429" in str(error):
                print(f"STOPPING: {error}", file=sys.stderr)
                raise SystemExit(2)
            print(f"  page failed {about}: {error}", file=sys.stderr)
            continue
        if n % 200 == 0:
            print(f"  pages {n}/{len(urls)}", flush=True)
        if not (w["title"] and w["inventory"] and w["image"]):
            continue
        restricted.append({
            "id": w["inventory"], "title": w["title"], "artist": w["author"],
            "creatorInfo": ", ".join(p for p in (w["author"], w["date"]) if p) or None,
            "details": details_line(w["medium"], w["dimensions"]), "url": BASE + about,
            "imageURL": w["image"], "_downloadURL": w["image"], "onView": False,
            "writeup": w["description"],
        })
    d.finish([], restricted, {
        "source": "museupicassobcn.cat online collection (website pages)",
        "selection": "no works are marked on view on the site; every work in Collection > Artworks that has an image",
        "imageLicense": "in copyright (Picasso d. 1973 and others): internal use only",
        "terms": f"{BASE}/en/intellectual-property",
    })


if __name__ == "__main__":
    run()

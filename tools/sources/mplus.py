#!/usr/bin/env python3
"""M+, Hong Kong: visual art with images, from M+'s open collection data plus the website's object pages.

Sources: (1) https://github.com/mplusmuseum/collection-data (objects.csv, CC0): the list of objects, with
category and an image description (empty when the work has no image); no images, artists or on-view flag.
(2) www.mplus.org.hk/en/collection/objects/<slug>/ (allowed by robots.txt; slugs from the site's
sitemap): each page's embedded data has the English title, artist, medium, dimensions, copyright notice,
on-view flag and the image on M+'s Cloudinary host. (The site's GraphQL API is behind Cloudflare, so we
don't use it.)

Selection: Visual Art objects that have an image, in priority order Painting, Ink Art, Sculpture,
Installation, Drawing, Print, Photography, everything else, first 1,500 (pages are fetched at one a second
or slower, so the cap is lower than 3,000). A work goes to artworks.json only
when its page's copyright line says public domain; all others go to restricted.json with the web image
(M+'s largest rendition, about 820 px wide) in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/mplus.py
"""

import csv
import io
import json
import os
import re
import subprocess
import sys
import urllib.error

from common import Downloader, clean, creator_line, details_line, file_name

MUSEUM_ID = "m"
CSV_URL = "https://raw.githubusercontent.com/mplusmuseum/collection-data/master/objects.csv"
SITEMAP = "https://www.mplus.org.hk/en/sitemap.xml"
PAGE = "https://www.mplus.org.hk/en/collection/objects/{slug}/"
CAP = 1500
PRIORITY = ["Painting", "Ink Art", "Sculpture", "Installation", "Drawing", "Print", "Photography"]

# Evaluates the page's window.__NUXT__ (an obfuscated function expression) and prints the object data.
NODE = r"""
const fs = require('fs');
const html = fs.readFileSync(0, 'utf8');
const m = html.match(/window\.__NUXT__=(.*?)<\/script>/s);
if (!m) { console.log('null'); process.exit(0); }
const window = {};
const nuxt = eval(m[1].replace(/;\s*$/, ''));
const f = nuxt.fetch || {};
for (const k of Object.keys(f)) { if (f[k] && f[k].object) { console.log(JSON.stringify({object: f[k].object, medias: f[k].medias, constituents: f[k].constituents})); process.exit(0); } }
console.log('null');
"""


def norm(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def txt(field):
    return ((field or {}).get("en") or {}).get("txt") or None


def rank(row):
    cats = json.loads(row["category"] or "[]")
    for i, name in enumerate(PRIORITY):
        if name in cats:
            return i
    return len(PRIORITY)


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    csv_path = os.path.join(d.cache, "objects.csv")
    if not os.path.exists(csv_path):
        open(csv_path, "wb").write(d.get(CSV_URL))
    sitemap_path = os.path.join(d.cache, "sitemap-en.xml")
    if not os.path.exists(sitemap_path):
        open(sitemap_path, "wb").write(d.get(SITEMAP))
    slugs = {}
    for slug in re.findall(r"/en/collection/objects/([^/<]+)/", open(sitemap_path, encoding="utf-8").read()):
        slugs.setdefault(slug.rsplit("-", 1)[-1], slug)
    rows = [r for r in csv.DictReader(open(csv_path, encoding="utf-8-sig", newline=""))
            if "Visual Art" in (r["area"] or "") and r["images"] not in ("", "[]") and norm(r["objectNumber"]) in slugs]
    rows.sort(key=lambda r: (rank(r), r["sortNumber"]))
    rows = rows[:CAP]
    print(f"{MUSEUM_ID}: {len(rows)} visual-art objects with images and pages", flush=True)

    works, restricted = [], []
    os.makedirs(os.path.join(d.cache, "obj"), exist_ok=True)
    for count, row in enumerate(rows, 1):
        number = row["objectNumber"]
        slug = slugs[norm(number)]
        cache = os.path.join(d.cache, "obj", file_name(number) + ".json")
        if os.path.exists(cache):
            data = json.load(open(cache, encoding="utf-8"))
        else:
            try:
                html = d.get(PAGE.format(slug=slug))
            except urllib.error.HTTPError as error:
                print(f"  {number}: HTTP {error.code}", file=sys.stderr)
                continue
            out = subprocess.run(["node", "-e", NODE], input=html, capture_output=True, timeout=60)
            try:
                data = json.loads(out.stdout or "null")
            except ValueError:
                data = None
            if not data:
                print(f"  {number}: no object data", file=sys.stderr)
                continue
            json.dump(data, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
        if count % 200 == 0:
            print(f"  pages {count}/{len(rows)}", flush=True)
        obj = data["object"]
        media = next((m for m in data.get("medias") or [] if (m.get("images") or {}).get("secure_url")), None)
        if not media:
            continue
        image = media["images"]["secure_url"]
        names = [txt(c.get("name")) for c in data.get("constituents") or []]
        artist = ", ".join(n for n in names if n) or None
        date = txt(obj.get("displayDate"))
        rights = " ".join(txt(r.get("copyright")) or "" for r in obj.get("mplusRights") or [])
        record = {
            "id": number,
            "title": txt(obj.get("title")) or row["title"],
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(txt(obj.get("medium")), txt(obj.get("dimensions"))),
            "url": PAGE.format(slug=slug),
            "imageURL": image,
            "writeup": clean(((obj.get("scopeAndContent") or {}).get("en") or {}).get("txt")),
            "onView": True if obj.get("onView") else None,
        }
        if re.search(r"public domain|cc0", rights, re.I):
            works.append((image, record))
        else:
            restricted.append({**record, "_downloadURL": image})
    d.finish(works, restricted, {
        "source": "M+ open collection data (GitHub, CC0) plus mplus.org.hk object pages", "endpoint": CSV_URL,
        "selection": "Visual Art objects with an image, in order Painting, Ink Art, Sculpture, Installation, "
                     "Drawing, Print, Photography, others; first 1,500 (cap lowered from 3,000 for download time). The on-view flag comes from each page "
                     "(no on-view-only filter is reachable: the site's search API is behind Cloudflare)",
        "dataLicense": "CC0", "imageLicense": "in copyright unless the page says public domain: internal use only",
        "terms": "https://www.mplus.org.hk/en/terms-of-use/",
    })


if __name__ == "__main__":
    run()

#!/usr/bin/env python3
"""Institute of Contemporary Art, Boston (ICA): its collection works on icaboston.org.

Source: the museum's WordPress site. Its artwork sitemap (artwork-sitemap.xml, ~335 pages /art/<artist>/<work>/)
lists the collection works; each page gives title, artist, year, materials, dimensions, credit line and
accession number, an essay, and the photo (the page's og:image, shrunk to 1,200 px). robots.txt disallows search
URLs and /wp-json/ (which we don't use); one request a second.

Selection: the site doesn't say what is on view: every collection work with a photo (all fit under 3,000),
paintings and sculpture first.

Rights: contemporary art with per-work copyright lines (e.g. "© Doris Salcedo"), so every work goes to
restricted.json with the museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/icaboston.py
"""

import re

from common import Downloader, creator_line, details_line
from sitepages import page, meta, text

MUSEUM_ID = "institute-of-contemporary-art-boston"
SITE = "https://www.icaboston.org"
FLAT = ("canvas", "panel", "paper", "linen", "board", "oil", "acrylic")
SOLID = ("bronze", "steel", "wood", "concrete", "marble", "aluminum", "ceramic", "glass", "plaster", "resin", "fiberglass")
MEDIA = ("video", "film", "sound", "digital", "projection")


def field(body, name):
    m = re.search(r'field-name-field-%s[^"]*"[^>]*>(.*?)</div>\s*(?:</div>\s*)*<div class="field' % name, body, re.S)
    return text(m.group(1)) if m else None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    sitemap = d.get(SITE + "/artwork-sitemap.xml").decode("utf-8")
    paths = list(dict.fromkeys(re.findall(r"<loc>https://www\.icaboston\.org/(art/[^<]+?)/?</loc>", sitemap)))
    print(f"{MUSEUM_ID}: {len(paths)} artwork pages")
    records = []
    for path in paths:
        try:
            body = page(d, f"{SITE}/{path}/", path.replace("/", "-")[:150])
        except Exception as error:
            print(f"  {path}: {error}")
            continue
        image = meta(body, "og:image")
        if not image or "wp-content/uploads" not in image:
            continue
        header = body.split('id="block-ds-extras-artwork-header"', 1)[-1].split('<div id="main">', 1)[0]
        title = re.search(r'<h1 class="page-title">(.*?)</h1>', header, re.S)
        artists = [text(a) for a in re.findall(r'<div class="artist[^"]*">\s*<a [^>]*>(.*?)</a>', header, re.S)]
        year = re.search(r'field-name-field-year.*?<div class="field-item[^"]*">(.*?)</div>', header, re.S)
        materials = re.search(r'field-name-field-materials[^>]*>(.*?)</div>', header, re.S)
        dims = re.search(r'field-name-field-dimensions[^>]*>(.*?)</div>', header, re.S)
        notes = header.split("field-name-field-notes", 1)[1] if "field-name-field-notes" in header else ""
        note_items = [text(x) for x in re.findall(r'<div class="field-item[^"]*">(.*?)</div>', notes, re.S)]
        number = next((n for n in note_items if n and re.fullmatch(r"[\d.]+[a-zA-Z0-9.-]*", n)), None)
        credit = next((n for n in note_items if n and n != number), None)
        main = body.split('<div id="main">', 1)[-1]
        essay = re.search(r'field-name-body.*?<div class="field-item[^"]*">(.*?)</div>', main, re.S)
        artist = ", ".join(a for a in artists if a) or None
        mats = (text(materials.group(1)) if materials else "") or ""
        low = mats.lower()
        rank = 2 if any(w in low for w in MEDIA) else 0 if any(w in low for w in FLAT + SOLID) else 1
        records.append((rank, {
            "id": number or "ica-" + path.rsplit("/", 1)[-1],
            "title": text(title.group(1)) if title else "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, text(year.group(1)) if year else None),
            "details": details_line(mats or None, text(dims.group(1)) if dims else None, credit),
            "url": f"{SITE}/{path}/",
            "imageURL": image,
            "writeup": text(essay.group(1)) if essay else None,
            "_downloadURL": image,
        }))
    records.sort(key=lambda p: p[0])
    seen, restricted = set(), []
    for _, rec in records:
        if rec["id"] in seen:
            rec["id"] += " (" + rec["url"].rstrip("/").rsplit("/", 1)[1] + ")"
        seen.add(rec["id"])
        restricted.append(rec)
    d.finish([], restricted, {
        "source": "icaboston.org artwork pages (/art/<artist>/<work>/, from the site's artwork sitemap)",
        "endpoint": SITE + "/artwork-sitemap.xml",
        "selection": "every collection work with a photo (the site doesn't say what is on view), paintings and "
                     "sculpture first, video and sound last",
        "imageLicense": "© the artists (per-work credit lines): internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()

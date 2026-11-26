#!/usr/bin/env python3
"""Aga Khan Museum (Toronto): its online collection on collections.agakhanmuseum.org.

Source: the museum's collection site (an EnMobi site). https://collections.agakhanmuseum.org/collection/index.html
lists the ~1,000 objects of the online collection, 18 a page (?page=N), each linking /collection/artifact/<slug>.
Each object page gives the title and subtitle, accession number (AKM...), place, dimensions, date, materials
and technique, an English text on most objects, and the photos (we take the first, full size, shrunk to
1,200 px). There is no robots.txt (404); we go at one request a second.

Selection: the site doesn't say what is on view: every object in the online collection with a photo, paintings
(including manuscript folios and miniatures) first (all fit under 3,000).

Rights: the object photos are licensed CC BY-NC 4.0 ("Copyright: Creative Commons CC BY-NC 4.0 CA", photo
credit "© The Aga Khan Museum"). Non-commercial is not open enough for artworks.json (as in smb.py), so every
object goes to restricted.json with the image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/agakhan.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "the-aga-khan-museum"
SITE = "https://collections.agakhanmuseum.org"
INDEX = SITE + "/collection/index.html"
PAINTING = ("painting", "folio", "portrait", "miniature", "watercolour", "watercolor", "manuscript", "drawing")


def listing(d):
    slugs, n = [], 1
    while n <= 200:
        body = page(d, INDEX if n == 1 else f"{INDEX}?page={n}", f"index-{n:03d}")
        new = [s for s in re.findall(r'href="/collection/artifact/([^"]+)"', body) if s not in slugs]
        if not new:
            return slugs
        slugs += list(dict.fromkeys(new))
        n += 1
    return slugs


def field(body, label):
    m = re.search(r"<li><strong>%s:</strong>(.*?)</li>" % re.escape(label), body, re.S)
    return text(m.group(1)) if m else None


def parse(slug, body):
    content = body.split('<div class="detailsContent"', 1)[-1]
    title = re.search(r"<h5>(.*?)</h5>", content, re.S)
    subtitle = re.search(r"<h6[^>]*>(.*?)</h6>", content, re.S)
    texts = re.findall(r'<div class="detailsContent" style="float: none;">(<p>.*?)</div>', body, re.S)
    image = re.search(r'<img id="image-zoom-1" src="([^"]+)"', body) or \
        re.search(r'<img src="(/dataset-images/[^"]+?)(?:/\d+)?" alt="[^"]*" data-img-index="1"', body)
    licence = re.search(r'Copyright:\s*<a [^>]*>(.*?)</a>', body, re.S)
    title, subtitle = (text(m.group(1)) if m else None for m in (title, subtitle))
    return subtitle, {
        "id": field(body, "Accession Number") or f"akm-{slug}",
        "title": title or subtitle or "Untitled",
        "artist": field(body, "Artist"),
        "creatorInfo": creator_line(field(body, "Artist"), field(body, "Date")),
        "details": details_line(subtitle if subtitle and subtitle != title else None, field(body, "Place"),
                                field(body, "Materials and Technique"), field(body, "Dimensions"),
                                f"Image: {text(licence.group(1))}" if licence else None),
        "url": f"{SITE}/collection/artifact/{slug}",
        "imageURL": SITE + html.unescape(image.group(1)) if image else None,
        "writeup": text(texts[0]) if texts else None,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    slugs = listing(d)
    print(f"{MUSEUM_ID}: {len(slugs)} objects in the online collection")
    records = []
    for n, slug in enumerate(slugs, 1):
        try:
            body = page(d, f"{SITE}/collection/artifact/{slug}", "artifact-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        subtitle, rec = parse(slug, body)
        if not rec["imageURL"]:
            continue
        kind = " ".join(x or "" for x in (subtitle, rec["title"], rec["details"])).lower()
        records.append((0 if any(w in kind for w in PAINTING) else 1, rec))
        if n % 100 == 0:
            print(f"  {n}/{len(slugs)} object pages")
    records.sort(key=lambda p: p[0])
    restricted, seen = [], set()
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({rec['url'].rsplit('/', 1)[1]})"
        seen.add(rec["id"])
        restricted.append({**rec, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "collections.agakhanmuseum.org (collection index pages and /collection/artifact/<slug> pages)",
        "endpoint": INDEX,
        "selection": "every object in the online collection with a photo (the site doesn't say what is on view), "
                     "paintings, folios and miniatures first",
        "imageLicense": "CC BY-NC 4.0 (© The Aga Khan Museum): non-commercial, so kept as internal use only",
        "terms": "https://agakhanmuseum.org/copyright-policy/",
    })


if __name__ == "__main__":
    run()

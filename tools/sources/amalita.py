#!/usr/bin/env python3
"""Colección AMALITA (Colección de Arte Amalia Lacroze de Fortabat, Buenos Aires): coleccionamalita.org.ar.

Source: the museum's Kirby site. The collection page (/coleccion) and its two halves (/arte-argentino,
/arte-internacional) link every work page /coleccion/<slug> (~255). Each page gives the title, artist, date,
technique and dimensions, an "Expuesta" badge when the work is on display, often a Spanish text, and the photo
(full size, shrunk to 1,200 px here). robots.txt answers with a server error (the CMS has no robots route), so
there are no rules to follow; we go at one request a second.

Selection: works the page badges "Expuesta" (on display), onView true; the rest of the online collection is
skipped.

Rights: no licence is stated, so every work goes to restricted.json with the site's image in
images-restricted/ for internal use only (see common.py). The texts are Spanish, so they go in writeupDutch
("the museum's language").

Usage: python3 tools/sources/amalita.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "amalita-collection"
SITE = "https://coleccionamalita.org.ar"
LISTS = ["/coleccion", "/arte-argentino", "/arte-internacional"]


def parse(url, body):
    m = re.search(r'data-featherlight="([^"]+)"', body) or re.search(r'<div class="obra-img">.*?<img src="([^"]+)"', body, re.S)
    if not m:
        return None
    image = html.unescape(m.group(1))
    info = re.search(r'<div class="obra-info">(.*?)</div>', body, re.S)
    info = info.group(1) if info else ""
    title = text((re.search(r"<h1>(.*?)</h1>", info, re.S) or [None, ""])[1])
    artist = text((re.search(r"<h2>(.*?)</h2>", info, re.S) or [None, ""])[1])
    date = text((re.search(r"<date>(.*?)</date>", info, re.S) or [None, ""])[1])
    technique = text((re.search(r'<p class="obra-tecnica">(.*?)</p>', info, re.S) or [None, ""])[1])
    essay = text((re.search(r'<p class="obra-text">(.*?)</p>', info, re.S) or [None, ""])[1])
    on_view = bool(re.search(r'class="badge expuesta"', info))
    return {
        "id": "amalita-" + url.rstrip("/").rsplit("/", 1)[1],
        "title": title or "Sin título",
        "artist": artist,
        "creatorInfo": creator_line(artist, date if date and date.lower() not in ("s/f", "s. f.") else None),
        "details": details_line((technique or "").rstrip(". ")),
        "url": url,
        "imageURL": image,
        "onView": True if on_view else None,
        "writeupDutch": essay,
        "_downloadURL": image,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    urls = set()
    for path in LISTS:
        urls |= set(re.findall(r'https://coleccionamalita\.org\.ar/coleccion/[a-z0-9-]+', page(d, SITE + path, path.strip("/"))))
    urls = sorted(urls)
    print(f"{MUSEUM_ID}: {len(urls)} work pages", flush=True)
    records = []
    for n, url in enumerate(urls, 1):
        try:
            record = parse(url, page(d, url, "work-" + url.rsplit("/", 1)[1]))
        except Exception as error:
            print(f"  {url}: {error}", flush=True)
            continue
        if record:
            records.append(record)
        if n % 50 == 0:
            print(f"  pages {n}/{len(urls)}", flush=True)
    print(f"{MUSEUM_ID}: {len(records)} works with a photo, {sum(1 for r in records if r.get('onView'))} on display", flush=True)
    records = [r for r in records if r.get("onView")]
    d.finish([], records, {
        "source": "coleccionamalita.org.ar work pages (linked from /coleccion, /arte-argentino, /arte-internacional)",
        "endpoint": SITE + "/coleccion",
        "selection": "works badged 'Expuesta' (on display) on their work pages, onView true",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE,
    })


if __name__ == "__main__":
    run()

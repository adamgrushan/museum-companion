#!/usr/bin/env python3
"""Museo de Arte Moderno de Bogotá (MAMBO): its collection site coleccion.mambogota.com.

Source: the site's own pages, no key or login. The front page lists the collection 30 works a page
(?c_page=N, ~1,800 works) as cards with the object number (OBJ#####), title, artist and year. Each work
page /obra/?obra=<OBJ> adds technique and dimensions, but the server takes ~12 s per work page, so we use the
cards and read a work page only if an earlier run cached it. Images come from
https://artkollection.mambogota.com/images/<OBJ>_500.jpg, the only size the image host serves (500 px).
robots.txt has no rules; the image host has none (404). One request a second.

Selection: every work in the online collection with an image (the site doesn't say what is on view; all fit
under 3,000).

Rights: modern and contemporary art, no licence stated ("Todos los derechos reservados"), so every work goes
to restricted.json with the site's image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/mambo.py
"""

import html
import os
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "bogota-museum-of-modern-art"
SITE = "https://coleccion.mambogota.com"
FIRST = ("óleo", "oleo", "acrílico", "acrilico", "lienzo", "tela", "temple", "bronce", "hierro", "acero", "madera",
         "mármol", "marmol", "piedra", "aluminio", "escultura")


def listing(d):
    cards, number = {}, 1
    while True:
        body = page(d, f"{SITE}/?c_page={number}", f"list-{number:03d}")
        found = re.findall(r'<a href="https://coleccion\.mambogota\.com/obra/\?obra=(OBJ\d+)">\s*<div class="card__img">'
                           r'\s*<img src="([^"]+)".*?<h2 class="title">(.*?)</h2>\s*<span class="title title--author">(.*?)</span>'
                           r'\s*<p class="title title--date">(.*?)</p>', body, re.S)
        new = 0
        for obj, image, title, author, date in found:
            if obj not in cards:
                cards[obj] = {"image": html.unescape(image), "title": text(title), "artist": text(author), "date": text(date)}
                new += 1
        if not new or f"?c_page={number + 1}" not in body:
            break
        number += 1
    return cards


def field(body, label):
    m = re.search(r">\s*%s\s*</[^>]+>\s*<[^>]+>(.*?)</" % re.escape(label), body, re.S)
    return text(m.group(1)) if m else None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    cards = listing(d)
    print(f"{MUSEUM_ID}: {len(cards)} works listed", flush=True)
    records = []
    for n, (obj, card) in enumerate(sorted(cards.items()), 1):
        url = f"{SITE}/obra/?obra={obj}"
        # The work pages take ~12 s each to load (~6 h for the collection), so we read them only when they're
        # already cached and otherwise keep the list's title, artist and year.
        cached = os.path.join(d.cache, "pages", "work-" + obj + ".html")
        body = page(d, url, "work-" + obj) if os.path.exists(cached) else ""
        technique, size, year = field(body, "Técnica"), field(body, "Dimensiones"), field(body, "Año") or card["date"]
        records.append({
            "id": obj,
            "title": card["title"] or "Sin título",
            "artist": card["artist"],
            "creatorInfo": creator_line(card["artist"], year),
            "details": details_line(technique, size),
            "url": url,
            "imageURL": card["image"],
            "_downloadURL": card["image"],
        })
        if n % 200 == 0:
            print(f"  work pages {n}/{len(cards)}", flush=True)
    records.sort(key=lambda r: 0 if any(w in (r.get("details") or "").lower() for w in FIRST) else 1)
    d.finish([], records[:3000], {
        "source": "coleccion.mambogota.com list and work pages; images from artkollection.mambogota.com (500 px)",
        "endpoint": SITE,
        "selection": "every work in the online collection with an image (the site doesn't say what is on view), "
                     "paintings and sculpture first",
        "imageLicense": "no licence stated (all rights reserved): internal use only",
        "terms": SITE,
    })


if __name__ == "__main__":
    run()

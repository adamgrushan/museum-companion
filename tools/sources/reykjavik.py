#!/usr/bin/env python3
"""Reykjavik Art Museum (Listasafn Reykjavíkur: Hafnarhús, Kjarvalsstaðir, Ásmundarsafn): its collection
("Safneign") on listasafnreykjavikur.is.

Source: the museum's Next.js site. The collection list https://listasafnreykjavikur.is/safneign?page=<n> pages
through all ~8,500 works, 24 a page, and embeds each page's records as JSON (__NEXT_DATA__): title, artist,
year, category (Málverk, Skúlptúr, Teikning, ...), height and width, whether it is an outdoor work and its
location, and the image (a 2,000 px rendition on the museum's Azure blob storage, shrunk to 1,200 px). We need
no work pages. robots.txt allows everything; one request a second. (In the morning of 2026-11-26 every
collection page answered 500 for a few hours; it came back later that day.)

Selection: the site doesn't say what is on view indoors: outdoor works first (public art in Reykjavík, with
their location in details; onView isn't set), then paintings, sculpture, installations, textiles, mixed media
and other works, then collages, prints and drawings: every work with an image (8,492 of the 8,515 listed on
2026-11-26).

Rights: no licence is stated (mostly 20th-century Icelandic art), so every work goes to restricted.json with the
museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/reykjavik.py
"""

import json
import re
import time

from common import Downloader, creator_line, details_line
from sitepages import page

MUSEUM_ID = "reykjavik-art-museum"
SITE = "https://listasafnreykjavikur.is"
LIST = SITE + "/safneign"
ORDER = ("Málverk", "Skúlptúr", "Innsetning", "Textíll", "Fjöltækni", "Annað", "Ljósmyndun", "Samklipp", "Grafík",
         "Teikning", "Bóklist")


def collection(body):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    return json.loads(m.group(1))["props"]["pageProps"]["collection"] if m else {}


def listing_page(d, n):
    """The site has had outages (500s, timeouts): wait five minutes and retry, for up to an hour."""
    for attempt in range(12):
        try:
            return page(d, f"{LIST}?page={n}", f"list-{n:04d}")
        except Exception as error:
            print(f"  page {n}: {error}; retrying in 5 minutes")
            time.sleep(300)
    raise SystemExit(f"{MUSEUM_ID}: page {n} still failing after an hour; stopped (rerun resumes)")


def items(d):
    out, n = [], 1
    while n < 1000:
        c = collection(listing_page(d, n))
        batch = c.get("items") or []
        out += batch
        if not batch or n * (c.get("size") or 24) >= (c.get("total") or 0):
            return out
        n += 1
    return out


def name(artist):
    """'Visser, Kees' -> 'Kees Visser'"""
    n = (artist or {}).get("name")
    if n and n.count(", ") == 1:
        last, first = n.split(", ")
        n = f"{first} {last}"
    return n


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    works = items(d)
    print(f"{MUSEUM_ID}: {len(works)} works in the collection")
    records = []
    for w in works:
        image = (w.get("image") or {}).get("large") or (w.get("image") or {}).get("small")
        if not image:
            continue
        size = " × ".join(x for x in (w.get("height"), w.get("width")) if x)
        artist = name(w.get("artist"))
        cat = w.get("category") or ""
        rank = (0 if w.get("outdoor") else 1, ORDER.index(cat) if cat in ORDER else len(ORDER))
        records.append((rank, {
            "id": f"LR {w['id']}",
            "title": w.get("title") or "Án titils",
            "artist": artist,
            "creatorInfo": creator_line(artist, w.get("year")),
            "details": details_line(cat or None, f"{size} cm" if size else None,
                                    "útilistaverk" if w.get("outdoor") else None, w.get("location") or None),
            "url": f"{LIST}/verk/{w['slug']}",
            "imageURL": image,
        }))
    records.sort(key=lambda r: r[0])
    restricted = [{**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]} for _, rec in records]
    d.finish([], restricted, {
        "source": "listasafnreykjavikur.is Safneign (collection list pages, embedded JSON)",
        "endpoint": LIST,
        "selection": "every work with an image: outdoor works first, then paintings, sculpture, installations and "
                     "other works, then collages, prints and drawings (the site doesn't say what is on view indoors)",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE,
    })


if __name__ == "__main__":
    run()

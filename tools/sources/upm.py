#!/usr/bin/env python3
"""Museum of Decorative Arts in Prague (Uměleckoprůmyslové museum, UPM): its online collection.

Source: UPM's collection site https://sbirky.upm.cz/ is a Nuxt app over the public JSON API of the "Sbírky umění"
back end it shares with the Moravian Gallery: https://admin.sbirky-umeni.cz/api/v1/items (no key or login), which
we filter to UPM with filter[gallery]=Umeleckopriemyselné múzeum v Prahe, UPM (~7,600 records). Each record has
title, authors, dating, work type, medium, technique, measurements, the sub-collection, exhibitions, an is_free
(public domain) flag and a description; the photo comes from admin.sbirky-umeni.cz/dielo/nahlad/<id>/800 (800 px;
that host's robots.txt only disallows zoom/order/download paths). One request a second.

Selection: the site doesn't say what is on view. Works listed in UPM's permanent exhibition "ART, LIFE. Umění pro
život" (2023-) first, then applied art and sculpture, then the rest (graphic design, drawings, photography, prints):
every record with an image (7,570 of the 7,606 on 2026-11-26). onView is not set (the exhibition field doesn't say
the work is still shown).

Rights: records flagged is_free go to artworks.json; the rest to restricted.json with the museum's web image in
images-restricted/ for internal use only (see common.py). Descriptions are Czech, so they go in writeupDutch.

Usage: python3 tools/sources/upm.py
"""

from common import Downloader, creator_line, details_line, query_url
from sitepages import text

MUSEUM_ID = "museum-of-decorative-arts-in-prague"
API = "https://admin.sbirky-umeni.cz/api/v1/items"
GALLERY = "Umeleckopriemyselné múzeum v Prahe, UPM"
SITE = "https://sbirky.upm.cz"
FIRST = ("úžitkové umenie", "plastika", "sochárstvo", "maliarstvo")


def rank(c):
    if "ART, LIFE" in (c.get("exhibition") or ""):
        return 0
    return 1 if any(w in FIRST for w in c.get("work_type") or []) else 2


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    items, page = [], 1
    while True:
        data = d.json(query_url(API, {"size": 500, "page": page, "filter[gallery]": GALLERY}), f"items-{page:03d}.json")
        items += [x["content"] for x in data.get("data") or []]
        if page >= data.get("last_page", 1) or not data.get("data"):
            break
        page += 1
    items = [c for c in items if c.get("has_image") and c.get("gallery") == GALLERY]
    print(f"{MUSEUM_ID}: {len(items)} records with images", flush=True)
    items.sort(key=rank)
    works, restricted = [], []
    for c in items:
        artist = ", ".join(c.get("authors_formatted") or []) or None
        if artist and artist.lower().startswith(("neznámý", "neznámy")):
            artist = None
        url = f"https://admin.sbirky-umeni.cz/dielo/nahlad/{c['id']}/800"
        record = {
            "id": c["id"],
            "title": c.get("title") or "Bez názvu",
            "artist": artist,
            "creatorInfo": creator_line(artist, c.get("dating")),
            "details": details_line(", ".join(c.get("work_type") or []), ", ".join(c.get("medium") or []),
                                    ", ".join(c.get("technique") or []), "; ".join(c.get("measurement") or []),
                                    c.get("related_work")),
            "url": f"{SITE}/items/{c['id']}",
            "imageURL": url,
            "writeupDutch": text(c.get("description")),
        }
        if c.get("is_free"):
            works.append((url, record))
        else:
            restricted.append({**record, "_downloadURL": url})
    d.finish(works, restricted, {
        "source": "admin.sbirky-umeni.cz/api/v1/items (the public API behind sbirky.upm.cz), filtered to UPM",
        "endpoint": API,
        "selection": "the site doesn't say what is on view: works in UPM's permanent exhibition 'ART, LIFE' first, then "
                     "applied art and sculpture, then the rest; every record with an image",
        "imageLicense": "is_free (public domain) records in artworks.json; the rest restricted (internal use only)",
        "terms": SITE + "/about",
    })


if __name__ == "__main__":
    run()

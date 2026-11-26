#!/usr/bin/env python3
"""Zentrum Paul Klee (Bern): its catalogue of works ("Werkkatalog Paul Klee", www.zpk.org/en/katalog).

Source: the catalogue page is a script app that reads one static JSON file,
https://katalogverwaltung.zpk.org/klee-catalog.json (no key or login; ~3,900 works by Paul Klee), with
German/English/French titles and techniques, date, Klee's own work number, dimensions, credit line, an
"exhibited" flag with the presentation's name, and an image file served from
https://katalogverwaltung.zpk.org/klee-images/<file> (up to 2,000 px; shrunk to 1,200 px here). The
catalogue host has no robots.txt (404); zpk.org's allows everything but /private/. One request a second.

Selection: the 87-odd works the catalogue marks exhibited (in the collection presentation "Kosmos Klee",
onView true) first; ZPK changes that presentation often, so the rest of the catalogue with images follows,
paintings first, then sculpture and puppets, coloured works on paper, and drawings and prints: every work with
an image (3,887 of the 3,935 in the catalogue on 2026-11-26).

Rights: Paul Klee died in 1940, so the works are public domain, but the site states no licence for its
photographs (it sells image requests), so every work goes to restricted.json with the catalogue image in
images-restricted/ for internal use only (see common.py), like the other museum sites without a licence.

Usage: python3 tools/sources/zpk.py
"""

import urllib.parse

from common import Downloader, creator_line, details_line

MUSEUM_ID = "zentrum-paul-klee"
CATALOG = "https://katalogverwaltung.zpk.org/klee-catalog.json"
IMAGES = "https://katalogverwaltung.zpk.org/klee-images/"
PAGE = "https://www.zpk.org/en/katalog?work={}"
PAINTING = ("oil", "tempera", "glass painting", "coloured paste", "gouache", "distemper", "on canvas", "on jute",
            "on panel", "on cardboard; ")
SCULPTURE = ("puppet", "plaster", "sculpture", "bronze", "wood", "statue")
COLOUR = ("watercolour", "pastel", "coloured")


def rank(work):
    if work.get("exhibited"):
        return 0
    technique = (work.get("techniqueEn") or work.get("technique") or "").lower()
    first = technique.split(" on ")[0]
    if any(w in first for w in PAINTING):
        return 1
    if any(w in technique for w in SCULPTURE):
        return 2
    if any(w in first for w in COLOUR):
        return 3
    return 4


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    catalog = d.json(CATALOG, "klee-catalog.json")
    with_image = [w for w in catalog if w.get("file")]
    print(f"{MUSEUM_ID}: {len(catalog)} works, {len(with_image)} with an image, "
          f"{sum(1 for w in with_image if w.get('exhibited'))} exhibited")
    with_image.sort(key=lambda w: (rank(w), w.get("year") or 9999, w["id"]))
    restricted = []
    for w in with_image:
        title = w.get("titleEn") or w.get("title") or "Untitled"
        image = IMAGES + urllib.parse.quote(w["file"])
        restricted.append({
            "id": f"zpk-{w['id']}",
            "title": title,
            "artist": w.get("artist") or "Paul Klee",
            "creatorInfo": creator_line(w.get("artist") or "Paul Klee", w.get("date")),
            "details": details_line(
                w.get("techniqueEn") or w.get("technique"), w.get("dimensions"),
                f"original title: {w['title']}" if w.get("title") and w["title"] != title else None,
                f"work number {w['workNumber']}" if w.get("workNumber") else None,
                w.get("creditlineEn") or w.get("creditline"),
                f"on view in “{w['exhibition']}”" if w.get("exhibited") and w.get("exhibition") else None),
            "url": PAGE.format(w["id"]),
            "imageURL": image,
            "onView": True if w.get("exhibited") else None,
            "_downloadURL": image,
        })
    d.finish([], restricted, {
        "source": "Zentrum Paul Klee catalogue of works (www.zpk.org/en/katalog), read from the JSON file its page loads",
        "endpoint": CATALOG,
        "selection": "works the catalogue marks exhibited (collection presentation, onView true) first, then the rest "
                     "of the catalogue with images: paintings, sculpture and puppets, coloured works on paper, "
                     "drawings and prints",
        "imageLicense": "no licence stated for the photographs (Klee's works themselves are public domain): internal use only",
        "terms": "https://www.zpk.org/en/image-requests",
    })


if __name__ == "__main__":
    run()

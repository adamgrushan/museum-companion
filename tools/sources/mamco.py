#!/usr/bin/env python3
"""MAMCO Genève (Musée d'art moderne et contemporain): its online catalogue.

Source: https://www.mamco.ch/fr/1017/Catalogue. The catalogue page loads its tiles from the same URL with
?data=true (the page's own jQuery request, sent with X-Requested-With: XMLHttpRequest): one JSON with every work
online (~3,970: artist, title, year, material, owner/credit, inventory number, page link and image file). Each
work's page shows the photo at /download/collection/ap/<file> (shrunk to 1,200 px here). robots.txt asks for
Crawl-delay: 10, so every request is 10 s apart: ~11 hours for all ~3,970 images.

Selection: the site doesn't say what is on view: every work with an image (3,971 on 2026-11-26), paintings
(huile, acrylique, peinture) and sculpture/installations first.

Rights: contemporary art; no licence is stated, so every work goes to restricted.json with the museum's web image
in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/mamco.py
"""

import re

from common import Downloader, creator_line, details_line

MUSEUM_ID = "mamco"
SITE = "https://www.mamco.ch"
PAINT = ("huile", "acrylique", "peinture", "tempera", "gouache sur toile", "laque", "émail")
SOLID = ("bronze", "bois", "acier", "métal", "metal", "plâtre", "marbre", "ensemble", "assemblage", "installation",
         "objet", "résine", "verre", "céramique", "aluminium", "néon")
LATE = ("vidéo", "video", "film", "son ", "pochette", "disque", "impression", "tirage", "photographie")


def rank(t):
    m = (t["data"].get("material") or "").lower()
    if any(w in m for w in PAINT):
        return 0
    if any(w in m for w in SOLID):
        return 1
    return 3 if any(w in m for w in LATE) else 2


def title_case(s):
    return " ".join(w[:1].upper() + w[1:] for w in (s or "").split()) or None


def run():
    d = Downloader(MUSEUM_ID, delay=10.0, workers=1)
    d.max_side = 1200
    data = d.json(SITE + "/fr/1017/Catalogue?data=true", "catalogue.json", headers={"X-Requested-With": "XMLHttpRequest"})
    tiles = [t for t in data.get("tiles") or [] if (t.get("image") or {}).get("src") and t.get("href")]
    print(f"{MUSEUM_ID}: {len(tiles)} works with images", flush=True)
    tiles.sort(key=rank)
    restricted, seen = [], set()
    for t in tiles:
        info = t["data"]
        src = t["image"]["src"]
        url = SITE + re.sub(r"^/download/collection/ap/w\d+/", "/download/collection/ap/", src)
        artist = (t.get("name") or {}).get("val") or title_case(info.get("name"))
        title_parts = (t.get("title") or {}).get("val") or []
        title = (title_parts[0] if title_parts else None) or title_case(info.get("title")) or "Sans titre"
        number = info.get("inv") or f"mamco-{info.get('oid')}"
        if number in seen:
            number = f"{number} ({info.get('oid')})"
        seen.add(number)
        restricted.append({
            "id": number,
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(artist, info.get("completed")),
            "details": details_line(info.get("material"), info.get("owner")),
            "url": SITE + t["href"],
            "imageURL": url,
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": "mamco.ch online catalogue (the catalogue page's JSON, /fr/1017/Catalogue?data=true)",
        "endpoint": SITE + "/fr/1017/Catalogue",
        "selection": "the site doesn't say what is on view: every work with an image, paintings and "
                     "sculpture/installations first",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()

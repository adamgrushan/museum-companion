#!/usr/bin/env python3
"""Sukiennice Museum (Gallery of 19th-Century Polish Art, National Museum in Kraków): the works on display.

Source: the National Museum in Kraków's digital collections (https://zbiory.mnk.pl, an Angular app over the public
JSON API https://api-zbiory.mnk.pl/, no key; the API host has no robots.txt). Its search takes a display-location
filter (filter[location][]=<id>, the app's "exposition place" filter); the gallery's rooms in the Cloth Hall are
locations 15630-15634 (vestibule, Bacciarelli, Michałowski, Siemiradzki and Chełmoński rooms). Each object card
(api/object/<id>) gives title, authors, dates, techniques, materials, dimensions, inventory number, the display
place, copyright status and the image, served at https://cdn-zbiory.mnk.pl/upload/cache/multimedia_big/<path>.jpg
(1,024 px). One request a second.

Selection: objects whose display place (placeExposure) is in Sukiennice's Gallery of 19th-Century Polish Art
(onView true), with an image.

Rights: objects marked "Domena publiczna" (public domain) go to artworks.json; the rest to restricted.json with the
museum's web image in images-restricted/ for internal use only (see common.py). Polish descriptions go in
writeupDutch ("the museum's language").

Usage: python3 tools/sources/sukiennice.py
"""

import sys

from common import Downloader, creator_line, details_line, query_url
from sitepages import text

MUSEUM_ID = "sukiennice-museum"
API = "https://api-zbiory.mnk.pl/api/"
CDN = "https://cdn-zbiory.mnk.pl/upload/cache/multimedia_big/"
LOCATIONS = [15630, 15631, 15632, 15633, 15634]


def names(items, key="name"):
    return [i.get(key) for i in items or [] if isinstance(i, dict) and i.get(key)]


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    ids = []
    for loc in LOCATIONS:
        page = 1
        while True:
            try:
                data = d.json(query_url(API + f"search/Object/page/{page}", {"maxPerPage": 100, "filter[location][]": loc}),
                              f"loc-{loc}-{page:02d}.json")["data"]
            except Exception as error:
                print(f"  location {loc}: {error}", file=sys.stderr)
                break
            ids += [i["id"] for i in data.get("items") or [] if i["id"] not in ids]
            if page >= (data.get("paginatorDetails") or {}).get("totalPagesCount", 1):
                break
            page += 1
    print(f"{MUSEUM_ID}: {len(ids)} objects in the gallery's rooms", flush=True)
    works, restricted = [], []
    for oid in ids:
        try:
            o = d.json(f"{API}object/{oid}", f"object/{oid}.json")["data"]
        except Exception as error:
            print(f"  {oid}: {error}", file=sys.stderr)
            continue
        place = (o.get("placeExposure") or {}).get("name") or ""
        image = o.get("image") or {}
        if "Sukiennice" not in place or not image.get("filePath"):
            continue
        url = CDN + image["filePath"] + "." + (image.get("extension") or "jpg")
        artist = ", ".join(names(o.get("authors"))) or None
        dates = ", ".join(names(o.get("createDates"))) or None
        room = place.rsplit("/", 1)[-1].strip()
        record = {
            "id": o.get("inventoryNumber") or f"mnk-{oid}",
            "title": o.get("title") or "Bez tytułu",
            "artist": artist,
            "creatorInfo": creator_line(artist, dates),
            "details": details_line(", ".join(names(o.get("types"))), ", ".join(names(o.get("techniques"))),
                                    ", ".join(names(o.get("materials"))), o.get("dimensionText"), room),
            "url": f"https://zbiory.mnk.pl/pl/catalog/{oid}",
            "imageURL": url,
            "onView": True,
            "writeupDutch": text(o.get("description")),
        }
        if any("domena publiczna" in (c or "").lower() for c in names(o.get("copyrights"))):
            works.append((url, record))
        else:
            restricted.append({**record, "_downloadURL": url})
    d.finish(works, restricted, {
        "source": "api-zbiory.mnk.pl (the National Museum in Kraków's digital-collections API: search by display "
                  "location, object cards)",
        "endpoint": API + "search/Object/page/1?filter[location][]=15631",
        "selection": "objects displayed in the Gallery of 19th-Century Polish Art in Sukiennice (rooms 15630-15634), with an image",
        "imageLicense": "'Domena publiczna' in artworks.json; the rest restricted (internal use only)",
        "terms": "https://zbiory.mnk.pl/",
    })


if __name__ == "__main__":
    run()

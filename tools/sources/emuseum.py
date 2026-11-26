#!/usr/bin/env python3
"""Museums whose collection site is Gallery Systems' eMuseum with its JSON export switched on: one script
for all of them.

Source: eMuseum's built-in JSON export of the object list, https://<site>/objects/json?page=N (100 records a
page: title, maker, date, medium, object number, primary image), no token or login; each site's robots.txt
allows it (only /assets/, filter panels and logins are disallowed, if anything). Images: the primary media
through eMuseum's dispatcher (/internal/media/dispatcher/<id>/full, about 800 px). One request a second, or
the site's Crawl-delay when it sets one.

Selection: eMuseum shows no display status on these sites, so each museum gets its objects with an image, at
most 3,000 (an even spread when there are more). Not known to be on view.

Museums: museum-of-cycladic-art (collections.cycladic.gr; its records are in Greek), gardiner-museum
(emuseum.gardinermuseum.com).

Rights: no licence is given, so every image goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/emuseum.py [museum-id ...]
"""

import re
import sys

from common import Downloader, creator_line, details_line

MUSEUMS = {  # museum id -> (site, crawl delay)
    "museum-of-cycladic-art": ("https://collections.cycladic.gr", 1.0),
    "gardiner-museum": ("https://emuseum.gardinermuseum.com", 1.0),
}
CAP = 3000


def value(obj, key):
    v = (obj.get(key) or {}).get("value")
    if isinstance(v, list):
        v = ", ".join(str(x) for x in v if x)
    return (str(v).strip() or None) if v is not None else None


def spread(items, n):
    if len(items) <= n:
        return items
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


def run(museum_id):
    site, delay = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=delay, workers=1)
    d.max_side = 1200
    objects, page = [], 1
    while True:
        data = d.json(f"{site}/objects/json?page={page}", cache_name=f"objects-{page:04d}.json")
        objects += data.get("objects") or []
        if page == 1:
            print(f"  {site}: {data.get('count')} objects", flush=True)
        if not data.get("objects") or len(objects) >= int(data.get("count") or 0):
            break
        page += 1
    with_image = [o for o in objects if value(o, "primaryMedia")]
    chosen = spread(with_image, CAP)
    print(f"{museum_id}: {len(with_image)} objects with an image, taking {len(chosen)}", flush=True)
    restricted = []
    for o in chosen:
        m = re.search(r"https?://\S+", value(o, "primaryMedia") or "")
        if not m:
            continue
        url = m.group(0)
        artist = value(o, "people") or value(o, "primaryMaker")
        date = value(o, "displayDate")
        restricted.append({
            "id": value(o, "invno") or f"emuseum-{value(o, 'id')}",
            "title": value(o, "title") or "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(value(o, "medium"), value(o, "dimensions")),
            "url": f"{site}/objects/{value(o, 'sourceId') or value(o, 'id')}",
            "imageURL": url,
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": f"{site} (eMuseum JSON export of the object list)",
        "endpoint": f"{site}/objects/json",
        "selection": (f"eMuseum shows no display status here: objects with an image, not known to be on view "
                      f"({len(chosen)} of {len(with_image)}{', an even spread' if len(with_image) > CAP else ''})"),
        "imageLicense": "no licence given: all restricted (internal use only)",
        "terms": site,
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)

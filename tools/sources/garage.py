#!/usr/bin/env python3
"""Garage Museum of Contemporary Art (Moscow): its online collection catalogue on garagemca.org.

Source: the museum's Next.js site. https://garagemca.org/en/collection/catalogue lists the catalogue (~480
works, inventory numbers CT1, CT2, ...), but pages past the first load through the site's API in the browser,
so we read each work page /en/collection/catalogue/CT<n> for n up to the highest number on the first page.
Each page embeds the record as JSON (__NEXT_DATA__): title (Russian), artist (with English name and dates),
date, medium, dimensions, type (Painting, Object, Installation, Photography, ...), a Russian essay on most
works, and the photo (the museum's 1,200 px preview on its S3 storage). robots.txt allows these pages
(it disallows search and some query strings only); we go at one request a second.

Selection: Garage has no permanent display and the site doesn't say what is on view: every catalogue work with
a photo, paintings and sculpture/objects first (all fit under 3,000).

Rights: contemporary art; no licence is stated, so every work goes to restricted.json with the museum's web
image in images-restricted/ for internal use only (see common.py). The essays are Russian, so they go in
writeupDutch ("the museum's language").

Usage: python3 tools/sources/garage.py
"""

import json
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "garage-center-for-contemporary-culture"
SITE = "https://garagemca.org"
LIST = SITE + "/en/collection/catalogue"
FIRST = ("painting", "sculpture", "object")


def next_data(body):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    return json.loads(m.group(1)) if m else {}


def highest(d):
    state = next_data(page(d, LIST, "catalogue-1"))["props"]["pageProps"]["initialState"]
    things = state["collection"]["data"].get("collectionThing", {})
    return max(t["attributes"].get("invInt") or 0 for t in things.values())


def person(p):
    a = p.get("attributes", {})
    name = " ".join(x for x in (a.get("firstname"), a.get("lastname")) if x) or a.get("name")
    born, died = (a.get("dateOfBirth") or "")[:4], (a.get("dateOfDeath") or "")[:4]
    life = f"{born}–{died}" if born and died else (f"b. {born}" if born else None)
    return name, life


def parse(number, body):
    state = next_data(body).get("props", {}).get("pageProps", {}).get("initialState", {})
    doc = (state.get("collection", {}).get("document") or {}).get(f"CT{number}")
    if not doc:
        return None, None
    data = doc["data"]
    thing = data.get("collectionThing", {}).get(doc["id"])
    if not thing:
        return None, None
    a = thing["attributes"]
    rel = thing.get("relationships", {})
    people = data.get("individual", {})
    artists = [person(people[p["id"]]) for p in rel.get("people", {}).get("data", []) if p["id"] in people]
    artist = ", ".join(n for n, _ in artists if n) or None
    lives = ", ".join(f"{n} ({l})" if l else n for n, l in artists if n) or None
    kind_id = (rel.get("kind", {}).get("data") or {}).get("id")
    kind = (data.get("kind", {}).get(kind_id) or {}).get("attributes", {}).get("name") if kind_id else None
    files = [f for f in data.get("file", {}).values() if f["attributes"].get("contentType", "").startswith("image")]
    files.sort(key=lambda f: not f["attributes"].get("cover"))
    image = files[0]["attributes"].get("previewLargeUrl") if files else None
    image = image or a.get("previewUrl")
    return kind, {
        "id": a.get("inv") or f"CT{number}",
        "title": a.get("name") or "Без названия",
        "artist": artist,
        "creatorInfo": creator_line(lives, a.get("dateStr")),
        "details": details_line(kind, a.get("medium"), a.get("physicalDescription"), a.get("acknowledgments")),
        "url": f"{LIST}/CT{number}",
        "imageURL": image,
        "writeupDutch": text(a.get("description")),
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    top = highest(d)
    print(f"{MUSEUM_ID}: catalogue numbers up to CT{top}")
    records = []
    for n in range(1, top + 1):
        try:
            body = page(d, f"{LIST}/CT{n}", f"work-CT{n}")
        except Exception as error:
            print(f"  CT{n}: {error}")
            continue
        kind, rec = parse(n, body)
        if rec and rec["imageURL"]:
            records.append((0 if (kind or "").lower() in FIRST else 1, rec))
        if n % 100 == 0:
            print(f"  {n}/{top} pages, {len(records)} works with photos")
    records.sort(key=lambda p: p[0])
    restricted = [{**rec, "_downloadURL": rec["imageURL"]} for _, rec in records[:3000]]
    d.finish([], restricted, {
        "source": "garagemca.org collection catalogue (work pages /en/collection/catalogue/CT<n>, embedded JSON)",
        "endpoint": LIST,
        "selection": "every catalogue work with a photo (no permanent display; the site doesn't say what is on "
                     "view), paintings and objects first",
        "imageLicense": "no licence stated (contemporary art): internal use only",
        "terms": SITE + "/en/collection/catalogue",
    })


if __name__ == "__main__":
    run()

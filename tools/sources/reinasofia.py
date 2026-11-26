#!/usr/bin/env python3
"""Museo Nacional Centro de Arte Reina Sofia: works on display, from museoreinasofia.es.

Source: the static page-data JSON that the site's own (Gatsby) pages load, e.g.
https://www.museoreinasofia.es/page-data/en/collections/room-4/page-data.json. robots.txt only disallows /busqueda
(the search), which isn't used. Each room page ("Room 4", "Room 205.11", ...) lists the artworks shown in it, so
the works on display are the union of the room pages' artwork lists: the rooms are found by following room links from
the room and collections pages, starting at room-4. Each work's own page-data supplies the registration number
(id), title, artist, date, technique, dimensions, description and image.

Images: no work is marked public domain / CC0 (most carry an artist (c) line), so every work goes to restricted.json
with the museum's own web image (its 'large_landscape' rendition, resized to 1,200 px on the long edge) in
images-restricted/, for internal use only (see common.py).

Usage: python3 tools/sources/reinasofia.py
"""

import json
import os
import re
import subprocess

from common import Downloader, clean, creator_line, details_line

MUSEUM_ID = "museo-nacional-centro-de-arte-reina-sofia"
SITE = "https://www.museoreinasofia.es"
CAP = 3000
ROOM = re.compile(r"/en/(?:collections/room-[A-Za-z0-9-]+|sala/[A-Za-z0-9-]+)")


def value(field):
    if isinstance(field, dict):
        field = field.get("value")
    return clean(field) if isinstance(field, str) else None


def page_data(d, path):
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", path.strip("/")) + ".json"
    data = d.json(f"{SITE}/page-data{path}/page-data.json", cache_name=name)
    return data["result"]["pageContext"]["node"]["data"]["content"], json.dumps(data)


def find_rooms(d):
    """Room pages reachable from room-4 and the collections page, each with its artwork list."""
    queue, rooms = ["/en/collections/room-4", "/en/collections"], {}
    while queue:
        path = queue.pop()
        if path in rooms:
            continue
        try:
            content, raw = page_data(d, path)
        except Exception as error:
            print(f"  {path}: {error}")
            rooms[path] = []
            continue
        rooms[path] = (content.get("artworks") or {}).get("data") or []
        queue += [m for m in set(ROOM.findall(raw)) if m not in rooms]
    return {p: a for p, a in rooms.items() if p != "/en/collections"}


def record(d, path, room):
    content, _ = page_data(d, path)
    reg = content.get("registryID")
    media = ((content.get("mainMedia") or {}).get("entity") or {}).get("image") or {}
    source = media.get("originalSrc")
    if not reg or not source or not re.search(r"\.(jpe?g|png)$", source, re.I):
        return None
    names = []
    for author in content.get("author") or []:
        entity = author.get("entity") or {}
        simple, surname = (entity.get("nameSimple") or {}).get("value"), (entity.get("surname") or {}).get("value")
        full = (entity.get("name") or {}).get("value")
        names.append(f"{simple} {surname}".strip() if simple and surname else full)
    artist = "; ".join(n for n in names if n) or None
    image = f"https://recursos.museoreinasofia.es/styles/large_landscape/public{source}.webp"
    return {
        "id": reg,
        "title": value(content.get("title")),
        "artist": artist,
        "creatorInfo": creator_line(artist, value(content.get("webDate")) or content.get("year")),
        "details": details_line(value(content.get("technique")), value(content.get("dimensions"))),
        "url": SITE + path,
        "imageURL": f"https://recursos.museoreinasofia.es{source}",
        "writeup": value(content.get("description")),
        "onView": True,
        "_downloadURL": image,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    rooms = find_rooms(d)
    works = {}
    for room, items in rooms.items():
        for item in items:
            path = (item.get("url") or {}).get("path")
            if path and item.get("bundle", "artwork") == "artwork":
                works.setdefault(path, room)
    print(f"{MUSEUM_ID}: {len(rooms)} rooms, {len(works)} works listed")
    restricted, skipped = [], 0
    for number, (path, room) in enumerate(sorted(works.items()), 1):
        try:
            rec = record(d, path, room)
        except Exception as error:
            print(f"  {path}: {error}")
            rec = None
        if rec:
            restricted.append(rec)
        else:
            skipped += 1
        if number % 100 == 0:
            print(f"  works {number}/{len(works)}")
    print(f"{MUSEUM_ID}: {len(restricted)} on display with an image, {skipped} without a usable image")
    restricted = restricted[:CAP]
    d.finish([], restricted, {
        "source": "museoreinasofia.es page-data JSON (room pages and artwork pages)",
        "endpoint": SITE + "/page-data/en/collections/room-4/page-data.json (and the other room pages)",
        "selection": "artworks listed on the museum's room pages (the works on display), found by following room links "
                     "from room-4 and the collections page, that have a registration number and a JPEG/PNG image; at most 3,000",
        "imageLicense": "none marked as public domain / CC0: all in-copyright, kept for internal use only",
        "terms": SITE + "/en/collections/image-requests",
    })
    folder = os.path.join(d.dir, "images-restricted")
    for name in sorted(os.listdir(folder)):
        if name.endswith(".jpg"):
            subprocess.run(["sips", "-Z", "1200", os.path.join(folder, name)], capture_output=True)


if __name__ == "__main__":
    run()

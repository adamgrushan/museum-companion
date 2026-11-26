#!/usr/bin/env python3
"""Eskenazi Museum of Art (Indiana University): works on view, from its Collections Online.

Source: https://collections.artmuseum.indiana.edu/ (the museum's own collection site; no robots.txt there, and
artmuseum.indiana.edu's robots.txt only disallows site furniture). Its "On view" browse link
(/browse/results.php?keyword=on view&page=N, 24 a page) lists the works on view; each work page
/browse/object.php?id=<n> has the tombstone (artist with nationality and dates, title, date, medium, dimensions,
credit line, accession number), the line "This artwork is currently on view.", an essay, and the photo the page
shows (the museum's ResourceSpace "web" rendition, used as linked). One request a second.

Selection: works whose page says "This artwork is currently on view" and that have a photo (onView true).

Rights: the museum provides images on request and marks many works as in copyright; nothing is openly licensed
on the site, so every work goes to restricted.json with the museum's web image in images-restricted/ for internal
use only (see common.py).

Usage: python3 tools/sources/eskenazi.py
"""

import html
import re
import sys

from common import Downloader, creator_line, details_line, query_url
from sitepages import page, text

MUSEUM_ID = "eskenazi-museum-of-art"
SITE = "https://collections.artmuseum.indiana.edu"
FIRST = ("oil", "acrylic", "tempera", "canvas", "panel", "bronze", "marble", "wood", "stone", "terracotta")


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    ids, n = [], 1
    while True:
        body = page(d, query_url(SITE + "/browse/results.php", {"keyword": "on view", "page": n}), f"onview-{n:03d}")
        found = [i for i in dict.fromkeys(re.findall(r'href="object\.php\?id=(\d+)"', body)) if i not in ids]
        ids += found
        last = max([int(p) for p in re.findall(r"page=(\d+)", body)] or [1])
        if not found or n >= last:
            break
        n += 1
    print(f"{MUSEUM_ID}: {len(ids)} works in the on-view list", flush=True)
    records = []
    for oid in ids:
        try:
            body = page(d, f"{SITE}/browse/object.php?id={oid}", f"object-{oid}")
        except Exception as error:
            print(f"  {oid}: {error}", file=sys.stderr)
            continue
        if "currently on view" not in body:
            continue
        rows = {text(k): v for k, v in re.findall(r'<th scope="row"><b>(.*?)</b></th><td>(.*?)</td>', body, re.S)}
        img = re.search(r'<img src="(https://resourcespace\.artmuseum\.indiana\.edu/pages/download\.php\?[^"]+)"', body)
        if not img:
            continue
        url = html.unescape(img.group(1))
        about = re.search(r"About this artwork</span>.*?data-rvt-accordion-panel>(.*?)</div>", body, re.S)
        artist = text(rows.get("Artist"))
        title = text(rows.get("Title"))
        medium = text(rows.get("Medium"))
        records.append((0 if any(w in (medium or "").lower() for w in FIRST) else 1, {
            "id": text(rows.get("Accession Number")) or f"eskenazi-{oid}",
            "title": title or "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, text(rows.get("Date"))),
            "details": details_line(text(rows.get("Culture")), medium,
                                    (text(rows.get("Dimensions")) or "").replace("\n", "; ") or None,
                                    text(rows.get("Credit Line"))),
            "url": f"{SITE}/browse/object.php?id={oid}",
            "imageURL": url,
            "onView": True,
            "writeup": text(about.group(1)) if about else None,
            "_downloadURL": url,
        }))
    records.sort(key=lambda p: p[0])
    seen, restricted = set(), []
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] += " (" + rec["url"].rsplit("=", 1)[1] + ")"
        seen.add(rec["id"])
        restricted.append(rec)
    d.finish([], restricted, {
        "source": "collections.artmuseum.indiana.edu (the museum's Collections Online: its 'On view' browse list and object pages)",
        "endpoint": SITE + "/browse/results.php?keyword=on%20view",
        "selection": "works whose page says 'This artwork is currently on view', with a photo; paintings and sculpture first",
        "imageLicense": "images on request; many works marked in copyright: internal use only",
        "terms": "https://artmuseum.indiana.edu/",
    })


if __name__ == "__main__":
    run()

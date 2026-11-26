#!/usr/bin/env python3
"""Tate Modern, Tate Britain, Tate Liverpool and Tate St Ives: works on display, from tate.org.uk.

Source: the public JSON API that tate.org.uk's own artwork pages call (Wagtail, https://www.tate.org.uk/api/v2/artworks/),
which robots.txt does not disallow (only /search and two sitemap files are). The search pages are not used. Works on
display carry onDisplayAtTate=true and a display_gallery / display_gallery_name saying where; we list them all
(filter onDisplayAtTate=true, 50 per page, the fields we need) and split them by gallery. Barbara Hepworth Museum works
(displayed at Tate St Ives' sister site) are not part of any of the four galleries and are left out.

Images: Tate marks no work as CC0 / public domain (masterImageCC is empty everywhere), and most are (c) the artist or
Tate, so every work goes to restricted.json with Tate's own web image (the largest rendition up to ~1,250 px; if
the next one down is under ~800 px and a larger one up to 1,600 px exists, that one) in images-restricted/ for
internal use only (see common.py). Works whose image isn't cleared for the web have no image and are left out.

Usage: python3 tools/sources/tate.py
"""

import html
import json
import os
import sys

from common import Downloader, clean, creator_line, details_line, query_url

API = "https://www.tate.org.uk/api/v2/artworks/"
GALLERIES = {  # museum ID -> display_gallery_name on tate.org.uk
    "tate-modern": "Tate Modern",
    "tate-britain": "Tate Britain",
    "tate-liverpool": "Tate Liverpool",
    "tate-st-ives": "Tate St Ives",
}
CAP = 3000
PAGE = 50  # fields=* with 100 per page makes the API return 500s; named fields keep responses small
FIELDS = ("acno,title,url,allArtists,dateText,medium,dimensions,description,resources,master_images,"
          "masterImageCC,masterImageStatus,display_gallery,display_gallery_name")
SELECTION = ("works with onDisplayAtTate=true in tate.org.uk's artwork API whose display_gallery_name is '{name}' "
             "(the site's own 'On display at {name}' marker), with a web-cleared image; at most 3,000")


def pick_image(item):
    """URL of the best web rendition: largest long edge <= 1,250 px, or a bigger one up to 1,600 px when that is under 800 px."""
    sizes = []
    for image in item.get("master_images") or []:
        if image.get("uncleared"):
            continue
        for size in image.get("sizes") or []:
            try:
                edge = max(int(p) for p in size[1].split("-"))
            except Exception:
                continue
            sizes.append((edge, size[2]))
        if sizes:
            break
    sizes.sort()
    fit = [s for s in sizes if s[0] <= 1250]
    best = fit[-1] if fit else None
    if best is None or best[0] < 800:
        bigger = [s for s in sizes if 1250 < s[0] <= 1600]
        if bigger:
            best = bigger[0]
    return best[1] if best and best[0] >= 500 else None


def resource(item, *slugs):
    for slug in slugs:
        for r in item.get("resources") or []:
            if r.get("slug_name") == slug and clean(r.get("content")):
                return clean(r["content"])
    return None


def open_licence(item):
    """True only when Tate itself marks the image CC0 / public domain."""
    text = " ".join(str(item.get(k) or "") for k in ("masterImageCC",)) + " " + \
        " ".join(str(i.get("copyright") or "") for i in item.get("master_images") or [])
    text = text.lower()
    return "cc0" in text or "public domain" in text


def record(item):
    artist = item.get("allArtists") or None
    caption = resource(item, "display-caption")
    summary = resource(item, "summary")
    description = clean(item.get("description"))
    # the API's description often repeats the display caption; keep the two as separate fields only when they differ
    writeup = summary or (description if description != caption else None)
    url = pick_image(item)
    return url, {
        "id": item["acno"],
        "title": html.unescape(item.get("title") or "").strip(),
        "artist": artist,
        "creatorInfo": creator_line(artist, item.get("dateText")),
        "details": details_line(item.get("medium"), item.get("dimensions")),
        "url": item.get("url"),
        "imageURL": url,
        "onView": True,
        "writeup": writeup,
        "galleryText": caption or description,
    }


def run():
    # one listing, shared by the four museums; cached under the first museum's folder
    lister = Downloader("tate-modern", delay=1.0, workers=1)
    items, offset = [], 0
    while True:
        data = lister.json(query_url(API, {"onDisplayAtTate": "true", "limit": PAGE, "offset": offset, "fields": FIELDS}),
                           cache_name=f"on-display-{offset:05d}.json")
        items += data["items"]
        offset += PAGE
        if offset >= data["meta"]["total_count"]:
            break
    print(f"{len(items)} works on display across Tate")
    for museum_id, name in GALLERIES.items():
        mine = [i for i in items if i.get("display_gallery_name") == name][:CAP]
        d = lister if museum_id == "tate-modern" else Downloader(museum_id, delay=1.0, workers=1)
        works, restricted, no_image = [], [], 0
        for item in mine:
            url, rec = record(item)
            if not url:
                no_image += 1
                continue
            if open_licence(item):
                works.append((url, rec))
            else:
                restricted.append({**rec, "_downloadURL": url})
        print(f"{museum_id}: {len(mine)} on display, {no_image} without a web image")
        d.finish(works, restricted, {
            "source": "tate.org.uk artwork API (the JSON the artwork pages load; collection page data)", "endpoint": API,
            "selection": SELECTION.format(name=name),
            "onDisplayWithoutWebImage": no_image,
            "imageLicense": "(c) the artist / Tate unless marked CC0: internal use only",
            "terms": "https://www.tate.org.uk/about-us/terms-and-copyright",
        })


if __name__ == "__main__":
    sys.exit(run())

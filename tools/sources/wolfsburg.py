#!/usr/bin/env python3
"""Kunstmuseum Wolfsburg: its online collection (sammlung.kunstmuseum.de).

Source: the collection site is a React app over a WordPress back end; it reads the public WordPress REST API
https://sammlung.kunstmuseum.de/cms/wp-json/wp/v2/artwork (no key or login), ~950 works, each with title, year,
artists, a short German text block (type, materials, dimensions, credit line, "Inv. <number>") and the featured
image with its renditions (we take "large", 1,024 px, or the next size up to ~1,500 px). There is no robots.txt
(the URL returns the app); we go at one request a second.

Selection: the site doesn't say what is on view: every work in the online collection with an image,
paintings and sculpture first (all fit under 3,000).

Rights: contemporary art; no licence is stated, so every work goes to restricted.json with the museum's web
image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/wolfsburg.py
"""

import html
import re

from common import Downloader, creator_line, details_line, query_url
from sitepages import text

MUSEUM_ID = "kunstmuseum-wolfsburg"
API = "https://sammlung.kunstmuseum.de/cms/wp-json/wp/v2/artwork"
SITE = "https://sammlung.kunstmuseum.de"
FIELDS = "id,slug,title,featured_image,year,inventory_number,artwork_type,content,artist"
PAINTING = ("öl", "acryl", "leinwand", "malerei", "tempera", "gemälde")
SCULPTURE = ("skulptur", "plastik", "bronze", "marmor", "stahl", "holz", "installation", "objekt", "relief")


def image_url(featured):
    details = (featured or {}).get("media_details") or {}
    sizes = details.get("sizes") or {}
    for name in ("large", "1536x1536", "post-thumbnail", "medium_large"):
        if sizes.get(name, {}).get("source_url"):
            return sizes[name]["source_url"]
    return None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    items, page = [], 1
    while True:
        batch = d.json(query_url(API, {"per_page": 100, "page": page, "_fields": FIELDS}), f"artwork-{page:03d}.json")
        items += batch
        if len(batch) < 100:
            break
        page += 1
    print(f"{MUSEUM_ID}: {len(items)} works")
    records = []
    for item in items:
        url = image_url(item.get("featured_image"))
        if not url:
            continue
        lines = [l.strip() for l in (text(item.get("content", {}).get("rendered")) or "").split("\n") if l.strip()]
        number = item.get("inventory_number") or next((re.sub(r"^Inv\.?\s*", "", l) for l in lines if l.startswith("Inv")), None)
        lines = [l for l in lines if not l.startswith("Inv")]
        artists = [" ".join(p for p in (a.get("firstname"), a.get("lastname")) if p) or a.get("post_title")
                   for a in item.get("artist") or [] if isinstance(a, dict)]
        artist = ", ".join(a for a in artists if a) or None
        kind = " ".join(lines).lower()
        rank = 0 if any(w in kind for w in PAINTING + SCULPTURE) else 1
        records.append((rank, {
            "id": f"Inv. {number}" if number else f"wolfsburg-{item['id']}",
            "title": html.unescape(item["title"]["rendered"]) or "Ohne Titel",
            "artist": artist,
            "creatorInfo": creator_line(artist, item.get("year") or None),
            "details": details_line(*lines),
            "url": f"{SITE}/artwork/{item['slug']}/",
            "imageURL": url,
            "_downloadURL": url,
        }))
    records.sort(key=lambda p: p[0])
    seen, restricted = set(), []
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] += f" ({rec['url'].rstrip('/').rsplit('/', 1)[1]})"
        seen.add(rec["id"])
        restricted.append(rec)
    d.finish([], restricted, {
        "source": "sammlung.kunstmuseum.de (the collection site's WordPress REST API, wp/v2/artwork)",
        "endpoint": API,
        "selection": "every work in the online collection with an image (the site doesn't say what is on view), "
                     "paintings, sculpture and installations first",
        "imageLicense": "no licence stated: internal use only",
        "terms": "https://www.kunstmuseum.de/impressum",
    })


if __name__ == "__main__":
    run()

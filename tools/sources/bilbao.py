#!/usr/bin/env python3
"""Guggenheim Museum Bilbao: the collection's work pages on guggenheim-bilbao.eus.

Source: the English sitemap (https://www.guggenheim-bilbao.eus/sitemap/sitemap.en.xml, allowed by
robots.txt) lists every /en/the-collection/works/<slug> page. Each page embeds its record as JSON
(__NEXT_DATA__): title, artist, date, medium, dimensions, image, description and an "on_view" filter
flag. We keep works that are marked on view and have a real image (not the site's placeholder). The site
marks no public-domain status and most works are in copyright, so every work goes to restricted.json with
its web image (the 1,024 px rendition) in images-restricted/ for internal use only (see common.py).
The site has no inventory numbers, so the id is the page slug.

Usage: python3 tools/sources/bilbao.py
"""

import html
import json
import re

from common import Downloader, clean, creator_line, details_line

MUSEUM_ID = "guggenheim-museum-bilbao"
SITEMAP = "https://www.guggenheim-bilbao.eus/sitemap/sitemap.en.xml"
WORK = re.compile(r"https://www\.guggenheim-bilbao\.eus/en/the-collection/works/([^/<\s]+)")


def text(value):
    return clean(html.unescape(value or "").replace("\r", "")) if value else None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    sitemap = d.get(SITEMAP).decode("utf-8")
    slugs = sorted(set(WORK.findall(sitemap)))
    print(f"{MUSEUM_ID}: {len(slugs)} work pages in the sitemap")
    restricted, on_view, no_image = [], 0, 0
    for slug in slugs:
        url = f"https://www.guggenheim-bilbao.eus/en/the-collection/works/{slug}"
        path = f"{d.cache}/work-{slug}.html"
        try:
            import os
            if os.path.exists(path):
                page = open(path, encoding="utf-8").read()
            else:
                page = d.get(url).decode("utf-8")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(page)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
        if not m:
            continue
        x = json.loads(m.group(1))["props"]["pageProps"]["content"]["data"]
        if not (x.get("filters") or {}).get("checked_filters", {}).get("on_view"):
            continue
        on_view += 1
        img = x.get("image") or {}
        if "placeholder" in json.dumps(img.get("src", {})) or not img.get("src"):
            img = x.get("featured_image_hires") or {}
        src = (img.get("src") or {})
        link = src.get("large") or src.get("xlarge") or src.get("original")
        if not link or "placeholder" in link:
            no_image += 1
            continue
        about = x.get("about_work") or {}
        artists = [a["title"] for a in about.get("artists") or [] if a.get("title")]
        artist = "; ".join(artists) or None
        date = about.get("creation_date") or None
        materials = text((x.get("into_guggenheim") or {}).get("materials_text"))
        restricted.append({
            "id": slug,
            "title": html.unescape(x.get("title") or "") or None,
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(materials, about.get("dimensions")),
            "url": x.get("link") or url,
            "imageURL": link,
            "_downloadURL": link,
            "writeup": text(x.get("content")),
            "onView": True,
        })
    print(f"  {on_view} marked on view, {no_image} without an image")
    d.finish([], restricted, {
        "source": "guggenheim-bilbao.eus collection work pages (embedded page JSON)", "endpoint": SITEMAP,
        "selection": "works in the English sitemap's /the-collection/works/ pages whose own 'on_view' filter is set and that have a real image (not the placeholder); id is the page slug (no inventory numbers on the site)",
        "imageLicense": "in copyright / unknown: internal use only",
        "terms": "https://www.guggenheim-bilbao.eus/en/legal-notice",
    })


if __name__ == "__main__":
    run()

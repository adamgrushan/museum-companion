#!/usr/bin/env python3
"""Museum of Contemporary Art Australia (Sydney): works on display, from www.mca.com.au.

Source: the JSON endpoint the collection page itself calls, https://www.mca.com.au/api/query-artworks/
?show=on_display (no token or login; robots.txt allows it). Records hold accession number, artist, title,
year, the page URL and an 800 px image whose caption carries medium, dimensions and credit line.

Selection: the site's "On display" filter (show=on_display), with an image. onView is set.

Rights: captions say "© the artist" (contemporary art), so every image goes to restricted.json for internal
use only (see common.py).

Usage: python3 tools/sources/mca.py
"""

import html
import re

from common import Downloader, creator_line, details_line

SITE = "https://www.mca.com.au"
MUSEUM = "museum-of-contemporary-art-australia"


def text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment or ""))).replace("\xa0", " ").strip()


def caption_details(caption, year):
    """Medium and dimensions: the caption reads 'Artist, Title, year. medium. dimensions. Credit line ...'."""
    caption = text(caption)
    for mark in (f"{year}.", f"{year},"):
        if year and mark in caption:
            caption = caption.split(mark, 1)[1]
            break
    caption = re.split(r",?\s*(?:Museum of Contemporary Art|Image courtesy|©)", caption)[0]
    parts = [p.strip(" ,") for p in caption.split(". ") if p.strip(" ,")]
    keep = []
    for part in parts:
        if re.match(r"(Museum of Contemporary Art|Image courtesy|Photograph|Collection of|©)", part):
            break
        keep.append(part.rstrip("."))
    return details_line(*keep[:2])


def main():
    d = Downloader(MUSEUM, delay=1.0, workers=1)
    data = d.json(f"{SITE}/api/query-artworks/?show=on_display", cache_name="on_display.json")
    restricted = []
    for entry in data["items"]:
        item = entry.get("item") or {}
        image = item.get("image") or {}
        if entry.get("type") != "artwork" or not image.get("src"):
            continue
        url = SITE + image["src"]
        artist = (item.get("artistsText") or "").strip() or None
        restricted.append({
            "id": item.get("accessionNo") or item.get("url"),
            "title": item.get("title") or "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, item.get("year")),
            "details": caption_details(image.get("description"), item.get("year")),
            "url": item.get("url"),
            "imageURL": url,
            "onView": True,
            "_downloadURL": url,
        })
    print(f"{MUSEUM}: {len(restricted)} on display with an image", flush=True)
    d.finish([], restricted, {
        "source": "www.mca.com.au collection JSON (/api/query-artworks/, used by the collection page)",
        "endpoint": f"{SITE}/api/query-artworks/?show=on_display",
        "selection": "works the site's 'On display' filter returns, with an image",
        "imageLicense": "© the artists: all restricted (internal use only)",
        "terms": SITE,
    })


if __name__ == "__main__":
    main()

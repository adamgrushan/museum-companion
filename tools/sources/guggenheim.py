#!/usr/bin/env python3
"""Solomon R. Guggenheim Museum: works on view in New York, from guggenheim.org's WordPress REST API.

Source: the site's "Collection Online" is the `artwork` post type, at
https://www.guggenheim.org/wp-json/wp/v2/artwork (public, allowed by robots.txt). The site marks works
on display with the category "On View in New York" (id 4627); we select those (site Solomon R.
Guggenheim Museum). Title, artist, date, medium and dimensions come from the featured image's alt text
("Artist, Title, date. Medium, dimensions"). The accession number is the
image file name stem (e.g. 2023.83_ph01.jpg -> 2023.83). Most works are in copyright, and the site marks
no public-domain status, so every work goes to restricted.json with its web image (largest size up to
about 1,200 px) in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/guggenheim.py
"""

import html
import re

from common import Downloader, clean, creator_line, details_line, query_url

MUSEUM_ID = "solomon-r-guggenheim-museum"
API = "https://www.guggenheim.org/wp-json/wp/v2/artwork"
ON_VIEW_CATEGORY = 4627  # "On View in New York"


def best_image(media):
    """The largest rendition with a long edge <= 1,250 px, else the full file."""
    sizes = (media.get("media_details") or {}).get("sizes") or {}
    best = None
    for s in sizes.values():
        edge = max(s.get("width", 0), s.get("height", 0))
        if edge <= 1250 and (best is None or edge > best[0]):
            best = (edge, s["source_url"])
    full = media.get("source_url")
    if full and (best is None or max((media.get("media_details") or {}).get("width", 0),
                                     (media.get("media_details") or {}).get("height", 0)) <= 1250):
        return full
    return best[1] if best else full


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    rows, page = [], 1
    while True:
        data = d.json(query_url(API, {"categories": ON_VIEW_CATEGORY, "per_page": 100, "page": page, "_embed": 1}),
                      cache_name=f"on-view-{page:03d}.json")
        rows += data
        if len(data) < 100:
            break
        page += 1
    print(f"{MUSEUM_ID}: {len(rows)} works in category On View in New York")
    restricted = []
    for row in rows:
        media = ((row.get("_embedded") or {}).get("wp:featuredmedia") or [{}])[0]
        url = best_image(media) if media.get("source_url") else None
        if not url:
            continue
        title = html.unescape(row["title"]["rendered"]).strip()
        artist = next((html.unescape(t["name"]) for group in (row.get("_embedded") or {}).get("wp:term", [])
                       for t in group if t.get("taxonomy") == "artist"), None)
        alt = html.unescape(media.get("alt_text") or "").strip()
        date = medium = None
        rest = alt
        prefix = ", ".join(p for p in (artist, title) if p) + ", "
        if rest.startswith(prefix):
            rest = rest[len(prefix):]
        m = re.match(r"^(.*?\d{4}[^.]*)\. (.*)$", rest)
        if m:
            date, medium = m.group(1), m.group(2)
        stem = re.sub(r"(_ph\d*|_Still|_\d+x\d+|-\d+x\d+|-scaled).*$", "", url.rsplit("/", 1)[-1].rsplit(".", 1)[0])
        accession = stem if re.match(r"^[\dA-Za-z]+[.\d]*\d", stem) else f"guggenheim-{row['slug']}"
        restricted.append({
            "id": accession,
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(medium) if medium else (alt or None),
            "url": row["link"],
            "imageURL": url,
            "_downloadURL": url,
            "writeup": html.unescape(clean((row.get("content") or {}).get("rendered")) or "") or None,
            "onView": True,
        })
    d.finish([], restricted, {
        "source": "guggenheim.org Collection Online (WordPress REST API, artwork post type)", "endpoint": API,
        "selection": "category 'On View in New York' (id 4627) on the site's own on-view marker, with a featured image",
        "imageLicense": "in copyright / unknown: internal use only",
        "terms": "https://www.guggenheim.org/terms-of-use",
    })


if __name__ == "__main__":
    run()

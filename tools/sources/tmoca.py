#!/usr/bin/env python3
"""Tehran Museum of Contemporary Art: the works on its website, tmoca.com.

Source: the site's WordPress REST API, https://tmoca.com/wp-json/wp/v2/works?_embed (no token or login;
robots.txt only disallows /wp-admin/). Each "works" post lists artist, title, year, medium and size (in
Persian) and has the work's photo as its featured image. One request a second.

Selection: the site has no display status; this is every work it publishes (about 460, the collection
highlights), not known to be on view. Text is Persian; years are Solar Hijri (shown with the Gregorian
equivalent).

Rights: no licence is given, so every image goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/tmoca.py
"""

import html
import re
import sys

from common import Downloader, creator_line, details_line

API = "https://tmoca.com/wp-json/wp/v2/works"
MUSEUM = "tehran-museum-of-contemporary-art"


def text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment or ""))).strip() or None


def year(value):
    """'1352' (Solar Hijri) -> '1352 SH (1973)'."""
    m = re.fullmatch(r"(1[23]\d\d)", (value or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
    return f"{value} SH ({int(m.group(1)) + 621})" if m else value


def main():
    d = Downloader(MUSEUM, delay=1.0, workers=1)
    d.max_side = 1200
    posts, page = [], 1
    while True:
        try:
            batch = d.json(f"{API}?per_page=100&page={page}&_embed=wp:featuredmedia", cache_name=f"works-{page:03d}.json")
        except Exception as error:  # WordPress answers 400 past the last page
            if "400" in str(error):
                break
            raise
        posts += batch
        if len(batch) < 100:
            break
        page += 1
    print(f"{MUSEUM}: {len(posts)} works", flush=True)
    restricted = []
    for post in posts:
        media = ((post.get("_embedded") or {}).get("wp:featuredmedia") or [{}])[0]
        sizes = (media.get("media_details") or {}).get("sizes") or {}
        best = sizes.get("large") or sizes.get("full") or {}
        url = best.get("source_url") or media.get("source_url")
        if not url:
            continue
        items = [text(x) for x in re.findall(r"<li>(.*?)</li>", (post.get("content") or {}).get("rendered") or "", re.S)]
        items = [x for x in items if x]
        artist = items[0] if items else None
        title = items[1] if len(items) > 1 else text(post["title"]["rendered"])
        restricted.append({
            "id": f"tmoca-{post['id']}",
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(artist, year(items[2]) if len(items) > 2 else None),
            "details": details_line(*items[3:5]),
            "url": post.get("link"),
            "imageURL": url,
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": "tmoca.com WordPress REST API (works post type)",
        "endpoint": API,
        "selection": "the site has no display status: every work it publishes with an image; not known to be on view",
        "imageLicense": "no licence given: all restricted (internal use only)",
        "terms": "https://tmoca.com/",
    })


if __name__ == "__main__":
    sys.exit(main())

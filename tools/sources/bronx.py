#!/usr/bin/env python3
"""The Bronx Museum of the Arts: the online permanent collection, from bronxmuseum.org/collection/<slug>/.

Source: the museum is digitizing its ~1,800-work permanent collection; the works put online so far have
per-artwork pages at https://bronxmuseum.org/collection/<slug>/ (listed in sitemap.xml and on
/permanent-collection/). Each page gives title, year, artist, medium, dimensions, credit, object number
and photos. The site marks no works as on view, so we take every collection page that has an image.
robots.txt asks for a 3 s crawl delay and disallows query strings: we wait 3 s and use no query strings.
No public-domain status is marked, so every work goes to restricted.json with the museum's own web image
(largest rendition up to about 1,250 px) in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/bronx.py
"""

import html
import os
import re

from common import Downloader, clean, creator_line, details_line

MUSEUM_ID = "bronx-museum-of-the-arts"
SITE = "https://bronxmuseum.org"


def text(page, cls):
    m = re.search(r'class="(?:[^"]*\s)?%s(?:\s[^"]*)?"[^>]*>(.*?)</(?:p|h\d)>' % cls, page, re.S)
    return html.unescape(clean(m.group(1)) or "") if m else None


def best_image(tag):
    src = re.search(r'\ssrc="([^"]+)"', tag).group(1)
    best = None
    for url, width in re.findall(r"(\S+)\s+(\d+)w", (re.search(r'srcset="([^"]+)"', tag) or [None, ""])[1] if re.search(r'srcset="([^"]+)"', tag) else ""):
        size = re.search(r"-(\d+)x(\d+)\.\w+$", url)
        edge = max(int(width), int(size.group(2)) if size else 0)
        if edge <= 1250 and (best is None or edge > best[0]):
            best = (edge, url)
    full = re.search(r'\swidth="(\d+)"', tag)
    if full and int(full.group(1)) <= 1250:
        return src
    return best[1] if best else src


def run():
    d = Downloader(MUSEUM_ID, delay=3.0, workers=1)
    sitemap = d.get(SITE + "/sitemap.xml").decode("utf-8")
    index = d.get(SITE + "/permanent-collection/").decode("utf-8")
    slugs = list(dict.fromkeys(re.findall(r"bronxmuseum\.org/collection/([^/\"<]+)/", sitemap + index)))
    print(f"{MUSEUM_ID}: {len(slugs)} collection pages")
    restricted = []
    for slug in slugs:
        path = os.path.join(d.cache, "pages", slug + ".html")
        if os.path.exists(path):
            page = open(path, encoding="utf-8").read()
        else:
            try:
                page = d.get(f"{SITE}/collection/{slug}/").decode("utf-8")
            except Exception as error:
                print(f"  {slug}: {error}")
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(page)
        rows = {html.unescape(k).strip(): html.unescape(clean(v) or "") for k, v in re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", page, re.S)}
        number = rows.get("Object Number")
        if not number:  # not an artwork page (some slugs just show the /permanent-collection/ page)
            continue
        gallery = re.search(r'<ul class="splide__list">(.*?)</ul>', page, re.S)
        tags = re.findall(r"<img [^>]+>", gallery.group(1)) if gallery else []
        if not tags:
            continue
        url = best_image(tags[0])
        title = text(page, "collection-title")
        artist = text(page, "collection-artist")
        year = text(page, "collection-year")
        restricted.append({
            "id": number or f"bronx-{slug}",
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(artist, year),
            "details": details_line(rows.get("Medium"), rows.get("Dimensions")),
            "url": f"{SITE}/collection/{slug}/",
            "imageURL": url,
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": "bronxmuseum.org permanent collection pages", "endpoint": SITE + "/sitemap.xml",
        "selection": "every /collection/<slug>/ page in the sitemap or on /permanent-collection/ that is a real artwork page (has an object number) with an image; the site marks no works as on view and has only the part of the ~1,800-work collection digitized so far",
        "imageLicense": "in copyright / unknown: internal use only",
        "terms": "https://bronxmuseum.org/",
    })


if __name__ == "__main__":
    run()
